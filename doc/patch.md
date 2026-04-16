# Patch Step 1: Fix Race Conditions e Memory Leak nel Job Management

## Goal
Rendere il job management thread-safe e persistente, eliminando i dizionari globali `_gen_jobs` e `_run_progress` che causano:
1. Race conditions in ambienti multi-worker
2. Memory leak (job mai rimossi)
3. Perdita di stato al restart del server

## Architettura Target
Spostare lo stato dei job nel database SQLite con tabella dedicata `async_jobs`.

---

## Sub-step 1.1: Aggiungere Tabella async_jobs al Database

**File:** `app/database.py`

**Azione:** Aggiungere la definizione della tabella `async_jobs` nello `SCHEMA_SQL` (prima della tabella `settings` o alla fine).

**Codice da aggiungere in SCHEMA_SQL:**
```sql
CREATE TABLE IF NOT EXISTS async_jobs (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    job_key     TEXT UNIQUE NOT NULL,
    job_type    TEXT NOT NULL,           -- 'question_gen', 'run_execution', 'evaluation'
    project_id  INTEGER REFERENCES projects(id) ON DELETE CASCADE,
    run_id      INTEGER REFERENCES runs(id) ON DELETE CASCADE,
    status      TEXT NOT NULL DEFAULT 'pending',  -- pending, running, done, error, cancelled
    progress    INTEGER DEFAULT 0,       -- done count
    total       INTEGER DEFAULT 0,
    current_item TEXT,                   -- current query/file being processed
    result_data TEXT,                    -- JSON with results (added count, etc)
    error_msg   TEXT,
    cancel_requested INTEGER DEFAULT 0,
    created_at  TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now')),
    updated_at  TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now'))
);

CREATE INDEX IF NOT EXISTS idx_async_jobs_key ON async_jobs(job_key);
CREATE INDEX IF NOT EXISTS idx_async_jobs_project ON async_jobs(project_id);
CREATE INDEX IF NOT EXISTS idx_async_jobs_run ON async_jobs(run_id);
```

**Nota:** Non modificare le tabelle esistenti, solo aggiungere questa nuova tabella.

---

## Sub-step 1.2: Creare Job Manager Service

**File:** `app/services/job_manager.py` (nuovo file)

**Azione:** Creare un nuovo modulo per gestire i job in modo thread-safe tramite database.

**Codice completo:**
```python
"""
Job Manager - Thread-safe async job tracking using SQLite.
Replaces in-memory dicts _gen_jobs and _run_progress.
"""
from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from typing import Optional

from ..database import get_db


def generate_job_key(prefix: str) -> str:
    """Generate unique job key."""
    return f"{prefix}_{uuid.uuid4().hex[:12]}"


def create_job(job_type: str, project_id: int, run_id: Optional[int] = None) -> str:
    """Create a new job record and return its key."""
    job_key = generate_job_key(job_type[:3])
    with get_db() as conn:
        conn.execute(
            """INSERT INTO async_jobs (job_key, job_type, project_id, run_id, status)
               VALUES (?, ?, ?, ?, 'pending')""",
            (job_key, job_type, project_id, run_id)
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
```

---

## Sub-step 1.3: Sostituire _gen_jobs in dataset.py

**File:** `app/routes/dataset.py`

**Azione 1:** Rimuovere la riga:
```python
# RIMUOVERE questa riga:
_gen_jobs: dict[str, dict] = {}
```

**Azione 2:** Aggiungere import in cima al file:
```python
from ..services.job_manager import (
    create_job, update_job_progress, set_job_done, set_job_error,
    request_cancel, is_cancel_requested, set_job_cancelled
)
```

**Azione 3:** Modificare la funzione `generate_questions()`:

**Prima (codice da sostituire):**
```python
    settings = _get_settings()
    _gen_jobs[job_key] = {"status": "running", "added": 0, "error": None}
```

**Dopo (nuovo codice):**
```python
    settings = _get_settings()
    # Job già creato prima, ora aggiorniamo lo stato a running
    update_job_progress(job_key, 0, len(docs), "starting...")
```

**Azione 4:** Modificare la funzione interna `_run()`:

**Prima:**
```python
    def _run():
        total_added = 0
        try:
            for doc in docs:
                # Controlla se è stata richiesta la cancellazione prima del prossimo doc
                if _gen_jobs.get(job_key, {}).get("cancel_requested"):
                    _gen_jobs[job_key]["status"] = "cancelled"
                    return

                items = generate_questions_from_document(...)
                with get_db() as conn:
                    for item in items:
                        conn.execute(...)
                        total_added += 1
                        # Update existing queries to avoid duplicates within the same job run
                        existing_queries.append(item["query"])
            _gen_jobs[job_key] = {"status": "done", "added": total_added, "error": None}
        except Exception as exc:
            _gen_jobs[job_key] = {"status": "error", "added": total_added, "error": str(exc)}
```

**Dopo:**
```python
    def _run():
        total_added = 0
        try:
            for idx, doc in enumerate(docs):
                # Controlla cancellazione
                if is_cancel_requested(job_key):
                    set_job_cancelled(job_key)
                    return

                # Aggiorna progresso
                update_job_progress(job_key, idx, len(docs), doc["filename"])

                items = generate_questions_from_document(
                    content=doc["content"], 
                    source_file=doc["filename"],
                    settings=settings, 
                    n_questions=n_questions,
                    category_name=category_name,
                    category_prompt=category_prompt,
                    existing_queries=existing_queries
                )
                with get_db() as conn:
                    for item in items:
                        conn.execute(
                            """INSERT INTO golden_items (project_id, query, expected_answer, source_file, category)
                               VALUES (?, ?, ?, ?, ?)""",
                            (project_id, item["query"], item["expected_answer"], item["source_file"], item["category"])
                        )
                        total_added += 1
                        existing_queries.append(item["query"])

            set_job_done(job_key, {"added": total_added})
        except Exception as exc:
            set_job_error(job_key, str(exc))
```

**Azione 5:** Modificare `generate_questions()` per usare `create_job`:

**Prima:**
```python
    doc_scope = doc_id if doc_id is not None else "all"
    job_key = f"{project_id}_{doc_scope}_{uuid4().hex[:8]}"

    ...

    settings = _get_settings()
    _gen_jobs[job_key] = {"status": "running", "added": 0, "error": None}
```

**Dopo:**
```python
    # Crea job nel database
    job_key = create_job('question_gen', project_id)

    ...

    settings = _get_settings()
    # Lo stato running viene impostato da update_job_progress nel thread
```

**Azione 6:** Modificare `cancel_generation()`:

**Prima:**
```python
@bp.post("/generate/cancel/<path:job_key>")
def cancel_generation(project_id: int, job_key: str):
    if job_key in _gen_jobs:
        _gen_jobs[job_key]["cancel_requested"] = True
        return jsonify({"status": "cancelling"})
    return jsonify({"error": "Job not found"}), 404
```

**Dopo:**
```python
@bp.post("/generate/cancel/<path:job_key>")
def cancel_generation(project_id: int, job_key: str):
    if request_cancel(job_key):
        return jsonify({"status": "cancelling"})
    return jsonify({"error": "Job not found"}), 404
```

**Azione 7:** Modificare `generation_status()`:

**Prima:**
```python
@bp.get("/generate/status/<path:job_key>")
def generation_status(project_id: int, job_key: str):
    job = _gen_jobs.get(job_key)
    if not job:
        return jsonify({"status": "unknown", "error": "Job not found or expired"}), 404
    return jsonify(job)
```

**Dopo:**
```python
@bp.get("/generate/status/<path:job_key>")
def generation_status(project_id: int, job_key: str):
    job = get_job(job_key)
    if not job:
        return jsonify({"status": "unknown", "error": "Job not found or expired"}), 404

    # Formatta risposta compatibile con frontend esistente
    result_data = json.loads(job["result_data"]) if job.get("result_data") else {}
    return jsonify({
        "status": job["status"],
        "added": result_data.get("added", 0),
        "error": job.get("error_msg")
    })
```

**Nota:** Aggiungi `import json` in cima al file se non presente.

---

## Sub-step 1.4: Sostituire _run_progress in runs.py

**File:** `app/routes/runs.py`

**Azione 1:** Rimuovere la riga:
```python
# RIMUOVERE:
_run_progress: dict[int, dict] = {}
```

**Azione 2:** Aggiungere import:
```python
from ..services.job_manager import (
    create_job, update_job_progress, set_job_done, set_job_error,
    request_cancel, is_cancel_requested, set_job_cancelled, get_run_jobs
)
import json
```

**Azione 3:** Modificare `execute_run()`:

**Prima:**
```python
@bp.post("/<int:run_id>/execute")
def execute_run(project_id: int, run_id: int):
    if _run_progress.get(run_id, {}).get("status") == "running":
        return jsonify({"error": "Run already in progress"}), 409

    ...

    _run_progress[run_id] = {"total": 0, "done": 0, "current_query": "", "status": "starting", "cancel_requested": False}

    def _progress(done, total, query, status):
        _run_progress[run_id].update({"total": total, "done": done, "current_query": query, "status": "running"})
        return not _run_progress[run_id].get("cancel_requested", False)

    def _run():
        try:
            asyncio.run(run_tests_for_run(run_id, progress_callback=_progress))
            if not _run_progress[run_id].get("cancel_requested"):
                _run_progress[run_id]["status"] = "done"
            else:
                _run_progress[run_id]["status"] = "cancelled"
        except Exception as exc:
            _run_progress[run_id] = {"status": "error", "error": str(exc)}
```

**Dopo:**
```python
@bp.post("/<int:run_id>/execute")
def execute_run(project_id: int, run_id: int):
    # Controlla se c'è già un job running per questa run
    existing = get_run_jobs(run_id, 'run_execution')
    if any(j["status"] == 'running' for j in existing):
        return jsonify({"error": "Run already in progress"}), 409

    data = request.json or {}
    mode = data.get("mode", "resume")

    with get_db() as conn:
        if mode == "overwrite":
            conn.execute("DELETE FROM evaluations WHERE result_id IN (SELECT id FROM run_results WHERE run_id = ?)", (run_id,))
            conn.execute("""UPDATE run_results SET status = 'pending', generated_answer = NULL, 
                            retrieved_contexts = NULL, latency_sec = NULL, retrieval_scores = NULL WHERE run_id = ?""", (run_id,))
            conn.execute("UPDATE runs SET status = 'pending' WHERE id = ?", (run_id,))
        elif mode == "append":
            conn.execute("""
                INSERT INTO run_results (run_id, golden_item_id, category, query, expected_answer)
                SELECT ?, id, category, query, expected_answer FROM golden_items
                WHERE project_id = ? AND id NOT IN (SELECT golden_item_id FROM run_results WHERE run_id = ?)
            """, (run_id, project_id, run_id))
            conn.execute("UPDATE runs SET status = 'pending' WHERE id = ?", (run_id,))

    # Crea job nel database
    job_key = create_job('run_execution', project_id, run_id)

    def _progress(done, total, query, status):
        update_job_progress(job_key, done, total, query[:100] if query else "")
        return not is_cancel_requested(job_key)

    def _run():
        try:
            asyncio.run(run_tests_for_run(run_id, progress_callback=_progress))
            if not is_cancel_requested(job_key):
                set_job_done(job_key, {"run_id": run_id})
            else:
                set_job_cancelled(job_key)
        except Exception as exc:
            set_job_error(job_key, str(exc))

    threading.Thread(target=_run, daemon=True).start()
    return jsonify({"status": "started", "job_key": job_key}), 202
```

**Azione 4:** Modificare `cancel_run()`:

**Prima:**
```python
@bp.post("/<int:run_id>/execute/cancel")
def cancel_run(project_id: int, run_id: int):
    if run_id in _run_progress:
        _run_progress[run_id]["cancel_requested"] = True
    return jsonify({"status": "cancelling"})
```

**Dopo:**
```python
@bp.post("/<int:run_id>/execute/cancel")
def cancel_run(project_id: int, run_id: int):
    # Trova il job più recente per questa run
    jobs = get_run_jobs(run_id, 'run_execution')
    for job in jobs:
        if job["status"] == 'running':
            if request_cancel(job["job_key"]):
                return jsonify({"status": "cancelling"})
    return jsonify({"status": "no_active_job"})
```

**Azione 5:** Modificare `evaluate()`:

**Prima:**
```python
@bp.post("/<int:run_id>/evaluate")
def evaluate(project_id: int, run_id: int):
    eval_key = f"eval_{run_id}"
    if _run_progress.get(eval_key, {}).get("status") == "running":
        return jsonify({"error": "Evaluation already in progress"}), 409

    data = request.json or {}
    mode = data.get("mode", "resume")

    with get_db() as conn:
        if mode == "overwrite":
            conn.execute("DELETE FROM evaluations WHERE result_id IN (SELECT id FROM run_results WHERE run_id = ?)", (run_id,))

    settings = _get_settings()
    _run_progress[eval_key] = {"total": 0, "done": 0, "status": "starting", "cancel_requested": False}

    def _progress(done, total, query):
        _run_progress[eval_key].update({"total": total, "done": done, "status": "running"})
        return not _run_progress[eval_key].get("cancel_requested", False)

    def _run():
        try:
            evaluate_run(run_id, settings, progress_callback=_progress)
            if not _run_progress[eval_key].get("cancel_requested"):
                _run_progress[eval_key]["status"] = "done"
            else:
                _run_progress[eval_key]["status"] = "cancelled"
        except Exception as exc:
            _run_progress[eval_key] = {"status": "error", "error": str(exc)}

    threading.Thread(target=_run, daemon=True).start()
    return jsonify({"status": "started"}), 202
```

**Dopo:**
```python
@bp.post("/<int:run_id>/evaluate")
def evaluate(project_id: int, run_id: int):
    # Controlla job esistente
    existing = get_run_jobs(run_id, 'evaluation')
    if any(j["status"] == 'running' for j in existing):
        return jsonify({"error": "Evaluation already in progress"}), 409

    data = request.json or {}
    mode = data.get("mode", "resume")

    with get_db() as conn:
        if mode == "overwrite":
            conn.execute("DELETE FROM evaluations WHERE result_id IN (SELECT id FROM run_results WHERE run_id = ?)", (run_id,))

    settings = _get_settings()
    job_key = create_job('evaluation', project_id, run_id)

    def _progress(done, total, query):
        update_job_progress(job_key, done, total, query[:100] if query else "")
        return not is_cancel_requested(job_key)

    def _run():
        try:
            evaluate_run(run_id, settings, progress_callback=_progress)
            if not is_cancel_requested(job_key):
                set_job_done(job_key, {"run_id": run_id})
            else:
                set_job_cancelled(job_key)
        except Exception as exc:
            set_job_error(job_key, str(exc))

    threading.Thread(target=_run, daemon=True).start()
    return jsonify({"status": "started", "job_key": job_key}), 202
```

**Azione 6:** Modificare `cancel_evaluate()`:

**Prima:**
```python
@bp.post("/<int:run_id>/evaluate/cancel")
def cancel_evaluate(project_id: int, run_id: int):
    eval_key = f"eval_{run_id}"
    if eval_key in _run_progress:
        _run_progress[eval_key]["cancel_requested"] = True
    return jsonify({"status": "cancelling"})
```

**Dopo:**
```python
@bp.post("/<int:run_id>/evaluate/cancel")
def cancel_evaluate(project_id: int, run_id: int):
    jobs = get_run_jobs(run_id, 'evaluation')
    for job in jobs:
        if job["status"] == 'running':
            if request_cancel(job["job_key"]):
                return jsonify({"status": "cancelling"})
    return jsonify({"status": "no_active_job"})
```

**Azione 7:** Modificare `run_progress()`:

**Prima:**
```python
@bp.get("/<int:run_id>/progress")
def run_progress(project_id: int, run_id: int):
    run_p = _run_progress.get(run_id, {})
    eval_p = _run_progress.get(f"eval_{run_id}", {})
    return jsonify({"run": run_p, "eval": eval_p})
```

**Dopo:**
```python
@bp.get("/<int:run_id>/progress")
def run_progress(project_id: int, run_id: int):
    # Ottieni job più recenti per run ed eval
    run_jobs = get_run_jobs(run_id, 'run_execution')
    eval_jobs = get_run_jobs(run_id, 'evaluation')

    # Prendi il più recente di ogni tipo
    run_p = run_jobs[0] if run_jobs else {}
    eval_p = eval_jobs[0] if eval_jobs else {}

    # Formatta per compatibilità frontend
    def fmt_job(job):
        if not job:
            return {}
        return {
            "total": job.get("total", 0),
            "done": job.get("progress", 0),
            "current_query": job.get("current_item", ""),
            "status": job.get("status", "unknown"),
            "error": job.get("error_msg")
        }

    return jsonify({
        "run": fmt_job(run_p),
        "eval": fmt_job(eval_p)
    })
```

---

## Sub-step 1.5: Aggiornare Frontend (dataset.js)

**File:** `app/static/js/views/dataset.js`

**Azione:** La funzione `startGeneration()` usa già `job_key` dalla risposta, quindi dovrebbe funzionare. Verifica che la risposta del backend includa `job_key` (già fatto nello step 1.3).

**Modifica minima:** Aggiornare il messaggio di errore quando job non trovato:

**Prima:**
```javascript
        if (s.status === "unknown") {
          statusEl.textContent = "Error: generation job not found or expired";
          toast("Generation job not found or expired", "error");
          return true;
        }
```

**Dopo:** (opzionale, miglioramento UX)
```javascript
        if (s.status === "unknown") {
          statusEl.textContent = "Error: generation job not found";
          toast("Generation job not found - it may have been cleaned up", "error");
          return true;
        }
```

---

## Sub-step 1.6: Aggiornare Frontend (runs.js)

**File:** `app/static/js/views/runs.js`

**Azione:** Aggiornare `executeRun()` per gestire il `job_key` nella risposta:

**Prima:**
```javascript
async function executeRun(pid, rid, overrideMode = null) {
  ...
  try {
    await fetch(`/api/projects/${pid}/runs/${rid}/execute`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ mode: overrideMode })
    });
    toast("Run started", "info");
    ...
  }
}
```

**Dopo:**
```javascript
async function executeRun(pid, rid, overrideMode = null) {
  ...
  try {
    const res = await fetch(`/api/projects/${pid}/runs/${rid}/execute`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ mode: overrideMode })
    });
    const data = await res.json();
    if (data.error) {
      toast(data.error, "error");
      return;
    }
    toast("Run started", "info");
    ...
  }
}
```

Stessa modifica per `startEvaluation()`.

---

## Sub-step 1.7: Aggiungere Cleanup Periodico (Opzionale ma Consigliato)

**File:** `app/services/job_manager.py` (già creato)

La funzione `cleanup_old_jobs()` è già inclusa. Per attivarla, aggiungi in `app/__init__.py` o in un task scheduler:

```python
# In app/__init__.py o in un @app.before_request con throttling
from .services.job_manager import cleanup_old_jobs

# Esegui cleanup ogni ~100 richieste o via APScheduler
cleanup_old_jobs(max_age_hours=24)  # Rimuove job completati dopo 24h
```

---

## Verifica Post-Patch

Dopo l'applicazione, verifica:

1. **Database:** La tabella `async_jobs` esiste
2. **Question Generation:** 
   - Crea un job, verifica che appaia in `async_jobs`
   - Cancella il job, verifica che `cancel_requested=1`
   - Al termine, verifica che `status='done'` e `result_data` contenga JSON valido

3. **Run Execution:**
   - Avvia una run, verifica che `job_type='run_execution'`
   - Il polling del progresso funziona correttamente
   - La cancellazione interrompe l'esecuzione

4. **Multi-worker safety:** (se testabile) Avvia due istanze Flask, verifica che lo stato sia condiviso via database.

---

## Note per l'Agent

- **NON modificare** la logica di business (come `generate_questions_from_document` o `run_tests_for_run`)
- **Mantenere** la compatibilità con il frontend esistente (formato JSON delle risposte)
- **Aggiungere** sempre `import json` dove necessario
- **Testare** che i vecchi job in memoria non siano più referenziati (rimuovere completamente `_gen_jobs` e `_run_progress`)
