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


def force_error_jobs(where: str, params: tuple, error_msg: str) -> int:
    """
    Mark the matching jobs as 'error' AND actually release their worker threads.

    Declaring a job dead in `async_jobs` is not enough: the worker keeps running,
    keeps calling the LLM and keeps writing results, because the only thing that
    stops it is `cancel_requested` + its stop_event. Every path that terminates a
    job from the outside (user reset, boot cleanup, stale detection) must go
    through here, or it leaves a zombie thread behind competing with the job that
    replaces it — see doc/patch.md section G2.

    `where` must reference the async_jobs table only. Returns the rows updated.
    """
    now = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    with get_db() as conn:
        rows = conn.execute(
            f"SELECT job_key FROM async_jobs WHERE {where}", params
        ).fetchall()
        keys = [r["job_key"] for r in rows]
        if not keys:
            return 0
        placeholders = ",".join("?" for _ in keys)
        cur = conn.execute(
            f"""UPDATE async_jobs
                   SET status = 'error',
                       error_msg = ?,
                       cancel_requested = 1,
                       updated_at = ?
                 WHERE job_key IN ({placeholders})""",
            (str(error_msg)[:500], now, *keys),
        )
        updated = cur.rowcount

    # Signalled outside the DB transaction so a blocked worker never waits on a
    # lock we still hold. Jobs left over from a previous process are simply not
    # in the registry — a no-op, since those threads died with that process.
    for key in keys:
        signal_stop_event(key)
    return updated


def _mark_stale_jobs(run_id: Optional[int], job_type: Optional[str]) -> None:
    """Mark running jobs as error when they have no recent heartbeat."""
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

    force_error_jobs(where, tuple(params), "stale job: no heartbeat")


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
    """
    Get all jobs for a specific run, most recent first.

    Ordered by id, not created_at: the timestamp has second granularity
    (strftime '%Y-%m-%dT%H:%M:%SZ'), so two jobs created within the same second
    order non-deterministically. Callers rely on jobs[0] being the latest —
    run_progress renders it, and the cancel routes act on the first
    running/pending one — so an ambiguous order shows or cancels the wrong job.
    The autoincrement id is monotonic and never ties.
    """
    _mark_stale_jobs(run_id, job_type)
    with get_db() as conn:
        if job_type:
            rows = conn.execute(
                """SELECT * FROM async_jobs
                   WHERE run_id = ? AND job_type = ?
                   ORDER BY id DESC""",
                (run_id, job_type)
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM async_jobs WHERE run_id = ? ORDER BY id DESC",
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
