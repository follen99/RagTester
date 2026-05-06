from __future__ import annotations

import asyncio
import json
import threading

from flask import Blueprint, jsonify, request

from ..database import get_db
from ..services.runner import run_tests_for_run
from ..services.evaluator import evaluate_run
from ..services.exporter import export_run_json
from ..services.job_manager import (
    create_job, update_job_progress, set_job_done, set_job_error,
    request_cancel, is_cancel_requested, set_job_cancelled, get_run_jobs
)

bp = Blueprint("runs", __name__, url_prefix="/api/projects/<int:project_id>/runs")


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
                      COUNT(e.id) as evaluated_count
               FROM runs r
               LEFT JOIN run_results rr ON rr.run_id = r.id
               LEFT JOIN evaluations e ON e.result_id = rr.id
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
        top_k = int(data.get("top_k") or settings.get("default_top_k", 8))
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
    # Controlla se c'è già un job running per questa run
    existing = get_run_jobs(run_id, 'run_execution')
    if any(j["status"] == 'running' for j in existing):
        return jsonify({"error": "Run already in progress"}), 409

    data = request.json or {}
    mode = data.get("mode", "resume") # 'resume', 'append', o 'overwrite'

    with get_db() as conn:
        if mode == "overwrite":
            # Elimina le valutazioni esistenti e resetta lo stato dei risultati
            conn.execute("DELETE FROM evaluations WHERE result_id IN (SELECT id FROM run_results WHERE run_id = ?)", (run_id,))
            conn.execute("""UPDATE run_results SET status = 'pending', generated_answer = NULL, raw_response = NULL,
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

@bp.post("/<int:run_id>/execute/cancel")
def cancel_run(project_id: int, run_id: int):
    # Trova il job più recente per questa run
    jobs = get_run_jobs(run_id, 'run_execution')
    for job in jobs:
        if job["status"] == 'running':
            if request_cancel(job["job_key"]):
                return jsonify({"status": "cancelling"})
    return jsonify({"status": "no_active_job"})

@bp.post("/<int:run_id>/evaluate")
def evaluate(project_id: int, run_id: int):
    # Controlla job esistente
    existing = get_run_jobs(run_id, 'evaluation')
    if any(j["status"] == 'running' for j in existing):
        return jsonify({"error": "Evaluation already in progress"}), 409

    data = request.json or {}
    mode = data.get("mode", "resume")

    with get_db() as conn:
        run = conn.execute(
            "SELECT id FROM runs WHERE id = ? AND project_id = ?",
            (run_id, project_id),
        ).fetchone()
        if not run:
            return jsonify({"error": "Run not found"}), 404

        if mode == "overwrite":
            conn.execute(
                """DELETE FROM evaluations
                   WHERE result_id IN (
                     SELECT id FROM run_results
                     WHERE run_id = ? AND is_selected = 1 AND status = 'success'
                   )""",
                (run_id,),
            )
            eligible = conn.execute(
                """SELECT COUNT(*) AS c FROM run_results
                   WHERE run_id = ? AND is_selected = 1 AND status = 'success'""",
                (run_id,),
            ).fetchone()["c"]
        else:
            eligible = conn.execute(
                """SELECT COUNT(*) AS c FROM run_results rr
                   LEFT JOIN evaluations e ON e.result_id = rr.id
                   WHERE rr.run_id = ?
                     AND rr.is_selected = 1
                     AND rr.status = 'success'
                     AND e.id IS NULL""",
                (run_id,),
            ).fetchone()["c"]

    if not eligible:
        return jsonify({
            "error": "No selected answered questions available for evaluation"
        }), 400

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

@bp.post("/<int:run_id>/evaluate/cancel")
def cancel_evaluate(project_id: int, run_id: int):
    jobs = get_run_jobs(run_id, 'evaluation')
    for job in jobs:
        if job["status"] == 'running':
            if request_cancel(job["job_key"]):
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

        cur = conn.execute(
            """UPDATE async_jobs
               SET status = 'error',
                   error_msg = 'force reset by user',
                   cancel_requested = 1,
                   updated_at = strftime('%Y-%m-%dT%H:%M:%SZ','now')
               WHERE run_id = ? AND status IN ('running', 'pending')""",
            (run_id,),
        )
        updated = cur.rowcount

    return jsonify({"ok": True, "updated": updated})


@bp.get("/<int:run_id>/progress")
def run_progress(project_id: int, run_id: int):
    # Ottieni job più recenti per run ed eval
    run_jobs = get_run_jobs(run_id, 'run_execution')
    eval_jobs = get_run_jobs(run_id, 'evaluation')

    # Prendi il più recente di ogni tipo
    run_p_raw = run_jobs[0] if run_jobs else {}
    eval_p_raw = eval_jobs[0] if eval_jobs else {}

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
        "run": fmt_job(run_p_raw),
        "eval": fmt_job(eval_p_raw)
    })


@bp.get("/<int:run_id>")
def get_run(project_id: int, run_id: int):
    with get_db() as conn:
        run = conn.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
        if not run:
            return jsonify({"error": "Not found"}), 404
        results = conn.execute(
            """SELECT rr.*, e.answer_correctness, e.context_relevance,
                      e.faithfulness, e.answer_relevance, e.evaluator_model
               FROM run_results rr
               LEFT JOIN evaluations e ON e.result_id = rr.id
               WHERE rr.run_id = ? ORDER BY rr.id""",
            (run_id,),
        ).fetchall()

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

    items = []
    for r in results:
        it = dict(r)
        it["retrieved_contexts"] = _parse_json_field(it.get("retrieved_contexts"))
        it["retrieval_scores"] = _parse_json_field(it.get("retrieval_scores"))
        it["raw_response"] = _parse_raw_response(it.get("raw_response"))
        items.append(it)

    return jsonify({"run": dict(run), "results": items})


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
    with get_db() as conn:
        run = conn.execute(
            "SELECT id FROM runs WHERE id = ? AND project_id = ?",
            (run_id, project_id),
        ).fetchone()
        if not run:
            return jsonify({"error": "Run not found"}), 404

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
    with get_db() as conn:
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
                AVG(answer_correctness) as avg_correctness,
                AVG(context_relevance) as avg_relevance,
                AVG(faithfulness) as avg_faithfulness,
                AVG(answer_relevance) as avg_answer_relevance,
                AVG(latency_sec) as avg_latency
               FROM evaluations e
               JOIN run_results rr ON e.result_id = rr.id
               WHERE rr.run_id = ? AND rr.status = 'success'""",
            (run_id,)
        ).fetchone()
        
    res = dict(stats) if stats else {}
    if evals:
        res.update(dict(evals))
    return jsonify(res)


@bp.delete("/<int:run_id>")
def delete_run(project_id: int, run_id: int):
    with get_db() as conn:
        conn.execute("DELETE FROM runs WHERE id = ? AND project_id = ?", (run_id, project_id))
    return jsonify({"ok": True})


@bp.get("/<int:run_id>/export-data")
def export_run(project_id: int, run_id: int):
    with_eval = request.args.get('with_eval', type=int, default=0)
    data = export_run_json(run_id, include_evaluations=bool(with_eval))
    return jsonify(data)
