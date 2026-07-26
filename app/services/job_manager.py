"""
Job Manager - Thread-safe async job tracking using SQLite.
Replaces in-memory dicts _gen_jobs and _run_progress.
"""
from __future__ import annotations

import json
import threading
import uuid
from datetime import datetime, timezone
from typing import Optional

from ..database import get_db


def generate_job_key(prefix: str) -> str:
    """Generate unique job key."""
    return f"{prefix}_{uuid.uuid4().hex[:12]}"


# ── Stop-event registry ───────────────────────────────────────────────────────
# Maps job_key → threading.Event so cancel requests can unblock a worker
# thread that's sleeping/blocked inside an HTTP call or rate-limit wait, not
# just make it stop at the next loop iteration. Shared across all async job
# types (run execution, evaluation, question generation) so "Stop" behaves
# the same way everywhere instead of each route reimplementing it.
_stop_events: dict[str, threading.Event] = {}
_stop_events_lock = threading.Lock()


def register_stop_event(job_key: str, event: threading.Event) -> None:
    with _stop_events_lock:
        _stop_events[job_key] = event


def unregister_stop_event(job_key: str) -> None:
    with _stop_events_lock:
        _stop_events.pop(job_key, None)


def signal_stop_event(job_key: str) -> None:
    with _stop_events_lock:
        ev = _stop_events.get(job_key)
    if ev:
        ev.set()


_STALE_JOB_MINUTES = 15


def _mark_stale_jobs(run_id: Optional[int], job_type: Optional[str]) -> None:
    """Mark running jobs as error when they have no recent heartbeat."""
    now = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    params: list[object] = [f"-{_STALE_JOB_MINUTES} minutes"]
    where = (
        "status = 'running' AND "
        "datetime(replace(replace(updated_at, 'T', ' '), 'Z', '')) < datetime('now', ?)"
    )

    if run_id is not None:
        where += " AND run_id = ?"
        params.append(run_id)
    if job_type is not None:
        where += " AND job_type = ?"
        params.append(job_type)

    with get_db() as conn:
        conn.execute(
            f"""UPDATE async_jobs
               SET status = 'error',
                   error_msg = 'stale job: no heartbeat',
                   updated_at = ?
               WHERE {where}""",
            (now, *params),
        )


def create_job(
    job_type: str,
    project_id: int,
    run_id: Optional[int] = None,
    total: int = 0,
) -> str:
    """
    Create a new job record and return its key.

    `total` is the number of items the job expects to process. Pass it whenever
    the caller already knows it: without it the row sits at total=0 until the
    first progress tick — which only happens *after* the first item completes —
    so the UI shows "0/?" for the whole first item, and forever if that item
    never finishes. The worker later overwrites it with the authoritative count.
    """
    job_key = generate_job_key(job_type[:3])
    with get_db() as conn:
        conn.execute(
            """INSERT INTO async_jobs (job_key, job_type, project_id, run_id, status, total)
               VALUES (?, ?, ?, ?, 'pending', ?)""",
            (job_key, job_type, project_id, run_id, max(0, int(total or 0)))
        )
    return job_key


def get_job(job_key: str) -> Optional[dict]:
    """Get job by key."""
    with get_db() as conn:
        row = conn.execute(
            "SELECT * FROM async_jobs WHERE job_key = ?",
            (job_key,)
        ).fetchone()
    return dict(row) if row else None


def update_job_progress(job_key: str, done: int, total: int, current_item: str = "") -> None:
    """Update job progress."""
    now = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    with get_db() as conn:
        conn.execute(
            """UPDATE async_jobs 
               SET progress = ?, total = ?, current_item = ?, updated_at = ?, status = 'running'
               WHERE job_key = ?""",
            (done, total, current_item, now, job_key)
        )


def set_job_done(job_key: str, result_data: dict) -> None:
    """Mark job as completed."""
    now = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    with get_db() as conn:
        conn.execute(
            """UPDATE async_jobs 
               SET status = 'done', result_data = ?, updated_at = ?
               WHERE job_key = ?""",
            (json.dumps(result_data), now, job_key)
        )


def set_job_error(job_key: str, error_msg: str) -> None:
    """Mark job as failed."""
    now = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    with get_db() as conn:
        conn.execute(
            """UPDATE async_jobs 
               SET status = 'error', error_msg = ?, updated_at = ?
               WHERE job_key = ?""",
            (str(error_msg)[:500], now, job_key)  # Limit error length
        )


def request_cancel(job_key: str) -> bool:
    """Request job cancellation. Returns True if job exists."""
    with get_db() as conn:
        cur = conn.execute(
            "UPDATE async_jobs SET cancel_requested = 1 WHERE job_key = ?",
            (job_key,)
        )
        return cur.rowcount > 0


def is_cancel_requested(job_key: str) -> bool:
    """Check if cancellation was requested."""
    with get_db() as conn:
        row = conn.execute(
            "SELECT cancel_requested FROM async_jobs WHERE job_key = ?",
            (job_key,)
        ).fetchone()
    return bool(row and row["cancel_requested"])


def set_job_cancelled(job_key: str) -> None:
    """Mark job as cancelled."""
    now = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    with get_db() as conn:
        conn.execute(
            "UPDATE async_jobs SET status = 'cancelled', updated_at = ? WHERE job_key = ?",
            (now, job_key)
        )


def get_run_jobs(run_id: int, job_type: Optional[str] = None) -> list[dict]:
    """Get all jobs for a specific run."""
    _mark_stale_jobs(run_id, job_type)
    with get_db() as conn:
        if job_type:
            rows = conn.execute(
                """SELECT * FROM async_jobs 
                   WHERE run_id = ? AND job_type = ?
                   ORDER BY created_at DESC""",
                (run_id, job_type)
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM async_jobs WHERE run_id = ? ORDER BY created_at DESC",
                (run_id,)
            ).fetchall()
    return [dict(r) for r in rows]


def cleanup_old_jobs(max_age_hours: int = 24) -> int:
    """Remove completed jobs older than specified hours. Returns count deleted."""
    with get_db() as conn:
        cur = conn.execute(
            """DELETE FROM async_jobs 
               WHERE status IN ('done', 'error', 'cancelled')
               AND updated_at < datetime('now', ?)""",
            (f"-{max_age_hours} hours",)
        )
        return cur.rowcount
