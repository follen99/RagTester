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
from ..services.llm_client import reset_scope_usage, _resolve_provider_keys, _rate_limiter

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
        # Chiavi abilitate del provider (rotazione multi-chiave, agosto 2026):
        # calcolate una volta per provider, non per modello, dato che sono le
        # stesse per ogni modello dichiarato sullo stesso provider.
        provider_keys = _resolve_provider_keys(dict(p))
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
                # Solo con >=2 chiavi generate_with_limits() usa scope per
                # chiave (scope_key#fingerprint): con 0/1 il consumo resta
                # tutto sotto scope_key, come prima della rotazione.
                "n_keys": len(provider_keys),
                "key_labels": [{"label": k["label"], "fingerprint": k["fingerprint"]} for k in provider_keys],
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
            # I provider builtin (Ollama/Google da Impostazioni) non
            # partecipano alla rotazione multi-chiave: quella vive solo sul
            # registro (llm_providers.api_keys).
            "n_keys": 0,
            "key_labels": [],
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
    today = _today_key()
    with get_db() as conn:
        rows = _list_judge_usable_scopes(conn)
        scope_keys = [r["scope_key"] for r in rows]

        limits_by_scope = {}
        usage_by_scope = {}
        # Consumo PER CHIAVE di oggi (scope_key#fingerprint): una sola query,
        # per prefisso, per tutti gli scope multi-chiave insieme — evitare
        # una query per scope quando i giudici cloud multi-chiave sono pochi
        # ma non zero.
        per_key_usage: dict[str, dict[str, dict]] = {}
        if scope_keys:
            placeholders = ",".join("?" * len(scope_keys))
            for r in conn.execute(
                f"SELECT * FROM model_rate_limits WHERE scope_key IN ({placeholders})", scope_keys
            ).fetchall():
                limits_by_scope[r["scope_key"]] = r

            for r in conn.execute(
                f"SELECT * FROM model_rate_usage WHERE scope_key IN ({placeholders}) AND day_key = ?",
                scope_keys + [today],
            ).fetchall():
                usage_by_scope[r["scope_key"]] = r

            multi_key_scopes = [r["scope_key"] for r in rows if r.get("n_keys", 0) >= 2]
            if multi_key_scopes:
                like_clauses = " OR ".join(["scope_key LIKE ?"] * len(multi_key_scopes))
                like_params = [f"{s}#%" for s in multi_key_scopes]
                for r in conn.execute(
                    f"SELECT * FROM model_rate_usage WHERE ({like_clauses}) AND day_key = ?",
                    like_params + [today],
                ).fetchall():
                    base_scope, _, fingerprint = r["scope_key"].partition("#")
                    per_key_usage.setdefault(base_scope, {})[fingerprint] = r

    result = []
    for row in rows:
        limit_row = limits_by_scope.get(row["scope_key"])
        usage_row = usage_by_scope.get(row["scope_key"])
        tpm = limit_row["tpm"] if limit_row else 0
        rpm = limit_row["rpm"] if limit_row else 0
        rpd = limit_row["rpd"] if limit_row else 0
        n_keys = row.get("n_keys", 0)

        entry = {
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
            # Raffreddamento residuo dopo un rifiuto per quota
            # (RateLimiter.mark_rejected) — 0 = non in raffreddamento. Con 0/1
            # chiave si legge dallo scope base; con la rotazione si somma
            # sotto (max fra le chiavi: il giudice è di nuovo utilizzabile
            # appena ANCHE UNA sola chiave esce dal raffreddamento, ma qui si
            # mostra il caso peggiore per non far sembrare tutto libero
            # quando in realtà solo una chiave lo è).
            "cooldown_seconds": round(_rate_limiter.snapshot(row["scope_key"]).get("cooldown_remaining_sec", 0.0)),
        }

        if n_keys >= 2 and bool(limit_row):
            # Con la rotazione attiva, il limite configurato resta quello
            # PER CHIAVE (model_rate_limits non cambia significato): qui si
            # espone anche l'aggregato effettivo e il dettaglio per chiave,
            # senza cui "500" in tabella non spiegherebbe perché la campagna
            # ne sta consentendo 1500.
            usage_by_fp = per_key_usage.get(row["scope_key"], {})
            per_key = []
            agg_requests = agg_tokens = 0
            cooldowns = []
            for k in row["key_labels"]:
                u = usage_by_fp.get(k["fingerprint"])
                req = u["requests"] if u else 0
                tok = u["tokens"] if u else 0
                agg_requests += req
                agg_tokens += tok
                key_cooldown = round(
                    _rate_limiter.snapshot(f"{row['scope_key']}#{k['fingerprint']}").get("cooldown_remaining_sec", 0.0)
                )
                cooldowns.append(key_cooldown)
                per_key.append({"label": k["label"], "requests": req, "tokens": tok, "cooldown_seconds": key_cooldown})
            entry["effective_tpm"] = tpm * n_keys
            entry["effective_rpm"] = rpm * n_keys
            entry["effective_rpd"] = rpd * n_keys
            entry["per_key_usage"] = per_key
            # L'aggregato per chiave è la vista onesta del consumo odierno
            # quando la rotazione è attiva: lo scope base da solo non
            # accumula nulla (generate_with_limits scrive sui sotto-scope).
            entry["usage"] = {"day_key": today, "requests": agg_requests, "tokens": agg_tokens}
            # Il giudice torna utilizzabile appena la PRIMA chiave esce dal
            # raffreddamento (round-robin ne prova un'altra) — il minimo, non
            # lo scope base che con la rotazione non viene mai marcato da solo.
            entry["cooldown_seconds"] = min(cooldowns) if cooldowns else 0

        result.append(entry)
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
