from __future__ import annotations

import asyncio
import json
import threading

from flask import Blueprint, jsonify, request

from ..database import get_db
from ..services.runner import run_tests_for_run
from ..services.evaluator import evaluate_run
from ..services.exporter import export_run_json

bp = Blueprint("runs", __name__, url_prefix="/api/projects/<int:project_id>/runs")

# Progress tracker: run_id -> {total, done, current_query, status}
_run_progress: dict[int, dict] = {}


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

        # Load golden items
        golden_items = conn.execute(
            "SELECT * FROM golden_items WHERE project_id = ? ORDER BY id",
            (project_id,),
        ).fetchall()

        if not golden_items:
            return jsonify({"error": "No golden items in dataset"}), 400

        cur = conn.execute(
            """INSERT INTO runs (project_id, version_id, name, status, rag_model,
               embedding_model, top_k, endpoint)
               VALUES (?, ?, ?, 'pending', ?, ?, ?, ?)""",
            (project_id, version_id, name, rag_model, embedding_model, top_k, endpoint),
        )
        run_id = cur.lastrowid

        # Pre-populate run_results as pending
        for item in golden_items:
            conn.execute(
                """INSERT INTO run_results
                   (run_id, golden_item_id, category, query, expected_answer)
                   VALUES (?, ?, ?, ?, ?)""",
                (run_id, item["id"], item["category"], item["query"], item["expected_answer"]),
            )

    return jsonify({"id": run_id}), 201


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

@bp.post("/<int:run_id>/evaluate/cancel")
def cancel_evaluate(project_id: int, run_id: int):
    eval_key = f"eval_{run_id}"
    if eval_key in _run_progress:
        _run_progress[eval_key]["cancel_requested"] = True
    return jsonify({"status": "cancelling"})


@bp.get("/<int:run_id>/progress")
def run_progress(project_id: int, run_id: int):
    run_p = _run_progress.get(run_id, {})
    eval_p = _run_progress.get(f"eval_{run_id}", {})
    return jsonify({"run": run_p, "eval": eval_p})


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

    items = []
    for r in results:
        d = dict(r)
        d["retrieved_contexts"] = _parse_json_field(d.get("retrieved_contexts"))
        d["retrieval_scores"] = _parse_json_field(d.get("retrieval_scores"))
        items.append(d)

    return jsonify({"run": dict(run), "results": items})


@bp.get("/<int:run_id>/summary")
def run_summary(project_id: int, run_id: int):
    with get_db() as conn:
        stats = conn.execute(
            """SELECT
                AVG(e.answer_correctness) as avg_correctness,
                AVG(e.context_relevance) as avg_relevance,
                AVG(e.faithfulness) as avg_faithfulness,
                AVG(e.answer_relevance) as avg_answer_relevance,
                AVG(rr.latency_sec) as avg_latency,
                COUNT(e.id) as evaluated_count,
                COUNT(rr.id) as total_count
               FROM run_results rr
               LEFT JOIN evaluations e ON e.result_id = rr.id
               WHERE rr.run_id = ?""",
            (run_id,),
        ).fetchone()
    return jsonify(dict(stats))


@bp.get("/<int:run_id>/export")
def export_run(project_id: int, run_id: int):
    include_eval = request.args.get("evaluated", "false").lower() == "true"
    data = export_run_json(run_id, include_evaluations=include_eval)
    return jsonify(data)


@bp.delete("/<int:run_id>")
def delete_run(project_id: int, run_id: int):
    with get_db() as conn:
        conn.execute("DELETE FROM runs WHERE id = ? AND project_id = ?", (run_id, project_id))
    return jsonify({"ok": True})
