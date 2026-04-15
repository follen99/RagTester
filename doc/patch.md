Perfetto, ho analizzato la tua codebase. Attualmente i job sono salvati in dizionari in-memory (`_gen_jobs` e `_run_progress`) e i salvataggi nel database avvengono già in modo incrementale (elemento per elemento). Questo ci facilita molto il lavoro!

Ecco le istruzioni dettagliate e i blocchi di codice pronti per essere passati al tuo AI agent. Ho diviso il lavoro in 3 step: Backend (Servizi), Backend (Routes), e Frontend (UI).

---

### STEP 1: Modifica dei Servizi (Permettere l'interruzione)

Dobbiamo fare in modo che i loop di generazione/esecuzione si fermino se ricevono un segnale di stop. Utilizzeremo il valore di ritorno della `progress_callback`.

**File: `app/services/runner.py`**
Cerca la funzione `run_tests_for_run` e sostituisci l'intero ciclo `for i, row in enumerate(pending):` e la chiusura della funzione con questo:

```python
    total = len(pending)
    for i, row in enumerate(pending):
        answer, contexts, latency = await _query_rag(endpoint, row["query"])
        scores = _parse_retrieval_scores(contexts)
        token_count = len(answer.split())
        status = "error" if answer.startswith("ERROR") else "success"

        with get_db() as conn:
            conn.execute(
                """UPDATE run_results SET
                    generated_answer = ?, retrieved_contexts = ?, latency_sec = ?,
                    status = ?, n_retrieved = ?, retrieval_scores = ?, output_token_count = ?
                WHERE id = ?""",
                (answer, json.dumps(contexts, ensure_ascii=False), latency, status,
                 len(contexts), json.dumps(scores), token_count, row["id"])
            )

        if progress_callback:
            # Se la callback restituisce False, interrompiamo l'esecuzione
            should_continue = progress_callback(i + 1, total, row["query"], status)
            if should_continue is False:
                logger.info("Run %d cancelled by user", run_id)
                _set_run_status(run_id, "cancelled")
                return

    _mark_run_complete(run_id)
    logger.info("Run %d complete", run_id)
```

**File: `app/services/evaluator.py`**
Cerca la funzione `evaluate_run` e sostituisci la parte finale (dal blocco `if progress_callback:` in giù) con questo:

```python
        if progress_callback:
            should_continue = progress_callback(i + 1, total, row["query"])
            if should_continue is False:
                logger.info("Evaluation for run %d cancelled by user", run_id)
                return

        # Small delay to avoid rate-limiting on cloud providers
        if provider == "google":
            time.sleep(0.5)

    logger.info("Evaluation complete for run %d", run_id)
```

---

### STEP 2: Modifica delle API Routes (Gestione stato e Ripresa/Sovrascrittura)

**File: `app/routes/dataset.py`**
Cerca la funzione `_run()` all'interno di `generate_questions` e modificala per supportare l'interruzione tra un documento e l'altro. Inoltre, aggiungi la rotta di cancellazione subito dopo `generation_status`. Sostituisci la funzione `_run` e aggiungi la nuova rotta così:

```python
    def _run():
        total_added = 0
        try:
            for doc in docs:
                # Controlla se è stata richiesta la cancellazione prima del prossimo doc
                if _gen_jobs.get(job_key, {}).get("cancel_requested"):
                    _gen_jobs[job_key]["status"] = "cancelled"
                    return

                items = generate_questions_from_document(
                    content=doc["content"], source_file=doc["filename"],
                    settings=settings, n_questions=n_questions
                )
                with get_db() as conn:
                    for item in items:
                        conn.execute(
                            """INSERT INTO golden_items (project_id, query, expected_answer, source_file, category)
                               VALUES (?, ?, ?, ?, ?)""",
                            (project_id, item["query"], item["expected_answer"], item["source_file"], item["category"])
                        )
                        total_added += 1
            _gen_jobs[job_key] = {"status": "done", "added": total_added, "error": None}
        except Exception as exc:
            _gen_jobs[job_key] = {"status": "error", "added": total_added, "error": str(exc)}

    threading.Thread(target=_run, daemon=True).start()
    return jsonify({"job_key": job_key, "status": "running"}), 202

@bp.post("/generate/cancel/<path:job_key>")
def cancel_generation(project_id: int, job_key: str):
    if job_key in _gen_jobs:
        _gen_jobs[job_key]["cancel_requested"] = True
        return jsonify({"status": "cancelling"})
    return jsonify({"error": "Job not found"}), 404
```

**File: `app/routes/runs.py`**
Sostituisci interamente le funzioni `execute_run` e `evaluate` con il blocco qui sotto. Questo implementa la lettura del parametro `mode` (per append/overwrite) e aggiunge i ritorni booleani nelle callback, oltre ai due nuovi endpoint per cancellare.

```python
@bp.post("/<int:run_id>/execute")
def execute_run(project_id: int, run_id: int):
    if _run_progress.get(run_id, {}).get("status") == "running":
        return jsonify({"error": "Run already in progress"}), 409

    data = request.json or {}
    mode = data.get("mode", "resume") # 'resume', 'append', o 'overwrite'

    with get_db() as conn:
        if mode == "overwrite":
            # Elimina le valutazioni esistenti e resetta lo stato dei risultati
            conn.execute("DELETE FROM evaluations WHERE result_id IN (SELECT id FROM run_results WHERE run_id = ?)", (run_id,))
            conn.execute("""UPDATE run_results SET status = 'pending', generated_answer = NULL, 
                            retrieved_contexts = NULL, latency_sec = NULL, retrieval_scores = NULL WHERE run_id = ?""", (run_id,))
            conn.execute("UPDATE runs SET status = 'pending' WHERE id = ?", (run_id,))
        elif mode == "append":
            # Aggiunge le domande mancanti dal golden dataset
            conn.execute("""
                INSERT INTO run_results (run_id, golden_item_id, category, query, expected_answer)
                SELECT ?, id, category, query, expected_answer FROM golden_items
                WHERE project_id = ? AND id NOT IN (SELECT golden_item_id FROM run_results WHERE run_id = ?)
            """, (run_id, project_id, run_id))
            conn.execute("UPDATE runs SET status = 'pending' WHERE id = ?", (run_id,))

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

    threading.Thread(target=_run, daemon=True).start()
    return jsonify({"status": "started"}), 202

@bp.post("/<int:run_id>/execute/cancel")
def cancel_run(project_id: int, run_id: int):
    if run_id in _run_progress:
        _run_progress[run_id]["cancel_requested"] = True
    return jsonify({"status": "cancelling"})

@bp.post("/<int:run_id>/evaluate")
def evaluate(project_id: int, run_id: int):
    eval_key = f"eval_{run_id}"
    if _run_progress.get(eval_key, {}).get("status") == "running":
        return jsonify({"error": "Evaluation already in progress"}), 409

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

@bp.post("/<int:run_id>/evaluate/cancel")
def cancel_evaluate(project_id: int, run_id: int):
    eval_key = f"eval_{run_id}"
    if eval_key in _run_progress:
        _run_progress[eval_key]["cancel_requested"] = True
    return jsonify({"status": "cancelling"})
```

---

### STEP 3: Modifica Interfaccia Utente (Frontend)

**File: `app/static/js/views/dataset.js`**
Cerca la funzione `startGeneration`. Subito sotto la riga `statusEl.innerHTML = '<span class="spinner"></span> Generating…';` aggiungi il pulsante di stop, e alla fine del file aggiungi la funzione di cancellazione:

```javascript
  // Sostituisci la riga statusEl.innerHTML originale in startGeneration con:
  statusEl.innerHTML = `
    <span class="spinner"></span> Generating… 
    <button class="btn-danger btn-sm" style="margin-left:10px" onclick="cancelGeneration(${pid}, '${jobKey}')">Stop</button>
  `;

// Aggiungi questa funzione alla fine del file:
async function cancelGeneration(pid, jobKey) {
  try {
    await fetch(`/api/projects/${pid}/dataset/generate/cancel/${jobKey}`, { method: 'POST' });
    toast("Cancellation requested. Finishing current document...", "info");
  } catch (e) {
    toast("Failed to cancel", "error");
  }
}
```
*(Nota: la riga con l'aggiunta dell'HTML va posizionata DOPO aver ottenuto `jobKey` dalla chiamata API, quindi mettila all'interno del blocco `try`, subito dopo `const jobKey = res.job_key;`)*

**File: `app/static/js/views/runs.js`**
1. Cerca `_updateProgressUI` e sostituiscilo per includere il pulsante Stop:
```javascript
function _updateProgressUI(rid, prog, type) {
  const el = document.getElementById(`progress-${type}-${rid}`);
  if (!el) return;
  const pct = prog.total > 0 ? Math.round((prog.done / prog.total) * 100) : 0;
  el.innerHTML = `
    <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:4px">
      <span class="text-muted" style="font-size:11px">${prog.current_query ? esc(prog.current_query.slice(0, 60)) + "…" : prog.status}</span>
      <div>
        <span class="text-mono" style="font-size:11px; margin-right: 8px;">${prog.done || 0}/${prog.total || "?"}</span>
        ${(prog.status === 'running' || prog.status === 'starting') ? `<button class="btn-danger btn-sm" onclick="cancelJob(${rid}, '${type}')">Stop</button>` : ''}
      </div>
    </div>
    <div class="progress-wrap"><div class="progress-bar" style="width:${pct}%"></div></div>
  `;
}

async function cancelJob(rid, type) {
  const endpoint = type === 'run' ? `/api/projects/${_currentPid}/runs/${rid}/execute/cancel` : `/api/projects/${_currentPid}/runs/${rid}/evaluate/cancel`;
  try {
    await fetch(endpoint, { method: 'POST' });
    toast("Stopping...", "info");
  } catch(e) {}
}
```

2. Cerca `executeRun` e modificala per gestire la logica "Resume vs Append vs Overwrite", aprendo una modale se la run è già iniziata (quindi commenta/sostituisci la vecchia `executeRun`):
```javascript
async function executeRun(pid, rid, overrideMode = null) {
  // Se non specifichiamo il mode, controlliamo lo stato della run prima
  if (!overrideMode) {
    const runData = await API.getRun(pid, rid);
    const run = runData.run;
    const hasResults = runData.results.some(r => r.status !== 'pending');
    
    if (hasResults && run.status !== 'running') {
      openModal(`
        <div class="modal-title">Riprendi Run</div>
        <p style="font-size: 14px; margin-bottom: 20px;">Questa run contiene già dei risultati. Cosa vuoi fare?</p>
        <div class="btn-row" style="flex-direction: column; gap: 10px;">
          <button class="btn-primary" style="width:100%" onclick="executeRun(${pid}, ${rid}, 'resume'); closeModal();">Riprendi (esegui solo i pending)</button>
          <button class="btn-secondary" style="width:100%" onclick="executeRun(${pid}, ${rid}, 'append'); closeModal();">Aggiungi Mancanti (allinea al nuovo golden dataset)</button>
          <button class="btn-danger" style="width:100%" onclick="if(confirm('Vuoi davvero sovrascrivere tutto perdendo i vecchi risultati?')) { executeRun(${pid}, ${rid}, 'overwrite'); closeModal(); }">Sovrascrivi Tutto</button>
        </div>
      `);
      return;
    }
    overrideMode = 'resume';
  }

  try {
    await fetch(`/api/projects/${pid}/runs/${rid}/execute`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ mode: overrideMode })
    });
    toast("Run started", "info");
    await refreshRunsList(pid);
    await openRunDetail(pid, rid);
    _startRunPolling(pid, rid);
  } catch (e) { toast("Failed to execute run", "error"); }
}
```

Con queste modifiche hai un sistema altamente controllabile dove non perdi mai un token generato! Se l'utente clicca Stop, il sistema terminerà la query corrente, salverà il risultato nel DB e fermerà il processo. 