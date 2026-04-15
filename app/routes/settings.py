from __future__ import annotations

from flask import Blueprint, jsonify, request

from ..database import get_db
from ..services.llm_client import OllamaClient

bp = Blueprint("settings", __name__, url_prefix="/api/settings")


@bp.get("/")
def get_settings():
    with get_db() as conn:
        rows = conn.execute("SELECT key, value FROM settings").fetchall()
    # Never expose the full API key value to the frontend
    result = {}
    for row in rows:
        if row["key"] == "google_api_key":
            val = row["value"]
            result[row["key"]] = ("*" * 8 + val[-4:]) if len(val) > 4 else ("set" if val else "")
        else:
            result[row["key"]] = row["value"]
    return jsonify(result)


@bp.put("/")
def update_settings():
    data = request.json or {}
    with get_db() as conn:
        for key, value in data.items():
            # Don't overwrite API key with masked value
            if key == "google_api_key" and value and set(value) <= {"*"}:
                continue
            conn.execute(
                """INSERT INTO settings (key, value, updated_at)
                   VALUES (?, ?, strftime('%Y-%m-%dT%H:%M:%SZ','now'))
                   ON CONFLICT(key) DO UPDATE SET value = excluded.value,
                   updated_at = excluded.updated_at""",
                (key, str(value)),
            )
    return jsonify({"ok": True})


@bp.get("/ollama/models")
def ollama_models():
    with get_db() as conn:
        rows = conn.execute("SELECT key, value FROM settings").fetchall()
    settings = {r["key"]: r["value"] for r in rows}
    client = OllamaClient(
        base_url=settings.get("ollama_base_url", "http://localhost:11434"),
        model="",
    )
    models = client.list_models()
    return jsonify({"models": models})


@bp.get("/ollama/status")
def ollama_status():
    with get_db() as conn:
        rows = conn.execute("SELECT key, value FROM settings").fetchall()
    settings = {r["key"]: r["value"] for r in rows}
    import httpx
    base_url = settings.get("ollama_base_url", "http://localhost:11434")
    try:
        with httpx.Client(timeout=5) as client:
            resp = client.get(f"{base_url}/api/tags")
            ok = resp.status_code == 200
    except Exception:
        ok = False
    return jsonify({"online": ok, "url": base_url})


# ---------------------------------------------------------------------------
# Question Categories API
# ---------------------------------------------------------------------------

@bp.get("/categories")
def get_categories():
    with get_db() as conn:
        rows = conn.execute("SELECT * FROM question_categories").fetchall()
    return jsonify([dict(r) for r in rows])


@bp.post("/categories")
def create_category():
    data = request.json or {}
    name = data.get("name", "").strip()
    description = data.get("description", "").strip()
    prompt_template = data.get("prompt_template", "").strip()

    if not name or not prompt_template:
        return jsonify({"error": "Name and prompt template are required"}), 400

    with get_db() as conn:
        conn.execute(
            "INSERT INTO question_categories (name, description, prompt_template, is_builtin) VALUES (?, ?, ?, 0)",
            (name, description, prompt_template),
        )
    return jsonify({"ok": True}), 201


@bp.put("/categories/<name>")
def update_category(name: str):
    data = request.json or {}
    description = data.get("description", "").strip()
    prompt_template = data.get("prompt_template", "").strip()

    with get_db() as conn:
        row = conn.execute("SELECT is_builtin FROM question_categories WHERE name = ?", (name,)).fetchone()
        if not row:
            return jsonify({"error": "Category not found"}), 404
        if row["is_builtin"]:
            return jsonify({"error": "Cannot modify builtin categories"}), 403

        conn.execute(
            "UPDATE question_categories SET description = ?, prompt_template = ? WHERE name = ?",
            (description, prompt_template, name),
        )
    return jsonify({"ok": True})


@bp.delete("/categories/<name>")
def delete_category(name: str):
    with get_db() as conn:
        row = conn.execute("SELECT is_builtin FROM question_categories WHERE name = ?", (name,)).fetchone()
        if not row:
            return jsonify({"error": "Category not found"}), 404
        if row["is_builtin"]:
            return jsonify({"error": "Cannot delete builtin categories"}), 403

        conn.execute("DELETE FROM question_categories WHERE name = ?", (name,))
    return jsonify({"ok": True})
