"""
Fase 3 — registry dei provider LLM configurabili dalle Impostazioni.

Affiancato a `llm_provider`/`ollama_*`/`google_*` in `settings`, non
sostitutivo (vedi ~/Documents/uni-repos/tesi-magistrale/doc/context/
sperimentazione.md §7.3). Serve soprattutto al ruolo di giudice, per poter
usare famiglie diverse da quella del RAG sotto test.
"""
from __future__ import annotations

import json

from flask import Blueprint, jsonify, request

from ..database import get_db
from ..services.llm_client import GeminiClient, OllamaClient, OpenAICompatibleClient

bp = Blueprint("providers", __name__, url_prefix="/api/settings/providers")

_VALID_KINDS = ("openai_compatible", "ollama", "google")


def _mask_key(value: str | None) -> str:
    if not value:
        return ""
    return ("*" * 8 + value[-4:]) if len(value) > 4 else "set"


def _row_to_dict(row) -> dict:
    d = dict(row)
    try:
        d["models"] = json.loads(d["models"]) if d.get("models") else []
    except (TypeError, ValueError):
        d["models"] = []
    # Non esporre mai la api_key in chiaro al frontend, stesso trattamento di
    # google_api_key in routes/settings.py.
    d["api_key"] = _mask_key(d.get("api_key"))
    return d


@bp.get("/")
def list_providers():
    with get_db() as conn:
        rows = conn.execute("SELECT * FROM llm_providers ORDER BY id").fetchall()
    return jsonify([_row_to_dict(r) for r in rows])


@bp.post("/")
def create_provider():
    data = request.json or {}
    name = (data.get("name") or "").strip()
    kind = (data.get("kind") or "").strip()
    if not name:
        return jsonify({"error": "name is required"}), 400
    if kind not in _VALID_KINDS:
        return jsonify({"error": f"kind must be one of {_VALID_KINDS}"}), 400

    base_url = (data.get("base_url") or "").strip()
    api_key = data.get("api_key") or ""
    models = data.get("models") or []
    notes = data.get("notes") or ""

    with get_db() as conn:
        existing = conn.execute("SELECT id FROM llm_providers WHERE name = ?", (name,)).fetchone()
        if existing:
            return jsonify({"error": f"Provider '{name}' already exists"}), 409
        cur = conn.execute(
            """INSERT INTO llm_providers (name, kind, base_url, api_key, models, notes)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (name, kind, base_url, api_key, json.dumps(models), notes),
        )
    return jsonify({"id": cur.lastrowid}), 201


@bp.put("/<int:provider_id>")
def update_provider(provider_id: int):
    data = request.json or {}

    with get_db() as conn:
        row = conn.execute("SELECT * FROM llm_providers WHERE id = ?", (provider_id,)).fetchone()
        if not row:
            return jsonify({"error": "Provider not found"}), 404

        updates = []
        params: list = []

        if "name" in data:
            name = str(data["name"]).strip()
            if not name:
                return jsonify({"error": "name cannot be empty"}), 400
            updates.append("name = ?")
            params.append(name)
        if "kind" in data:
            kind = str(data["kind"]).strip()
            if kind not in _VALID_KINDS:
                return jsonify({"error": f"kind must be one of {_VALID_KINDS}"}), 400
            updates.append("kind = ?")
            params.append(kind)
        if "base_url" in data:
            updates.append("base_url = ?")
            params.append(str(data["base_url"]).strip())
        if "api_key" in data:
            # Non sovrascrivere con il valore mascherato (stesso trattamento
            # di google_api_key in routes/settings.py.update_settings).
            val = data["api_key"]
            if not (val and set(val) <= {"*"}):
                updates.append("api_key = ?")
                params.append(val)
        if "models" in data:
            updates.append("models = ?")
            params.append(json.dumps(data["models"] or []))
        if "notes" in data:
            updates.append("notes = ?")
            params.append(data["notes"] or "")

        if updates:
            updates.append("updated_at = strftime('%Y-%m-%dT%H:%M:%SZ','now')")
            params.append(provider_id)
            conn.execute(f"UPDATE llm_providers SET {', '.join(updates)} WHERE id = ?", params)

    return jsonify({"ok": True})


@bp.delete("/<int:provider_id>")
def delete_provider(provider_id: int):
    with get_db() as conn:
        # ON DELETE SET NULL su evaluation_versions.provider_id: le versioni
        # già create restano (provider_kind è uno snapshot), solo il link al
        # registro si azzera.
        conn.execute("DELETE FROM llm_providers WHERE id = ?", (provider_id,))
    return jsonify({"ok": True})


def _build_probe_client(provider: dict):
    kind = provider["kind"]
    # Il modello non serve per un test di connettività (list/tags), solo per generate().
    if kind == "openai_compatible":
        return OpenAICompatibleClient(
            base_url=provider.get("base_url") or "", model="", api_key=provider.get("api_key") or ""
        )
    if kind == "ollama":
        return OllamaClient(base_url=provider.get("base_url") or "http://localhost:11434", model="")
    if kind == "google":
        saved_models = json.loads(provider.get("models") or "[]") or []
        test_model = saved_models[0] if saved_models else "gemini-2.0-flash-lite"
        return GeminiClient(api_key=provider.get("api_key") or "", model=test_model)
    raise ValueError(f"Unknown provider kind: {kind}")


@bp.post("/<int:provider_id>/test")
def test_provider(provider_id: int):
    """
    Test di connettività: un giudice mal configurato che fallisce a metà
    campagna costa centinaia di chiamate già spese. Solleva realmente
    l'eccezione del client (test_connection(), non list_models() che
    inghiotte gli errori per l'uso normale nei dropdown).
    """
    with get_db() as conn:
        row = conn.execute("SELECT * FROM llm_providers WHERE id = ?", (provider_id,)).fetchone()
    if not row:
        return jsonify({"error": "Provider not found"}), 404

    provider = dict(row)
    try:
        client = _build_probe_client(provider)
        models = client.test_connection()
        return jsonify({"ok": True, "online": True, "models": models})
    except Exception as exc:
        return jsonify({"ok": True, "online": False, "error": str(exc)})
