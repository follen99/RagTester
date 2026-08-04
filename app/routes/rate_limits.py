"""
Rate limits per singolo modello-giudice (Fase 3, multi-giudice): affianca e
sostituisce l'uso del vecchio budget globale `llm_tpm`/`llm_rpm`/`llm_rpd` in
`settings`, ora inerte (vedi migrazione one-shot in
database.py::_migrate_global_rate_limits_to_scoped). Un modello senza riga in
`model_rate_limits` è illimitato — è così che un giudice appena aggiunto parte
senza limiti finché l'utente non li configura esplicitamente qui.
"""
from __future__ import annotations

import json
import logging
from datetime import datetime, timezone

from flask import Blueprint, jsonify, request

from ..database import get_db
from ..services.llm_client import reset_scope_usage

logger = logging.getLogger(__name__)

bp = Blueprint("rate_limits", __name__, url_prefix="/api/settings/rate-limits")


def _today_key() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def _list_judge_usable_scopes(conn) -> list[dict]:
    """
    Ogni (provider, modello) selezionabile come giudice (o come generatore del
    dataset, che condivide lo stesso limitatore): un provider dal registro per
    ciascun modello dichiarato, più i modelli di default configurati per i
    provider builtin (Ollama/Google) da Impostazioni.
    """
    scopes: dict[str, dict] = {}

    providers = conn.execute("SELECT * FROM llm_providers ORDER BY name").fetchall()
    for p in providers:
        try:
            models = json.loads(p["models"]) if p["models"] else []
        except (TypeError, ValueError):
            models = []
        for model in models:
            if not model:
                continue
            scope_key = f"p{p['id']}::{model}"
            scopes[scope_key] = {
                "scope_key": scope_key,
                "provider_label": p["name"],
                "provider_id": p["id"],
                "provider_kind": p["kind"],
                "model": model,
                "is_builtin": False,
            }

    settings_rows = conn.execute(
        "SELECT key, value FROM settings WHERE key IN "
        "('llm_provider','ollama_model','google_model','evaluator_model',"
        "'question_gen_model','judge_provider_id','question_gen_provider_id')"
    ).fetchall()
    settings = {r["key"]: r["value"] for r in settings_rows}

    def _add_builtin(kind: str, model: str, label: str) -> None:
        model = (model or "").strip()
        if not model:
            return
        scope_key = f"default:{kind}::{model}"
        scopes.setdefault(scope_key, {
            "scope_key": scope_key,
            "provider_label": label,
            "provider_id": None,
            "provider_kind": kind,
            "model": model,
            "is_builtin": True,
        })

    _add_builtin("ollama", settings.get("ollama_model"), "Ollama (default)")
    _add_builtin("google", settings.get("google_model"), "Google Gemini (default)")

    # Override per ruolo (Model per Phase) SENZA un provider dal registro
    # selezionato: usano il provider builtin corrente (llm_provider), con un
    # modello diverso da quello di default — stessa risoluzione di
    # get_llm_client() in llm_client.py.
    current_kind = "google" if settings.get("llm_provider") == "google" else "ollama"
    current_label = "Google Gemini (default)" if current_kind == "google" else "Ollama (default)"
    if not (settings.get("judge_provider_id") or "").strip():
        _add_builtin(current_kind, settings.get("evaluator_model"), current_label)
    if not (settings.get("question_gen_provider_id") or "").strip():
        _add_builtin(current_kind, settings.get("question_gen_model"), current_label)

    return sorted(scopes.values(), key=lambda r: (not r["is_builtin"], r["provider_label"], r["model"]))


@bp.get("/")
def list_rate_limits():
    with get_db() as conn:
        rows = _list_judge_usable_scopes(conn)
        scope_keys = [r["scope_key"] for r in rows]

        limits_by_scope = {}
        usage_by_scope = {}
        if scope_keys:
            placeholders = ",".join("?" * len(scope_keys))
            for r in conn.execute(
                f"SELECT * FROM model_rate_limits WHERE scope_key IN ({placeholders})", scope_keys
            ).fetchall():
                limits_by_scope[r["scope_key"]] = r

            today = _today_key()
            usage_params = scope_keys + [today]
            for r in conn.execute(
                f"SELECT * FROM model_rate_usage WHERE scope_key IN ({placeholders}) AND day_key = ?",
                usage_params,
            ).fetchall():
                usage_by_scope[r["scope_key"]] = r

    today = _today_key()
    result = []
    for row in rows:
        limit_row = limits_by_scope.get(row["scope_key"])
        usage_row = usage_by_scope.get(row["scope_key"])
        tpm = limit_row["tpm"] if limit_row else 0
        rpm = limit_row["rpm"] if limit_row else 0
        rpd = limit_row["rpd"] if limit_row else 0
        result.append({
            **row,
            "tpm": tpm,
            "rpm": rpm,
            "rpd": rpd,
            "has_limits": bool(limit_row),
            "usage": {
                "day_key": today,
                "requests": usage_row["requests"] if usage_row else 0,
                "tokens": usage_row["tokens"] if usage_row else 0,
            },
        })
    return jsonify(result)


@bp.put("/<path:scope_key>")
def save_rate_limit(scope_key: str):
    data = request.json or {}

    def _to_int(value) -> int:
        try:
            return max(0, int(float(value)))
        except (TypeError, ValueError):
            return 0

    tpm = _to_int(data.get("tpm"))
    rpm = _to_int(data.get("rpm"))
    rpd = _to_int(data.get("rpd"))

    with get_db() as conn:
        if tpm <= 0 and rpm <= 0 and rpd <= 0:
            # Nessun limite = nessuna riga: un solo modo di rappresentare
            # "illimitato", coerente con lo stato di un modello mai configurato.
            conn.execute("DELETE FROM model_rate_limits WHERE scope_key = ?", (scope_key,))
            logger.info("Rate limits rimossi per scope '%s' (illimitato)", scope_key)
            return jsonify({"ok": True, "has_limits": False})

        rows = _list_judge_usable_scopes(conn)
        meta = next((r for r in rows if r["scope_key"] == scope_key), None)
        if meta is None:
            return jsonify({"error": "Scope non riconosciuto: nessun modello-giudice corrisponde"}), 404

        conn.execute(
            """INSERT INTO model_rate_limits (scope_key, provider_id, provider_kind, model, tpm, rpm, rpd, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, strftime('%Y-%m-%dT%H:%M:%SZ','now'))
               ON CONFLICT(scope_key) DO UPDATE SET
                 tpm = excluded.tpm, rpm = excluded.rpm, rpd = excluded.rpd,
                 updated_at = excluded.updated_at""",
            (scope_key, meta["provider_id"], meta["provider_kind"], meta["model"], tpm, rpm, rpd),
        )
    logger.info("Rate limits aggiornati per scope '%s': tpm=%s rpm=%s rpd=%s", scope_key, tpm, rpm, rpd)
    return jsonify({"ok": True, "has_limits": True})


@bp.post("/<path:scope_key>/reset-usage")
def reset_rate_limit_usage(scope_key: str):
    reset_scope_usage(scope_key)
    logger.info("Contatore di oggi azzerato per scope '%s'", scope_key)
    return jsonify({"ok": True})
