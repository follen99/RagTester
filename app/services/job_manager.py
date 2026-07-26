"""
Job Manager - Thread-safe async job tracking using SQLite.
Replaces in-memory dicts _gen_jobs and _run_progress.
"""
from __future__ import annotations

import json
import logging
import threading
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Optional

from ..database import get_db

logger = logging.getLogger(__name__)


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


def touch_job(job_key: str) -> None:
    """
    Heartbeat: proves the worker thread is still alive.

    Staleness used to be inferred from the last *progress* tick, so a job whose
    single item legitimately took longer than the threshold (a rate-limit wait, a
    slow model) got killed while perfectly healthy. A heartbeat driven by the
    thread itself measures liveness rather than throughput — see doc/patch.md B2.

    Only touches jobs still pending/running, so a late beat can never resurrect
    one that was already cancelled or completed.
    """
    now = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    with get_db() as conn:
        conn.execute(
            """UPDATE async_jobs SET updated_at = ?
                WHERE job_key = ? AND status IN ('pending', 'running')""",
            (now, job_key),
        )


def start_job_heartbeat(job_key: str, interval_seconds: float = 30.0):
    """
    Start beating for `job_key`; returns a callable that stops it.

    Use this form when the worker already has a try/finally to hook into;
    `job_heartbeat` below is the context-manager equivalent.
    """
    finished = threading.Event()

    def _beat():
        while not finished.wait(interval_seconds):
            try:
                touch_job(job_key)
            except Exception:
                logger.warning("Heartbeat fallito per il job %s", job_key, exc_info=True)

    thread = threading.Thread(target=_beat, daemon=True)
    thread.start()

    def _stop() -> None:
        finished.set()
        thread.join(timeout=2.0)

    return _stop


@contextmanager
def job_heartbeat(job_key: str, interval_seconds: float = 30.0):
    """Keep `job_key` marked alive for as long as the wrapped block runs."""
    stop = start_job_heartbeat(job_key, interval_seconds)
    try:
        yield
    finally:
        stop()


def _mark_stale_jobs(run_id: Optional[int], job_type: Optional[str]) -> None:
    """
    Mark jobs as error when their worker stopped proving it is alive.

    Covers 'pending' as well as 'running': a job whose thread died before the
    first tick stayed 'pending' forever — invisible to the boot health-check,
    never cleaned by cleanup_old_jobs, and (since the guard now refuses to start
    a second job while one is active) able to block a run permanently.
    See doc/patch.md B3.
    """
    params: list[object] = [f"-{_STALE_JOB_MINUTES} minutes"]
    where = (
        "status IN ('running', 'pending') AND "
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


def create_job_if_none_active(
    job_type: str,
    project_id: int,
    run_id: int,
    total: int = 0,
    params: Optional[dict] = None,
) -> Optional[str]:
    """
    Create a job only if no job of the same type is already active on this run.
    Returns the new job_key, or None if one is already active.

    Replaces the read-then-write guard in the routes, which was wrong twice over:
    it only looked at 'running', so a job still in 'pending' (the whole window
    between POST and the first item completing) let a second worker start on the
    same run — duplicate RAG calls, skewed latencies, concurrent writes to the
    same run_results; and being a separate read it was racy anyway, so two
    simultaneous requests could both pass it.

    The INSERT ... SELECT ... WHERE NOT EXISTS makes the check and the write a
    single statement: SQLite serialises writers, so exactly one can win.
    See doc/patch.md section B1.
    """
    _mark_stale_jobs(run_id, job_type)  # non far bloccare la run da job morti

    job_key = generate_job_key(job_type[:3])
    # `params` registra COSA il job è stato incaricato di fare (la mode scelta,
    # il modello giudice, i limiti attivi). Senza, una run ripresa quattro volte
    # con modalità diverse è indistinguibile da una eseguita in un colpo solo
    # — vedi doc/patch.md C1.
    params_json = json.dumps(params or {}, ensure_ascii=False)
    with get_db() as conn:
        cur = conn.execute(
            """INSERT INTO async_jobs (job_key, job_type, project_id, run_id, status, total, params)
               SELECT ?, ?, ?, ?, 'pending', ?, ?
                WHERE NOT EXISTS (
                      SELECT 1 FROM async_jobs
                       WHERE run_id = ? AND job_type = ?
                         AND status IN ('running', 'pending')
                )""",
            (job_key, job_type, project_id, run_id, max(0, int(total or 0)), params_json,
             run_id, job_type),
        )
        created = cur.rowcount > 0
    return job_key if created else None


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
