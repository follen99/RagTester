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
