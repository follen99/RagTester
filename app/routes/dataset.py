from __future__ import annotations

import threading
import json
from uuid import uuid4

from flask import Blueprint, jsonify, request, current_app

from ..database import get_db
from ..services.doc_parser import parse_document, SUPPORTED_EXTENSIONS
from ..services.question_gen import generate_questions_from_document
from ..services.exporter import export_golden_dataset_json
from ..services.job_manager import (
    create_job, update_job_progress, set_job_done, set_job_error,
    request_cancel, is_cancel_requested, set_job_cancelled,
    register_stop_event, unregister_stop_event, signal_stop_event,
    start_job_heartbeat,
)

bp = Blueprint("dataset", __name__, url_prefix="/api/projects/<int:project_id>/dataset")


def _get_settings() -> dict[str, str]:
    with get_db() as conn:
        rows = conn.execute("SELECT key, value FROM settings").fetchall()
    return {r["key"]: r["value"] for r in rows}


# ── Golden items ────────────────────────────────────────────────────────────

@bp.get("/")
def list_items(project_id: int):
    with get_db() as conn:
        rows = conn.execute(
            "SELECT * FROM golden_items WHERE project_id = ? ORDER BY id",
            (project_id,),
        ).fetchall()
    return jsonify([dict(r) for r in rows])


@bp.post("/")
def create_item(project_id: int):
    data = request.json
    query = (data.get("query") or "").strip()
    expected = (data.get("expected_answer") or "").strip()
    if not query or not expected:
        return jsonify({"error": "query and expected_answer are required"}), 400

    with get_db() as conn:
        cur = conn.execute(
            """INSERT INTO golden_items (project_id, query, expected_answer, source_file, category)
               VALUES (?, ?, ?, ?, ?)""",
            (project_id, query, expected, data.get("source_file", ""), data.get("category", "standard")),
        )
    return jsonify({"id": cur.lastrowid}), 201


@bp.post("/import")
def import_dataset(project_id: int):
    data = request.json
    items = data.get("items", [])
    mode = data.get("mode", "append")

    if not isinstance(items, list):
        return jsonify({"error": "items must be a list"}), 400

    with get_db() as conn:
        if mode == "replace":
            conn.execute("DELETE FROM golden_items WHERE project_id = ?", (project_id,))

        for item in items:
            query = (item.get("query") or "").strip()
            expected = (item.get("expected_answer") or "").strip()
            if not query or not expected:
                continue

            conn.execute(
                """INSERT INTO golden_items (project_id, query, expected_answer, source_file, category)
                   VALUES (?, ?, ?, ?, ?)""",
                (
                    project_id,
                    query,
                    expected,
                    item.get("source_file", ""),
                    item.get("category", "standard"),
                ),
            )
    return jsonify({"imported": len(items), "ok": True})


@bp.put("/items/<int:item_id>")
def update_item(project_id: int, item_id: int):
    data = request.json
    with get_db() as conn:
        conn.execute(
            """UPDATE golden_items SET query = ?, expected_answer = ?, source_file = ?,
               category = ?, updated_at = strftime('%Y-%m-%dT%H:%M:%SZ','now')
               WHERE id = ? AND project_id = ?""",
            (
                data.get("query"),
                data.get("expected_answer"),
                data.get("source_file", ""),
                data.get("category", "standard"),
                item_id,
                project_id,
            ),
        )
    return jsonify({"ok": True})


@bp.delete("/items/<int:item_id>")
def delete_item(project_id: int, item_id: int):
    with get_db() as conn:
        conn.execute(
            "DELETE FROM golden_items WHERE id = ? AND project_id = ?",
            (item_id, project_id),
        )
    return jsonify({"ok": True})


# ── Documents ────────────────────────────────────────────────────────────────

@bp.get("/documents")
def list_documents(project_id: int):
    with get_db() as conn:
        rows = conn.execute(
            "SELECT id, filename, created_at FROM documents WHERE project_id = ? ORDER BY id",
            (project_id,),
        ).fetchall()
    return jsonify([dict(r) for r in rows])


@bp.post("/documents")
def upload_document(project_id: int):
    if "file" not in request.files:
        return jsonify({"error": "No file provided"}), 400

    file = request.files["file"]
    filename = file.filename or "unknown"
    ext = "." + filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if ext not in SUPPORTED_EXTENSIONS:
        return jsonify({
            "error": f"Unsupported file type. Supported: {', '.join(SUPPORTED_EXTENSIONS)}"
        }), 400

    raw = file.read()
    content = parse_document(filename, raw)

    with get_db() as conn:
        cur = conn.execute(
            "INSERT INTO documents (project_id, filename, content) VALUES (?, ?, ?)",
            (project_id, filename, content),
        )
        doc_id = cur.lastrowid

    return jsonify({"id": doc_id, "filename": filename}), 201


@bp.delete("/documents/<int:doc_id>")
def delete_document(project_id: int, doc_id: int):
    with get_db() as conn:
        conn.execute(
            "DELETE FROM documents WHERE id = ? AND project_id = ?",
            (doc_id, project_id),
        )
    return jsonify({"ok": True})


# ── Question generation ───────────────────────────────────────────────────────

@bp.post("/generate")
def generate_questions(project_id: int):
    data = request.json or {}
    doc_id = data.get("doc_id")
    n_questions = int(data.get("n_questions", 5))
    category_name = data.get("category_name", "standard")
    
    # Crea job nel database
    job_key = create_job('question_gen', project_id)

    with get_db() as conn:
        # Get category template
        cat_row = conn.execute(
            "SELECT prompt_template FROM question_categories WHERE name = ?",
            (category_name,)
        ).fetchone()
        category_prompt = cat_row["prompt_template"] if cat_row else "Genera domande fattuali e dirette sulle informazioni principali del testo."

        # Get existing queries to avoid duplicates
        if doc_id:
            existing_rows = conn.execute(
                "SELECT query FROM golden_items WHERE project_id = ? AND source_file = (SELECT filename FROM documents WHERE id = ?)",
                (project_id, doc_id)
            ).fetchall()
            doc_row = conn.execute(
                "SELECT * FROM documents WHERE id = ? AND project_id = ?",
                (doc_id, project_id),
            ).fetchone()
            docs = [doc_row] if doc_row else []
        else:
            existing_rows = conn.execute(
                "SELECT query FROM golden_items WHERE project_id = ?",
                (project_id,)
            ).fetchall()
            docs = conn.execute(
                "SELECT * FROM documents WHERE project_id = ?",
                (project_id,),
            ).fetchall()

    existing_queries = [r["query"] for r in existing_rows]

    if not docs:
        return jsonify({"error": "No documents found"}), 404

    settings = _get_settings()

    # stop_event lets a Stop click abort an in-flight LLM call immediately,
    # not just once the current document finishes (same mechanism used for
    # run execution / evaluation — see job_manager.py).
    stop_event = threading.Event()
    register_stop_event(job_key, stop_event)

    def _run():
        total_added = 0
        # Heartbeat: la generazione su un documento lungo può superare la soglia
        # di staleness senza che il job sia morto (doc/patch.md B2).
        stop_heartbeat = start_job_heartbeat(job_key)
        try:
            for idx, doc in enumerate(docs):
                # Controlla cancellazione
                if is_cancel_requested(job_key):
                    stop_event.set()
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
                    existing_queries=existing_queries,
                    stop_event=stop_event,
                )
                with get_db() as conn:
                    for item in items:
                        conn.execute(
                            """INSERT INTO golden_items (project_id, query, expected_answer, source_file, category)
                               VALUES (?, ?, ?, ?, ?)""",
                            (project_id, item["query"], item["expected_answer"], item["source_file"], item["category"])
                        )
                        total_added += 1
                        # Update existing queries to avoid duplicates within the same job run
                        existing_queries.append(item["query"])

            set_job_done(job_key, {"added": total_added})
        except StopIteration:
            set_job_cancelled(job_key)
        except Exception as exc:
            set_job_error(job_key, str(exc))
        finally:
            stop_heartbeat()
            unregister_stop_event(job_key)

    threading.Thread(target=_run, daemon=True).start()
    return jsonify({"job_key": job_key, "status": "running"}), 202

@bp.post("/generate/cancel/<path:job_key>")
def cancel_generation(project_id: int, job_key: str):
    if request_cancel(job_key):
        signal_stop_event(job_key)
        return jsonify({"status": "cancelling"})
    return jsonify({"error": "Job not found"}), 404

@bp.get("/generate/status/<path:job_key>")
def generation_status(project_id: int, job_key: str):
    from ..services.job_manager import get_job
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


# ── Export ────────────────────────────────────────────────────────────────────

@bp.get("/export")
def export_dataset(project_id: int):
    data = export_golden_dataset_json(project_id)
    return jsonify(data)
