from __future__ import annotations

from flask import Blueprint, jsonify, request
import httpx

from ..database import get_db
from ..services.llm_client import OllamaClient
from ..services import model_identity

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
    base_url = settings.get("ollama_base_url", "http://localhost:11434")
    models = []
    llm_models = []
    embedding_models = []

    def _is_embedding_model(model: dict) -> bool:
        name = str(model.get("name") or "").lower()
        details = model.get("details") or {}
        families = details.get("families") or []
        parts = [
            name,
            str(details.get("family") or ""),
            str(details.get("architecture") or ""),
            str(details.get("format") or ""),
            str(details.get("parameter_size") or ""),
            " ".join(str(f) for f in families),
        ]
        haystack = " ".join(parts).lower()

        embedding_markers = (
            "embed",
            "embedding",
            "nomic-embed",
            "mxbai",
            "bge",
            "e5",
            "jina-embeddings",
            "snowflake-arctic-embed",
            "all-minilm",
        )
        llm_markers = (
            "llama",
            "qwen",
            "mistral",
            "gemma",
            "phi",
            "deepseek",
            "mixtral",
            "command-r",
        )
        if any(marker in haystack for marker in embedding_markers):
            return True
        if any(marker in haystack for marker in llm_markers):
            return False
        return False

    try:
        with httpx.Client(timeout=10) as client:
            resp = client.get(f"{base_url}/api/tags")
            resp.raise_for_status()
            raw_models = resp.json().get("models", [])

        models = [m.get("name", "") for m in raw_models if m.get("name")]
        for model in raw_models:
            model_name = model.get("name")
            if not model_name:
                continue
            if _is_embedding_model(model):
                embedding_models.append(model_name)
            else:
                llm_models.append(model_name)
    except Exception:
        # Fallback to existing client behavior if tags metadata cannot be read.
        client = OllamaClient(base_url=base_url, model="")
        models = client.list_models()
        llm_models = list(models)

    # If model type detection is inconclusive, avoid hiding usable models.
    if not llm_models:
        llm_models = list(models)
    if not embedding_models:
        embedding_models = list(models)

    return jsonify(
        {
            "models": models,
            "llm_models": llm_models,
            "embedding_models": embedding_models,
        }
    )


@bp.get("/ollama/status")
def ollama_status():
    with get_db() as conn:
        rows = conn.execute("SELECT key, value FROM settings").fetchall()
    settings = {r["key"]: r["value"] for r in rows}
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


# ---------------------------------------------------------------------------
# Identità dei modelli (services/model_identity.py) — override manuali per i
# casi in cui l'euristica di normalizzazione sbaglia famiglia/base_id. Globale
# come llm_providers/model_rate_limits, non per-progetto: un modello ha la
# stessa identità ovunque compaia.
# ---------------------------------------------------------------------------

@bp.get("/model-aliases")
def list_model_aliases():
    with get_db() as conn:
        rows = conn.execute("SELECT * FROM model_aliases ORDER BY raw_name").fetchall()
    return jsonify([dict(r) for r in rows])


@bp.put("/model-aliases/<path:raw_name>")
def upsert_model_alias(raw_name: str):
    data = request.json or {}
    family = (data.get("family") or "").strip()
    base_id = (data.get("base_id") or "").strip()
    if not family or not base_id:
        return jsonify({"error": "family e base_id sono obbligatori"}), 400
    with get_db() as conn:
        model_identity.set_alias(
            conn, raw_name, family, base_id,
            variant=(data.get("variant") or "").strip() or None,
            notes=(data.get("notes") or "").strip() or None,
        )
    return jsonify({"ok": True})


@bp.delete("/model-aliases/<path:raw_name>")
def remove_model_alias(raw_name: str):
    with get_db() as conn:
        model_identity.delete_alias(conn, raw_name)
    return jsonify({"ok": True})


@bp.post("/model-aliases/preview")
def preview_model_identity():
    """Body: {"names": [...]}. Anteprima dell'identità derivata (senza override) — usata dal preflight della campagna per spiegare cosa l'euristica ha capito."""
    names = (request.json or {}).get("names") or []
    return jsonify({name: model_identity.normalize(name) for name in names})
