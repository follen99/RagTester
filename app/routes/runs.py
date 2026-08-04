from __future__ import annotations

import asyncio
import json
import logging
import threading

from flask import Blueprint, jsonify, request

from ..database import get_db
from ..services.runner import run_tests_for_run, reconcile_run_status
from ..services.evaluator import evaluate_run, _PROMPT_HASH as _EVAL_PROMPT_HASH
from ..services.evaluations import (
    resolve_version_id,
    list_versions,
    get_version,
    create_version,
    update_version_stats,
    delete_version,
)
from ..services.exporter import export_run_json
from ..services.judge_export import export_run_multi_judge_json
from ..services.llm_client import get_llm_client_for_version
from ..services.job_manager import (
    create_job_if_none_active, update_job_progress, set_job_done, set_job_error,
    request_cancel, is_cancel_requested, set_job_cancelled, get_run_jobs,
    force_error_jobs, job_heartbeat,
    register_stop_event as _register_stop_event,
    unregister_stop_event as _unregister_stop_event,
    signal_stop_event as _signal_stop_event,
)

logger = logging.getLogger(__name__)

bp = Blueprint("runs", __name__, url_prefix="/api/projects/<int:project_id>/runs")


def _parse_json_field(val):
    if isinstance(val, str):
        try:
            return json.loads(val)
        except Exception:
            return []
    return val or []


def _parse_raw_response(val):
    if isinstance(val, str):
        try:
            return json.loads(val)
        except Exception:
            return val
    return val

# Stop-event registry (register/unregister/signal) lives in job_manager.py,
# shared with dataset.py's question-generation job — see the comment there
# for how stop_event is threaded through runner.py / evaluator.py / llm_client.py.


# ── Boot health check ─────────────────────────────────────────────────────────

@bp.get("/health-check")
def jobs_health_check(project_id: int):
    """Return jobs that were left in 'running' state (app crashed/restarted)."""
    with get_db() as conn:
        stale = conn.execute(
            """SELECT j.job_key, j.job_type, j.run_id, j.status,
                      j.progress, j.total, j.current_item, j.created_at,
                      r.name as run_name
               FROM async_jobs j
               LEFT JOIN runs r ON r.id = j.run_id
               WHERE j.status = 'running'
               ORDER BY j.created_at DESC""",
        ).fetchall()
    return jsonify({"stale_jobs": [dict(r) for r in stale]})


@bp.post("/health-check/reset-stale")
def reset_stale_jobs(project_id: int):
    """Reset all 'running' jobs to 'error' (called from boot health popup)."""
    # force_error_jobs also releases the workers' stop_events — marking the rows
    # alone would leave any still-live thread running (see doc/patch.md G2).
    updated = force_error_jobs(
        "status = 'running'", (), "Reset automatico al riavvio app"
    )
    # Sblocca anche le run rimaste appese. Passa da reconcile_run_status invece
    # di marcare tutto 'error': lo stato deve descrivere i dati (quante domande
    # risultano poste e riuscite), non l'evento che ha interrotto il job — il
    # perché resta nell'error_msg del job.
    with get_db() as conn:
        stuck = [
            r["id"] for r in conn.execute(
                """SELECT id FROM runs
                    WHERE status = 'running'
                      AND id NOT IN (
                        SELECT run_id FROM async_jobs
                         WHERE status = 'running' AND run_id IS NOT NULL
                      )"""
            ).fetchall()
        ]
    runs_reconciled = sum(1 for run_id in stuck if reconcile_run_status(run_id))

    return jsonify({"ok": True, "updated": updated, "runs_reconciled": runs_reconciled})


def _get_settings() -> dict[str, str]:
    with get_db() as conn:
        rows = conn.execute("SELECT key, value FROM settings").fetchall()
    return {r["key"]: r["value"] for r in rows}


@bp.get("/")
def list_runs(project_id: int):
    with get_db() as conn:
        rows = conn.execute(
            """SELECT r.*,
                      COUNT(rr.id) as total_items,
                      SUM(CASE WHEN rr.status='success' THEN 1 ELSE 0 END) as success_count,
                      SUM(CASE WHEN rr.status='error' THEN 1 ELSE 0 END) as error_count,
                      SUM(CASE WHEN rr.status='pending' THEN 1 ELSE 0 END) as pending_count,
                      COUNT(e.id) as evaluated_count,
                      -- Fase 3: quante evaluation_versions ha la run (badge in UI) e
                      -- quale sia quella di default mostrata qui sotto (baseline,
                      -- altrimenti la più vecchia — stessa logica di resolve_version_id,
                      -- ripetuta in SQL perché qui serve per tutte le run in un colpo solo).
                      (SELECT COUNT(*) FROM evaluation_versions ev WHERE ev.run_id = r.id) as n_eval_versions,
                      (SELECT ev.id FROM evaluation_versions ev WHERE ev.run_id = r.id
                        ORDER BY ev.is_baseline DESC, ev.created_at ASC, ev.id ASC LIMIT 1) as default_eval_version_id,
                      -- Job attivi: senza questo la lista mostrava solo lo stato
                      -- dell'ESECUZIONE, e una valutazione in corso era invisibile
                      -- (doc/patch.md E3).
                      (SELECT j.status FROM async_jobs j
                        WHERE j.run_id = r.id AND j.job_type = 'evaluation'
                          AND j.status IN ('running','pending')
                        ORDER BY j.id DESC LIMIT 1) as eval_job_status,
                      (SELECT j.status FROM async_jobs j
                        WHERE j.run_id = r.id AND j.job_type = 'run_execution'
                          AND j.status IN ('running','pending')
                        ORDER BY j.id DESC LIMIT 1) as run_job_status,
                      -- `>= 0` esclude il sentinella -1 (valutazione fallita): non è un
                      -- punteggio 0-100 ma un dato mancante, e includerlo falsa la media.
                      -- Stesso criterio degli export (exporter._clean_score).
                      AVG(CASE WHEN rr.status='success' AND e.answer_correctness >= 0
                               THEN e.answer_correctness END) as avg_correctness
               FROM runs r
               LEFT JOIN run_results rr ON rr.run_id = r.id
               LEFT JOIN evaluations e
                 ON e.result_id = rr.id
                 AND e.evaluation_version_id = (
                   SELECT ev.id FROM evaluation_versions ev WHERE ev.run_id = r.id
                   ORDER BY ev.is_baseline DESC, ev.created_at ASC, ev.id ASC LIMIT 1
                 )
               WHERE r.project_id = ?
               GROUP BY r.id ORDER BY r.created_at DESC""",
            (project_id,),
        ).fetchall()
    return jsonify([dict(r) for r in rows])


@bp.post("/")
def create_run(project_id: int):
    data = request.json or {}
    name = (data.get("name") or "").strip()
    if not name:
        return jsonify({"error": "name is required"}), 400

    question_ids = data.get("question_ids")
    if question_ids is not None:
        if not isinstance(question_ids, list):
            return jsonify({"error": "question_ids must be a list of integer IDs"}), 400
        try:
            question_ids = [int(x) for x in question_ids]
        except (TypeError, ValueError):
            return jsonify({"error": "question_ids must be a list of integer IDs"}), 400

    settings = _get_settings()

    # Resolve endpoint: use project endpoint or override from request
    with get_db() as conn:
        project = conn.execute(
            "SELECT * FROM projects WHERE id = ?", (project_id,)
        ).fetchone()
        if not project:
            return jsonify({"error": "Project not found"}), 404

        endpoint = data.get("endpoint") or project["endpoint"]
        rag_model = data.get("rag_model") or settings.get("ollama_model", "")
        embedding_model = data.get("embedding_model") or settings.get("ollama_embed_model", "")
        top_k = int(data.get("top_k") or settings.get("default_top_k", 4))
        version_id = data.get("version_id")

        # Load golden items (for validation or default population)
        golden_items = conn.execute(
            "SELECT * FROM golden_items WHERE project_id = ? ORDER BY id",
            (project_id,),
        ).fetchall()

        if question_ids is None and not golden_items:
            return jsonify({"error": "No golden items in dataset"}), 400

        if question_ids:
            placeholders = ",".join("?" for _ in question_ids)
            valid_rows = conn.execute(
                f"SELECT id FROM golden_items WHERE project_id = ? AND id IN ({placeholders})",
                (project_id, *question_ids),
            ).fetchall()
            valid_ids = {row["id"] for row in valid_rows}
            invalid = [qid for qid in question_ids if qid not in valid_ids]
            if invalid:
                return jsonify({"error": f"Invalid golden item IDs: {invalid}"}), 400

        cur = conn.execute(
            """INSERT INTO runs (project_id, version_id, name, status, rag_model,
               embedding_model, top_k, endpoint)
               VALUES (?, ?, ?, 'pending', ?, ?, ?, ?)""",
            (project_id, version_id, name, rag_model, embedding_model, top_k, endpoint),
        )
        run_id = cur.lastrowid

        # Pre-populate run_results when requested; otherwise leave empty for manual selection.
        items_to_insert = None
        if question_ids is None:
            items_to_insert = golden_items
        elif question_ids:
            items_to_insert = [item for item in golden_items if item["id"] in set(question_ids)]

        if items_to_insert:
            for item in items_to_insert:
                conn.execute(
                    """INSERT INTO run_results
                       (run_id, golden_item_id, category, query, expected_answer)
                       VALUES (?, ?, ?, ?, ?)""",
                    (run_id, item["id"], item["category"], item["query"], item["expected_answer"]),
                )

    return jsonify({"id": run_id}), 201


@bp.post("/<int:run_id>/execute")
def execute_run(project_id: int, run_id: int):
    data = request.json or {}
    mode = data.get("mode", "resume") # 'resume', 'append', 'overwrite', o 'selected'

    with get_db() as conn:
        if mode == "overwrite":
            # Elimina le valutazioni esistenti e resetta lo stato dei risultati
            conn.execute("DELETE FROM evaluations WHERE result_id IN (SELECT id FROM run_results WHERE run_id = ?)", (run_id,))
            conn.execute("""UPDATE run_results SET status = 'pending', generated_answer = NULL, raw_response = NULL,
                            retrieved_contexts = NULL, latency_sec = NULL, retrieval_scores = NULL WHERE run_id = ?""", (run_id,))
            conn.execute("UPDATE runs SET status = 'pending' WHERE id = ?", (run_id,))
        elif mode == "selected":
            # Resetta solo i risultati selezionati (anche se già eseguiti)
            conn.execute(
                """DELETE FROM evaluations
                   WHERE result_id IN (
                     SELECT id FROM run_results
                     WHERE run_id = ? AND is_selected = 1
                   )""",
                (run_id,),
            )
            conn.execute(
                """UPDATE run_results SET status = 'pending', generated_answer = NULL, raw_response = NULL,
                           retrieved_contexts = NULL, latency_sec = NULL, retrieval_scores = NULL,
                           n_retrieved = NULL, output_token_count = NULL
                   WHERE run_id = ? AND is_selected = 1""",
                (run_id,),
            )
            conn.execute("UPDATE runs SET status = 'pending' WHERE id = ?", (run_id,))
        elif mode == "append":
            # Aggiunge le domande mancanti dal golden dataset
            conn.execute("""
                INSERT INTO run_results (run_id, golden_item_id, category, query, expected_answer)
                SELECT ?, id, category, query, expected_answer FROM golden_items
                WHERE project_id = ? AND id NOT IN (SELECT golden_item_id FROM run_results WHERE run_id = ?)
            """, (run_id, project_id, run_id))
            conn.execute("UPDATE runs SET status = 'pending' WHERE id = ?", (run_id,))

        # Conteggio dopo le mutazioni di `mode`: deve rispecchiare esattamente
        # la query di run_tests_for_run, così il job dichiara subito il totale
        # invece di mostrare "0/?" fino al primo item completato.
        expected_total = conn.execute(
            """SELECT COUNT(*) AS c FROM run_results
               WHERE run_id = ? AND status = 'pending' AND is_selected = 1""",
            (run_id,),
        ).fetchone()["c"]

        run_cfg = conn.execute(
            "SELECT endpoint, top_k FROM runs WHERE id = ?", (run_id,)
        ).fetchone()
        run_endpoint = run_cfg["endpoint"] if run_cfg else None
        run_top_k = run_cfg["top_k"] if run_cfg else None

    # Guard atomico: crea il job solo se non ce n'è già uno attivo su questa run.
    # Sostituisce il controllo read-then-write, che ignorava lo stato 'pending' ed
    # era comunque soggetto a race fra due richieste simultanee (doc/patch.md B1).
    job_key = create_job_if_none_active(
        'run_execution', project_id, run_id, total=expected_total,
        params={"mode": mode, "endpoint": run_endpoint, "top_k": run_top_k},
    )
    if job_key is None:
        return jsonify({"error": "Run already in progress"}), 409

    # stop_event lets the runner abort in-flight HTTP requests immediately
    stop_event = threading.Event()
    _register_stop_event(job_key, stop_event)

    def _progress(done, total, query, status):
        update_job_progress(job_key, done, total, query[:100] if query else "")
        cancelled = is_cancel_requested(job_key)
        if cancelled:
            stop_event.set()
        return not cancelled

    def _run():
        # L'heartbeat tiene il job "vivo" finché il thread esiste: la
        # stale-detection misura così la liveness del worker, non la velocità
        # con cui completa un item (doc/patch.md B2).
        try:
            with job_heartbeat(job_key):
                asyncio.run(run_tests_for_run(
                    run_id, progress_callback=_progress, stop_event=stop_event
                ))
            if is_cancel_requested(job_key):
                set_job_cancelled(job_key)
                with get_db() as conn:
                    conn.execute(
                        "UPDATE runs SET status = 'cancelled' WHERE id = ? AND status = 'running'",
                        (run_id,)
                    )
            else:
                set_job_done(job_key, {"run_id": run_id})
        except Exception as exc:
            set_job_error(job_key, str(exc))
            # Senza questo la run resta 'running' per sempre: niente pulsante
            # Ask, poller che riparte a ogni apertura, e nessun percorso
            # automatico che la sblocchi (vedi doc/patch.md B4).
            try:
                reconcile_run_status(run_id)
            except Exception:
                logger.exception("Impossibile riallineare lo stato della run %d", run_id)
        finally:
            _unregister_stop_event(job_key)

    threading.Thread(target=_run, daemon=True).start()
    return jsonify({"status": "started", "job_key": job_key}), 202

@bp.post("/<int:run_id>/execute/cancel")
def cancel_run(project_id: int, run_id: int):
    jobs = get_run_jobs(run_id, 'run_execution')
    for job in jobs:
        # 'pending' jobs are included too: a freshly-created job sits in
        # 'pending' until its first progress tick, which can take a while
        # (retries/backoff) — without this, Stop silently no-ops if clicked
        # in that window.
        if job["status"] in ('running', 'pending'):
            request_cancel(job["job_key"])
            _signal_stop_event(job["job_key"])  # unblock any in-flight HTTP call
            return jsonify({"status": "cancelling"})
    return jsonify({"status": "no_active_job"})

def _version_stat_kwargs(stats: dict | None) -> dict:
    """Mappa lo stats dict di evaluate_run sui campi consuntivo di evaluation_versions."""
    stats = stats or {}
    return {
        "n_evaluated": stats.get("evaluated", 0),
        "n_skipped": stats.get("skipped", 0),
        "n_failed_judgements": stats.get("failed_judgements", 0),
        "n_second_opinions": stats.get("second_opinions", 0),
    }


def _version_status_from_stats(stats: dict | None, cancelled: bool) -> str:
    """
    Un job che non è riuscito a valutare NULLA pur avendo saltato item non è
    'done': marcarlo così lo rendeva indistinguibile da una valutazione
    riuscita, sia in UI sia nel selettore delle versioni.
    """
    if cancelled:
        return "cancelled"
    stats = stats or {}
    if stats.get("evaluated", 0) == 0 and stats.get("skipped", 0) > 0:
        return "error"
    return "done"


@bp.post("/<int:run_id>/evaluate")
def evaluate(project_id: int, run_id: int):
    """
    Body: {mode, version_id?, provider_id?, judge_model?, judge_temperature?, label?}
    mode:
      - 'resume'/'overwrite': opera sulla versione indicata da `version_id`
        (o la default — baseline, altrimenti la più vecchia — se assente).
      - 'new': crea SEMPRE una nuova evaluation_versions con il giudice
        indicato (provider_id/judge_model), senza toccare le esistenti —
        è la modalità per confrontare un giudice diverso (Fase 3, §7.2).
    """
    data = request.json or {}
    mode = data.get("mode", "resume")
    requested_version_id = data.get("version_id")

    settings = _get_settings()
    default_provider = settings.get("llm_provider", "ollama")
    default_evaluator_model = (
        settings.get("evaluator_model", "").strip()
        or (settings.get("google_model") if default_provider == "google" else settings.get("ollama_model", ""))
    )
    default_eval_temperature = float(settings.get("eval_temperature", "0.2"))

    with get_db() as conn:
        run = conn.execute(
            "SELECT id FROM runs WHERE id = ? AND project_id = ?",
            (run_id, project_id),
        ).fetchone()
        if not run:
            return jsonify({"error": "Run not found"}), 404

        if mode == "new":
            provider_id = data.get("provider_id")
            judge_model = (data.get("judge_model") or "").strip() or default_evaluator_model
            judge_temperature = float(data.get("judge_temperature") or default_eval_temperature)

            # Rivalutare con un giudice GIÀ usato su questa run è una ripetizione
            # (test-retest): l'etichetta di default la numera, altrimenti due
            # versioni dello stesso giudice sarebbero indistinguibili nel selettore.
            label = (data.get("label") or "").strip()
            if not label:
                same_judge = conn.execute(
                    "SELECT COUNT(*) AS c FROM evaluation_versions WHERE run_id = ? AND judge_model = ?",
                    (run_id, judge_model),
                ).fetchone()["c"]
                label = (
                    f"Valutazione — {judge_model}" if same_judge == 0
                    else f"Valutazione — {judge_model} (rip. {same_judge + 1})"
                )

            provider_kind = default_provider
            if provider_id is not None:
                prow = conn.execute(
                    "SELECT kind FROM llm_providers WHERE id = ?", (provider_id,)
                ).fetchone()
                if prow is None:
                    return jsonify({"error": "Provider not found"}), 404
                provider_kind = prow["kind"]

            version_id = create_version(
                conn, run_id,
                label=label,
                judge_model=judge_model,
                provider_kind=provider_kind,
                judge_temperature=judge_temperature,
                provider_id=provider_id,
                prompt_hash=_EVAL_PROMPT_HASH,
            )
        else:
            # Fase 3: risolve su quale evaluation_versions operare. Se la run
            # non ha ancora nessuna valutazione, ne crea la prima con le
            # impostazioni correnti — comportamento identico a quello
            # pre-multi-giudice, solo che ora esiste esplicitamente come riga.
            version_id = resolve_version_id(conn, run_id, requested_version_id)
            if version_id is None:
                version_id = create_version(
                    conn, run_id,
                    label=f"Valutazione — {default_evaluator_model}",
                    judge_model=default_evaluator_model,
                    provider_kind=default_provider,
                    judge_temperature=default_eval_temperature,
                    prompt_hash=_EVAL_PROMPT_HASH,
                )

        version_row = get_version(conn, version_id)

        # Pre-flight: costruire QUI il client del giudice fa emergere subito una
        # configurazione inutilizzabile (modello mancante/malformato, provider
        # OpenAI-compatible senza base URL) con un messaggio leggibile. Senza,
        # il job parte comunque e brucia 3 tentativi per OGNI item prima di
        # chiudersi come "done" con tutto saltato — il sintomo realmente
        # osservato con un modello giudice salvato come "Gemma 4".
        try:
            get_llm_client_for_version(conn, version_row, settings)
        except Exception as exc:
            return jsonify({
                "error": f"Giudice non utilizzabile ({version_row['judge_model'] or 'nessun modello'}): {exc}"
            }), 400

        if mode == "overwrite":
            conn.execute(
                """DELETE FROM evaluations
                   WHERE evaluation_version_id = ?
                     AND result_id IN (
                       SELECT id FROM run_results
                       WHERE run_id = ? AND is_selected = 1 AND status = 'success'
                     )""",
                (version_id, run_id),
            )
            eligible = conn.execute(
                """SELECT COUNT(*) AS c FROM run_results
                   WHERE run_id = ? AND is_selected = 1 AND status = 'success'""",
                (run_id,),
            ).fetchone()["c"]
        else:
            # 'resume' e 'new' condividono la stessa query: per una versione
            # appena creata TUTTI gli item selezionati e riusciti sono "senza
            # valutazione in questa versione", quindi eligible = tutti.
            eligible = conn.execute(
                """SELECT COUNT(*) AS c FROM run_results rr
                   LEFT JOIN evaluations e
                     ON e.result_id = rr.id AND e.evaluation_version_id = ?
                   WHERE rr.run_id = ?
                     AND rr.is_selected = 1
                     AND rr.status = 'success'
                     AND e.id IS NULL""",
                (version_id, run_id),
            ).fetchone()["c"]

    if not eligible:
        return jsonify({
            "error": "No selected answered questions available for evaluation"
        }), 400

    # `eligible` è già il numero di item che evaluate_run processerà: passandolo
    # subito, la UI mostra "0/N" invece di "0/?" fin dal primo poll.
    # Guard atomico: vedi execute_run e doc/patch.md B1.
    job_key = create_job_if_none_active(
        'evaluation', project_id, run_id, total=eligible,
        params={
            "mode": mode,
            "evaluation_version_id": version_id,
            "evaluator_model": version_row["judge_model"],
            "provider": version_row["provider_kind"],
            "eval_temperature": version_row["judge_temperature"],
            "prompt_hash": _EVAL_PROMPT_HASH,
        },
    )
    if job_key is None:
        return jsonify({"error": "Evaluation already in progress"}), 409

    stop_event = threading.Event()
    _register_stop_event(job_key, stop_event)

    def _progress(done, total, query):
        update_job_progress(job_key, done, total, query[:100] if query else "")
        cancelled = is_cancel_requested(job_key)
        if cancelled:
            stop_event.set()
        return not cancelled

    def _run():
        stats = None
        try:
            with job_heartbeat(job_key):
                stats = evaluate_run(
                    run_id, version_id, settings, progress_callback=_progress, stop_event=stop_event
                )
            with get_db() as conn2:
                update_version_stats(
                    conn2, version_id,
                    status=_version_status_from_stats(stats, is_cancel_requested(job_key)),
                    **_version_stat_kwargs(stats),
                )
            if is_cancel_requested(job_key):
                set_job_cancelled(job_key)
            else:
                # Consuntivo, non solo {"run_id": N}: dopo una ripresa deve
                # restare scritto cosa il job ha effettivamente fatto
                # (doc/patch.md C1).
                set_job_done(job_key, {"run_id": run_id, "evaluation_version_id": version_id, **(stats or {})})
        except Exception as exc:
            set_job_error(job_key, str(exc))
            with get_db() as conn2:
                update_version_stats(conn2, version_id, status='error', **_version_stat_kwargs(stats))
        finally:
            _unregister_stop_event(job_key)

    threading.Thread(target=_run, daemon=True).start()
    return jsonify({"status": "started", "job_key": job_key, "evaluation_version_id": version_id}), 202

@bp.post("/<int:run_id>/evaluate/cancel")
def cancel_evaluate(project_id: int, run_id: int):
    jobs = get_run_jobs(run_id, 'evaluation')
    for job in jobs:
        # See cancel_run() above for why 'pending' is included alongside 'running'.
        if job["status"] in ('running', 'pending'):
            request_cancel(job["job_key"])
            _signal_stop_event(job["job_key"])  # unblock in-flight LLM call
            return jsonify({"status": "cancelling"})
    return jsonify({"status": "no_active_job"})


@bp.post("/<int:run_id>/jobs/reset")
def reset_run_jobs(project_id: int, run_id: int):
    with get_db() as conn:
        run = conn.execute(
            "SELECT id FROM runs WHERE id = ? AND project_id = ?",
            (run_id, project_id),
        ).fetchone()
        if not run:
            return jsonify({"error": "Run not found"}), 404

    # Fuori dal `with`: force_error_jobs apre la propria connessione e segnala
    # gli stop_event, così il worker si ferma davvero invece di restare zombie.
    updated = force_error_jobs(
        "run_id = ? AND status IN ('running', 'pending')",
        (run_id,),
        "force reset by user",
    )

    return jsonify({"ok": True, "updated": updated})


@bp.get("/<int:run_id>/progress")
def run_progress(project_id: int, run_id: int):
    run_jobs = get_run_jobs(run_id, 'run_execution')
    eval_jobs = get_run_jobs(run_id, 'evaluation')

    run_p_raw = run_jobs[0] if run_jobs else {}
    eval_p_raw = eval_jobs[0] if eval_jobs else {}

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

    # Fase 3: ?eval_id= sceglie quale evaluation_versions leggere; default
    # baseline (o la più vecchia se la run non ha baseline storica).
    requested_version_id = request.args.get("eval_id", type=int)
    # ?slim=1: il poller di progress lo chiama ogni 1.5-1.8s — includere risposte
    # generate/contesti recuperati per TUTTE le righe ad ogni tick è il payload
    # dominante (e il JSON.parse lato client) durante una campagna con molti item.
    # Il poller non ha bisogno di questi campi per aggiornare barra di progresso,
    # stato riga e punteggi: li richiede a parte (GET /results/<id>) solo quando
    # l'utente apre davvero il dettaglio di una riga.
    slim = request.args.get("slim") in ("1", "true", "yes")

    with get_db() as conn:
        version_id = resolve_version_id(conn, run_id, requested_version_id)
        if slim:
            rows = conn.execute(
                """SELECT rr.id, rr.status, rr.is_selected, rr.category, rr.query,
                          rr.latency_sec,
                          e.answer_correctness, e.context_relevance,
                          e.faithfulness, e.answer_relevance
                   FROM run_results rr
                   LEFT JOIN evaluations e
                     ON e.result_id = rr.id AND e.evaluation_version_id = ?
                   WHERE rr.run_id = ? ORDER BY rr.id""",
                (version_id, run_id),
            ).fetchall()
            results = [dict(r) for r in rows]
        else:
            # Include lightweight results snapshot so the poller needs only ONE request
            # per tick — avoids the second GET /runs/{id} that caused a race condition
            # where openRunDetail saw status="pending" and skipped starting the poller.
            rows = conn.execute(
                """SELECT rr.id, rr.status, rr.is_selected, rr.category, rr.query,
                          rr.generated_answer, rr.expected_answer, rr.latency_sec,
                          rr.retrieved_contexts, rr.retrieval_scores,
                          e.answer_correctness, e.context_relevance,
                          e.faithfulness, e.answer_relevance
                   FROM run_results rr
                   LEFT JOIN evaluations e
                     ON e.result_id = rr.id AND e.evaluation_version_id = ?
                   WHERE rr.run_id = ? ORDER BY rr.id""",
                (version_id, run_id),
            ).fetchall()
            results = []
            for r in rows:
                it = dict(r)
                it["retrieved_contexts"] = _parse_json_field(it.get("retrieved_contexts"))
                it["retrieval_scores"] = _parse_json_field(it.get("retrieval_scores"))
                results.append(it)

    return jsonify({
        "run": fmt_job(run_p_raw),
        "eval": fmt_job(eval_p_raw),
        "results": results,
        "eval_version_id": version_id,
    })


@bp.get("/<int:run_id>")
def get_run(project_id: int, run_id: int):
    requested_version_id = request.args.get("eval_id", type=int)

    with get_db() as conn:
        run = conn.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
        if not run:
            return jsonify({"error": "Not found"}), 404

        version_id = resolve_version_id(conn, run_id, requested_version_id)
        results = conn.execute(
            """SELECT rr.*, e.answer_correctness, e.context_relevance,
                      e.faithfulness, e.answer_relevance, e.evaluator_model,
                      e.raw_response AS judge_raw_response, e.attempts AS judge_attempts,
                      e.judge_temperature, e.prompt_hash AS judge_prompt_hash,
                      e.evaluated_at
               FROM run_results rr
               LEFT JOIN evaluations e
                 ON e.result_id = rr.id AND e.evaluation_version_id = ?
               WHERE rr.run_id = ? ORDER BY rr.id""",
            (version_id, run_id),
        ).fetchall()
        eval_versions = list_versions(conn, run_id)

    items = []
    for r in results:
        it = dict(r)
        it["retrieved_contexts"] = _parse_json_field(it.get("retrieved_contexts"))
        it["retrieval_scores"] = _parse_json_field(it.get("retrieval_scores"))
        it["raw_response"] = _parse_raw_response(it.get("raw_response"))
        items.append(it)

    return jsonify({
        "run": dict(run),
        "results": items,
        "eval_version_id": version_id,
        "eval_versions": eval_versions,
    })


@bp.get("/<int:run_id>/results/<int:result_id>")
def get_run_result(project_id: int, run_id: int, result_id: int):
    """
    Riga completa (risposta generata, contesti recuperati, raw_response del
    giudice...) di un singolo risultato. Il poller di /progress usa `slim=1`
    e non porta questi campi ad ogni tick (vedi run_progress): quando l'utente
    apre il dettaglio di una riga il cui contenuto pesante non è mai stato
    scaricato (item completato mentre il poller era in modalità slim), il
    frontend richiede la riga qui invece di aspettare il prossimo fetch pieno.
    """
    requested_version_id = request.args.get("eval_id", type=int)
    with get_db() as conn:
        version_id = resolve_version_id(conn, run_id, requested_version_id)
        row = conn.execute(
            """SELECT rr.*, e.answer_correctness, e.context_relevance,
                      e.faithfulness, e.answer_relevance, e.evaluator_model,
                      e.raw_response AS judge_raw_response, e.attempts AS judge_attempts,
                      e.judge_temperature, e.prompt_hash AS judge_prompt_hash,
                      e.evaluated_at
               FROM run_results rr
               LEFT JOIN evaluations e
                 ON e.result_id = rr.id AND e.evaluation_version_id = ?
               WHERE rr.id = ? AND rr.run_id = ?""",
            (version_id, result_id, run_id),
        ).fetchone()

    if not row:
        return jsonify({"error": "Not found"}), 404

    it = dict(row)
    it["retrieved_contexts"] = _parse_json_field(it.get("retrieved_contexts"))
    it["retrieval_scores"] = _parse_json_field(it.get("retrieval_scores"))
    it["raw_response"] = _parse_raw_response(it.get("raw_response"))
    return jsonify(it)


@bp.put("/<int:run_id>")
def update_run(project_id: int, run_id: int):
    data = request.json or {}

    name = data.get("name")
    endpoint = data.get("endpoint")
    rag_model = data.get("rag_model")
    embedding_model = data.get("embedding_model")
    top_k = data.get("top_k")

    if name is not None and not str(name).strip():
        return jsonify({"error": "name is required"}), 400
    if endpoint is not None and not str(endpoint).strip():
        return jsonify({"error": "endpoint is required"}), 400

    if top_k is not None:
        try:
            top_k = int(top_k)
        except (TypeError, ValueError):
            return jsonify({"error": "top_k must be an integer"}), 400
        if top_k < 1:
            return jsonify({"error": "top_k must be >= 1"}), 400

    updates = []
    params = []
    if name is not None:
        updates.append("name = ?")
        params.append(str(name).strip())
    if endpoint is not None:
        updates.append("endpoint = ?")
        params.append(str(endpoint).strip())
    if rag_model is not None:
        updates.append("rag_model = ?")
        params.append(rag_model)
    if embedding_model is not None:
        updates.append("embedding_model = ?")
        params.append(embedding_model)
    if top_k is not None:
        updates.append("top_k = ?")
        params.append(top_k)

    if not updates:
        return jsonify({"ok": True, "updated": 0})

    with get_db() as conn:
        run = conn.execute(
            "SELECT id FROM runs WHERE id = ? AND project_id = ?",
            (run_id, project_id),
        ).fetchone()
        if not run:
            return jsonify({"error": "Run not found"}), 404

        params.extend([run_id, project_id])
        cur = conn.execute(
            f"UPDATE runs SET {', '.join(updates)} WHERE id = ? AND project_id = ?",
            params,
        )

    return jsonify({"ok": True, "updated": cur.rowcount})


@bp.put("/<int:run_id>/selection")
def update_run_selection(project_id: int, run_id: int):
    data = request.json or {}
    selected = data.get("selected")
    if selected is None:
        return jsonify({"error": "selected is required"}), 400

    selected_int = 1 if bool(selected) else 0
    result_ids = data.get("result_ids") or []

    with get_db() as conn:
        run = conn.execute(
            "SELECT id FROM runs WHERE id = ? AND project_id = ?",
            (run_id, project_id),
        ).fetchone()
        if not run:
            return jsonify({"error": "Run not found"}), 404

        if result_ids:
            ids = [int(x) for x in result_ids]
            placeholders = ",".join(["?"] * len(ids))
            params = [selected_int, run_id, *ids]
            cur = conn.execute(
                f"""UPDATE run_results
                   SET is_selected = ?
                   WHERE run_id = ? AND id IN ({placeholders})""",
                params,
            )
            updated = cur.rowcount
        else:
            cur = conn.execute(
                "UPDATE run_results SET is_selected = ? WHERE run_id = ?",
                (selected_int, run_id),
            )
            updated = cur.rowcount

    return jsonify({"ok": True, "updated": updated})


@bp.post("/<int:run_id>/selection/select-unprocessed")
def select_unprocessed(project_id: int, run_id: int):
    with get_db() as conn:
        run = conn.execute(
            "SELECT id FROM runs WHERE id = ? AND project_id = ?",
            (run_id, project_id),
        ).fetchone()
        if not run:
            return jsonify({"error": "Run not found"}), 404

        cur = conn.execute(
            """UPDATE run_results
               SET is_selected = 1
               WHERE run_id = ? AND status = 'pending'""",
            (run_id,),
        )
        updated = cur.rowcount

    return jsonify({"ok": True, "updated": updated})


@bp.delete("/<int:run_id>/results/<int:result_id>")
def delete_result(project_id: int, run_id: int, result_id: int):
    with get_db() as conn:
        run = conn.execute(
            "SELECT id FROM runs WHERE id = ? AND project_id = ?",
            (run_id, project_id),
        ).fetchone()
        if not run:
            return jsonify({"error": "Run not found"}), 404

        conn.execute("DELETE FROM evaluations WHERE result_id = ?", (result_id,))
        cur = conn.execute(
            "DELETE FROM run_results WHERE id = ? AND run_id = ?",
            (result_id, run_id),
        )
        
        if cur.rowcount == 0:
            return jsonify({"error": "Result not found"}), 404
            
    return jsonify({"ok": True})


@bp.delete("/<int:run_id>/results/<int:result_id>/answer")
def clear_generated_answer(project_id: int, run_id: int, result_id: int):
    with get_db() as conn:
        run = conn.execute(
            "SELECT id FROM runs WHERE id = ? AND project_id = ?",
            (run_id, project_id),
        ).fetchone()
        if not run:
            return jsonify({"error": "Run not found"}), 404

        conn.execute("DELETE FROM evaluations WHERE result_id = ?", (result_id,))
        cur = conn.execute(
            """UPDATE run_results 
               SET status = 'pending', 
                   generated_answer = NULL, 
                   raw_response = NULL, 
                   retrieved_contexts = NULL, 
                   retrieval_scores = NULL, 
                   latency_sec = NULL
               WHERE id = ? AND run_id = ?""",
            (result_id, run_id),
        )
        
        if cur.rowcount == 0:
            return jsonify({"error": "Result not found"}), 404

    return jsonify({"ok": True})


@bp.delete("/<int:run_id>/results/<int:result_id>/evaluation")
def clear_evaluation(project_id: int, run_id: int, result_id: int):
    # Fase 3: senza ?eval_id= cancella il giudizio di TUTTI i giudici su questo
    # item (reset completo dell'item, comportamento storico); con ?eval_id=
    # cancella solo quello della versione indicata.
    requested_version_id = request.args.get("eval_id", type=int)

    with get_db() as conn:
        run = conn.execute(
            "SELECT id FROM runs WHERE id = ? AND project_id = ?",
            (run_id, project_id),
        ).fetchone()
        if not run:
            return jsonify({"error": "Run not found"}), 404

        if requested_version_id is not None:
            cur = conn.execute(
                "DELETE FROM evaluations WHERE result_id = ? AND evaluation_version_id = ?",
                (result_id, requested_version_id),
            )
        else:
            cur = conn.execute("DELETE FROM evaluations WHERE result_id = ?", (result_id,))

        if cur.rowcount == 0:
            return jsonify({"error": "Evaluation not found or already deleted"}), 404

    return jsonify({"ok": True})


@bp.post("/<int:run_id>/questions/sync")
def sync_run_questions(project_id: int, run_id: int):
    """Sync run questions with current project golden dataset."""
    data = request.json or {}
    remove_orphans = bool(data.get("remove_orphans", False))

    with get_db() as conn:
        run = conn.execute(
            "SELECT id FROM runs WHERE id = ? AND project_id = ?",
            (run_id, project_id),
        ).fetchone()
        if not run:
            return jsonify({"error": "Run not found"}), 404

        add_cur = conn.execute(
            """INSERT INTO run_results (run_id, golden_item_id, is_selected, category, query, expected_answer)
               SELECT ?, gi.id, 1, gi.category, gi.query, gi.expected_answer
               FROM golden_items gi
               WHERE gi.project_id = ?
                 AND gi.id NOT IN (
                   SELECT rr.golden_item_id FROM run_results rr WHERE rr.run_id = ?
                 )""",
            (run_id, project_id, run_id),
        )
        added = add_cur.rowcount

        orphan_count = conn.execute(
            """SELECT COUNT(*) AS c
               FROM run_results rr
               WHERE rr.run_id = ?
                 AND (
                   rr.golden_item_id IS NULL OR
                   NOT EXISTS (
                     SELECT 1 FROM golden_items gi
                     WHERE gi.id = rr.golden_item_id AND gi.project_id = ?
                   )
                 )""",
            (run_id, project_id),
        ).fetchone()["c"]

        removed = 0
        if remove_orphans and orphan_count > 0:
            del_cur = conn.execute(
                """DELETE FROM run_results
                   WHERE run_id = ?
                     AND (
                       golden_item_id IS NULL OR
                       NOT EXISTS (
                         SELECT 1 FROM golden_items gi
                         WHERE gi.id = run_results.golden_item_id AND gi.project_id = ?
                       )
                     )""",
                (run_id, project_id),
            )
            removed = del_cur.rowcount
            orphan_count = max(0, orphan_count - removed)

    return jsonify({
        "ok": True,
        "added": added,
        "removed": removed,
        "orphans_count": orphan_count,
    })


@bp.put("/<int:run_id>/questions")
def set_run_questions(project_id: int, run_id: int):
    """Replace the run questions with the provided golden item IDs."""
    data = request.json or {}
    question_ids = data.get("question_ids")

    if not isinstance(question_ids, list):
        return jsonify({"error": "question_ids must be a list of integer IDs"}), 400

    try:
        normalized_ids = [int(x) for x in question_ids]
    except (TypeError, ValueError):
        return jsonify({"error": "question_ids must be a list of integer IDs"}), 400

    if any(x <= 0 for x in normalized_ids):
        return jsonify({"error": "question_ids must contain only positive IDs"}), 400

    # Deduplicate while preserving order.
    seen = set()
    normalized_ids = [x for x in normalized_ids if not (x in seen or seen.add(x))]

    with get_db() as conn:
        run = conn.execute(
            "SELECT id FROM runs WHERE id = ? AND project_id = ?",
            (run_id, project_id),
        ).fetchone()
        if not run:
            return jsonify({"error": "Run not found"}), 404

        if normalized_ids:
            placeholders = ",".join("?" for _ in normalized_ids)
            valid_rows = conn.execute(
                f"SELECT id FROM golden_items WHERE project_id = ? AND id IN ({placeholders})",
                (project_id, *normalized_ids),
            ).fetchall()
            valid_ids = {row["id"] for row in valid_rows}
            invalid = [qid for qid in normalized_ids if qid not in valid_ids]
            if invalid:
                return jsonify({"error": f"Invalid golden item IDs: {invalid}"}), 400

            to_remove = conn.execute(
                f"""SELECT id FROM run_results
                    WHERE run_id = ? AND golden_item_id NOT IN ({placeholders})""",
                (run_id, *normalized_ids),
            ).fetchall()
        else:
            to_remove = conn.execute(
                "SELECT id FROM run_results WHERE run_id = ?",
                (run_id,),
            ).fetchall()

        if to_remove:
            result_ids = [row["id"] for row in to_remove]
            placeholders = ",".join("?" for _ in result_ids)
            conn.execute(
                f"DELETE FROM evaluations WHERE result_id IN ({placeholders})",
                result_ids,
            )
            conn.execute(
                f"DELETE FROM run_results WHERE id IN ({placeholders})",
                result_ids,
            )

        if normalized_ids:
            placeholders = ",".join("?" for _ in normalized_ids)
            conn.execute(
                f"""INSERT INTO run_results
                    (run_id, golden_item_id, is_selected, category, query, expected_answer)
                    SELECT ?, gi.id, 1, gi.category, gi.query, gi.expected_answer
                    FROM golden_items gi
                    WHERE gi.project_id = ?
                      AND gi.id IN ({placeholders})
                      AND gi.id NOT IN (
                          SELECT rr.golden_item_id FROM run_results rr WHERE rr.run_id = ?
                      )""",
                (run_id, project_id, *normalized_ids, run_id),
            )

        conn.execute(
            "UPDATE run_results SET is_selected = 1 WHERE run_id = ?",
            (run_id,),
        )

    return jsonify({"ok": True})

@bp.get("/<int:run_id>/summary")
def get_run_summary(project_id: int, run_id: int):
    requested_version_id = request.args.get("eval_id", type=int)

    with get_db() as conn:
        version_id = resolve_version_id(conn, run_id, requested_version_id)

        stats = conn.execute(
            """SELECT
                COUNT(*) as total_count,
                SUM(CASE WHEN status='success' THEN 1 ELSE 0 END) as success_count,
                SUM(CASE WHEN status='error' THEN 1 ELSE 0 END) as error_count,
                SUM(CASE WHEN status='pending' THEN 1 ELSE 0 END) as pending_count
               FROM run_results WHERE run_id = ?""",
            (run_id,)
        ).fetchone()

        evals = conn.execute(
            """SELECT
                COUNT(*) as evaluated_count,
                -- `>= 0` esclude il sentinella -1 (valutazione fallita), coerentemente
                -- con gli export: è un dato mancante, non un punteggio 0-100.
                AVG(CASE WHEN answer_correctness >= 0 THEN answer_correctness END) as avg_correctness,
                AVG(CASE WHEN context_relevance  >= 0 THEN context_relevance  END) as avg_relevance,
                AVG(CASE WHEN faithfulness       >= 0 THEN faithfulness       END) as avg_faithfulness,
                AVG(CASE WHEN answer_relevance   >= 0 THEN answer_relevance   END) as avg_answer_relevance,
                AVG(latency_sec) as avg_latency,
                SUM(CASE WHEN answer_correctness < 0 OR context_relevance < 0
                           OR faithfulness < 0 OR answer_relevance < 0
                         THEN 1 ELSE 0 END) as invalid_eval_count
               FROM evaluations e
               JOIN run_results rr ON e.result_id = rr.id
               WHERE rr.run_id = ? AND rr.status = 'success' AND e.evaluation_version_id = ?""",
            (run_id, version_id)
        ).fetchone()

    res = dict(stats) if stats else {}
    if evals:
        res.update(dict(evals))
    res["eval_version_id"] = version_id
    return jsonify(res)


@bp.get("/<int:run_id>/evaluations")
def get_run_evaluations(project_id: int, run_id: int):
    """Fase 3: elenco delle evaluation_versions di una run (per il selettore giudice)."""
    with get_db() as conn:
        run = conn.execute(
            "SELECT id FROM runs WHERE id = ? AND project_id = ?",
            (run_id, project_id),
        ).fetchone()
        if not run:
            return jsonify({"error": "Run not found"}), 404
        versions = list_versions(conn, run_id)
    return jsonify(versions)


@bp.delete("/<int:run_id>/evaluations/<int:version_id>")
def delete_run_evaluation_version(project_id: int, run_id: int, version_id: int):
    """Fase 3: cancella una evaluation_versions intera. Mai la baseline (§7.4)."""
    with get_db() as conn:
        run = conn.execute(
            "SELECT id FROM runs WHERE id = ? AND project_id = ?",
            (run_id, project_id),
        ).fetchone()
        if not run:
            return jsonify({"error": "Run not found"}), 404

        ok, reason = delete_version(conn, run_id, version_id)
        if not ok:
            if reason == "baseline_protected":
                return jsonify({"error": "La valutazione baseline non può essere cancellata"}), 403
            return jsonify({"error": "Evaluation version not found"}), 404

    return jsonify({"ok": True})


@bp.delete("/<int:run_id>")
def delete_run(project_id: int, run_id: int):
    with get_db() as conn:
        conn.execute("DELETE FROM runs WHERE id = ? AND project_id = ?", (run_id, project_id))
    return jsonify({"ok": True})


@bp.get("/<int:run_id>/export-data")
def export_run(project_id: int, run_id: int):
    with_eval = request.args.get('with_eval', type=int, default=0)
    eval_id = request.args.get('eval_id', type=int)
    data = export_run_json(run_id, include_evaluations=bool(with_eval), evaluation_version_id=eval_id)
    return jsonify(data)


@bp.get("/<int:run_id>/export-multi-judge")
def export_run_multi_judge(project_id: int, run_id: int):
    """Fase 3: export con TUTTE le evaluation_versions della run, non solo la baseline."""
    try:
        data = export_run_multi_judge_json(run_id)
    except ValueError as e:
        return jsonify({"error": str(e)}), 404
    return jsonify(data)