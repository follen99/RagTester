"""
Fase 3 — registry dei provider LLM configurabili dalle Impostazioni.

Affiancato a `llm_provider`/`ollama_*`/`google_*` in `settings`, non
sostitutivo (vedi ~/Documents/uni-repos/tesi-magistrale/doc/context/
sperimentazione.md §7.3). Serve soprattutto al ruolo di giudice, per poter
usare famiglie diverse da quella del RAG sotto test.
"""
from __future__ import annotations

import json
import logging

from flask import Blueprint, jsonify, request

from ..database import get_db
from ..services.llm_client import (
    GeminiClient,
    OllamaClient,
    OpenAICompatibleClient,
    get_llm_client,
    get_llm_client_for_version,
)

logger = logging.getLogger(__name__)

bp = Blueprint("providers", __name__, url_prefix="/api/settings/providers")

_VALID_KINDS = ("openai_compatible", "ollama", "google")


def _mask_key(value: str | None) -> str:
    if not value:
        return ""
    return ("*" * 8 + value[-4:]) if len(value) > 4 else "set"


def _parse_api_keys(raw: str | None) -> list[dict]:
    if not raw:
        return []
    try:
        parsed = json.loads(raw)
    except (TypeError, ValueError):
        return []
    return parsed if isinstance(parsed, list) else []


def _merge_api_keys(existing_raw: str | None, incoming: list, legacy_key: str | None = None) -> list[dict]:
    """
    Fonde l'elenco chiavi in arrivo con quello salvato, POSIZIONE per
    posizione — stesso trattamento anti-sovrascrittura del singolo `api_key`
    legacy (vedi update_provider sotto): un valore mascherato (solo '*', o
    vuoto per una posizione già esistente) NON sostituisce la chiave salvata
    a quella posizione, così etichetta o interruttore si possono cambiare
    senza reincollare la chiave. Una posizione NUOVA (oltre la lunghezza di
    quella salvata) richiede un valore reale: non c'è nulla da cui ricadere.

    `legacy_key`: il singolo `api_key` di un provider che non ha MAI popolato
    `api_keys` (i due provider preesistenti alla rotazione, es. 'Google
    Free'). Senza questo, aggiungere una seconda chiave dall'editor
    obbligherebbe a reincollare la prima, che il form mostra comunque già
    mascherata in posizione 0 — la UI e il backend devono concordare su cosa
    rappresenta quella riga.
    """
    existing = _parse_api_keys(existing_raw)
    if not existing and legacy_key:
        existing = [{"label": "", "key": legacy_key, "enabled": True}]
    merged = []
    for i, entry in enumerate(incoming or []):
        if not isinstance(entry, dict):
            continue
        label = str(entry.get("label") or "").strip()
        enabled = bool(entry.get("enabled", True))
        raw_key = entry.get("key")
        # Mascherata = contiene un asterisco (es. "********0000", 8 asterischi
        # + ultimi 4 caratteri reali — vedi _mask_key): NON "tutta di
        # asterischi", che non riconoscerebbe questo formato e finirebbe per
        # salvare la stringa mascherata al posto della chiave vera. Stessa
        # convenzione del singolo `api_key` legacy lato frontend
        # (`!api_key.includes("*")` in settings.js).
        is_masked = not raw_key or "*" in str(raw_key)
        if is_masked:
            if i < len(existing) and existing[i].get("key"):
                key = existing[i]["key"]
            else:
                raise ValueError(f"Chiave #{i + 1}: nessun valore fornito")
        else:
            key = str(raw_key).strip()
        merged.append({"label": label, "key": key, "enabled": enabled})
    return merged


def _first_enabled_key(api_keys: list[dict]) -> str:
    for k in api_keys:
        if k.get("enabled", True) and k.get("key"):
            return k["key"]
    return ""


def _row_to_dict(row) -> dict:
    d = dict(row)
    try:
        d["models"] = json.loads(d["models"]) if d.get("models") else []
    except (TypeError, ValueError):
        d["models"] = []
    # Elenco chiavi (rotazione multi-chiave, agosto 2026): mai il valore in
    # chiaro, solo etichetta/interruttore/mascheratura — stesso trattamento
    # del singolo `api_key` legacy sotto.
    parsed_keys = _parse_api_keys(d.get("api_keys"))
    if not parsed_keys and d.get("api_key"):
        # Provider con solo il singolo `api_key` legacy (mai popolato
        # `api_keys`, es. i provider preesistenti alla rotazione): mostrato
        # come prima riga dell'editor, così aggiungerne una seconda non
        # richiede di reincollare la prima — vedi _merge_api_keys/legacy_key
        # per il lato scrittura, che deve concordare su cosa rappresenta.
        parsed_keys = [{"label": "", "key": d.get("api_key"), "enabled": True}]
    d["api_keys"] = [
        {
            "label": k.get("label") or "",
            "enabled": bool(k.get("enabled", True)),
            "masked": _mask_key(k.get("key")),
        }
        for k in parsed_keys
    ]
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

    # Rotazione multi-chiave: se presente, `api_keys` ha la precedenza e
    # `api_key` (colonna legacy, letta da ogni percorso che non conosce la
    # rotazione) viene riallineata alla prima chiave abilitata.
    api_keys: list[dict] = []
    if data.get("api_keys"):
        try:
            api_keys = _merge_api_keys(None, data["api_keys"])
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400
        api_key = _first_enabled_key(api_keys) or api_key

    with get_db() as conn:
        existing = conn.execute("SELECT id FROM llm_providers WHERE name = ?", (name,)).fetchone()
        if existing:
            return jsonify({"error": f"Provider '{name}' already exists"}), 409
        cur = conn.execute(
            """INSERT INTO llm_providers (name, kind, base_url, api_key, api_keys, models, notes)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (name, kind, base_url, api_key, json.dumps(api_keys) if api_keys else None, json.dumps(models), notes),
        )
    logger.info("Provider '%s' (%s) creato (id=%d)", name, kind, cur.lastrowid)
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
        if "api_keys" in data:
            try:
                merged = _merge_api_keys(row["api_keys"], data["api_keys"] or [], legacy_key=row["api_key"])
            except ValueError as exc:
                return jsonify({"error": str(exc)}), 400
            updates.append("api_keys = ?")
            params.append(json.dumps(merged) if merged else None)
            # Riallineata a ogni scrittura: è ciò che fa funzionare invariati
            # i percorsi che leggono ancora `provider["api_key"]` (probe di
            # connettività, provider con 0/1 chiave) — vedi _build_client().
            updates.append("api_key = ?")
            params.append(_first_enabled_key(merged))
        elif "api_key" in data:
            # Percorso legacy (nessuna lista `api_keys` in questa richiesta):
            # non sovrascrivere con il valore mascherato, stesso trattamento
            # di google_api_key in routes/settings.py.update_settings.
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

    logger.info("Provider '%s' (id=%d) aggiornato", row["name"], provider_id)
    return jsonify({"ok": True})


@bp.delete("/<int:provider_id>")
def delete_provider(provider_id: int):
    with get_db() as conn:
        row = conn.execute("SELECT name FROM llm_providers WHERE id = ?", (provider_id,)).fetchone()
        # ON DELETE SET NULL su evaluation_versions.provider_id: le versioni
        # già create restano (provider_kind è uno snapshot), solo il link al
        # registro si azzera.
        conn.execute("DELETE FROM llm_providers WHERE id = ?", (provider_id,))
    if row:
        logger.info("Provider '%s' (id=%d) cancellato", row["name"], provider_id)
    return jsonify({"ok": True})


def _build_probe_client(provider: dict) -> tuple[object, str | None]:
    """
    Ritorna (client, tested_model). Per ollama/openai_compatible il "test" è un
    elenco modelli (connettività generica, tested_model=None): per google non
    esiste un endpoint di sola connettività, quindi il test usa comunque un
    modello — ESPLICITATO nella risposta (`tested_model`), perché altrimenti
    un test "riuscito" può essere letto per sbaglio come conferma di un
    modello diverso da quello che si intende davvero usare come giudice
    (bug riportato dall'utente: "gemma4" mai testato, il Test testava
    silenziosamente un default). Per verificare il modello ESATTO del
    giudice, vedi POST /test-model.
    """
    kind = provider["kind"]
    if kind == "openai_compatible":
        return OpenAICompatibleClient(
            base_url=provider.get("base_url") or "", model="", api_key=provider.get("api_key") or ""
        ), None
    if kind == "ollama":
        return OllamaClient(base_url=provider.get("base_url") or "http://localhost:11434", model=""), None
    if kind == "google":
        saved_models = json.loads(provider.get("models") or "[]") or []
        test_model = saved_models[0] if saved_models else "gemini-2.0-flash-lite"
        return GeminiClient(api_key=provider.get("api_key") or "", model=test_model), test_model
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
        client, tested_model = _build_probe_client(provider)
        models = client.test_connection()
        logger.info(
            "Test provider '%s'%s: online (%d modelli)",
            provider["name"], f" (modello: {tested_model})" if tested_model else "", len(models),
        )
        return jsonify({"ok": True, "online": True, "models": models, "tested_model": tested_model})
    except Exception as exc:
        logger.warning("Test provider '%s': offline — %s", provider["name"], exc)
        return jsonify({"ok": True, "online": False, "error": str(exc)})


@bp.post("/test-model")
def test_judge_model():
    """
    Verifica il modello ESATTO che verrà usato come giudice — provider
    registrato (`provider_id`) o provider di default da Impostazioni
    (`provider_id` nullo) — con una generate() reale, non solo un elenco
    modelli. È il fix diretto al bug riportato dall'utente: il Test a
    livello di provider poteva dare esito positivo testando un modello
    diverso da quello poi realmente usato in valutazione.

    Body: {"provider_id": int|null, "model": str}
    """
    data = request.json or {}
    provider_id = data.get("provider_id")
    model = (data.get("model") or "").strip()
    if not model:
        return jsonify({"error": "model is required"}), 400

    with get_db() as conn:
        settings_rows = conn.execute("SELECT key, value FROM settings").fetchall()
        settings = {r["key"]: r["value"] for r in settings_rows}

        try:
            if provider_id:
                version_row = {"provider_id": int(provider_id), "judge_model": model}
                client = get_llm_client_for_version(conn, version_row, settings)
            else:
                cloned = dict(settings)
                cloned["evaluator_model"] = model
                client = get_llm_client(cloned, role="evaluator", conn=conn)
        except Exception as exc:
            logger.warning("Test modello giudice '%s' (provider_id=%s): errore di configurazione — %s", model, provider_id, exc)
            return jsonify({"ok": True, "online": False, "error": str(exc), "tested_model": model})

    try:
        client.generate("ping", temperature=0.0, timeout=20)
        logger.info("Test modello giudice '%s' (provider_id=%s): online", model, provider_id)
        return jsonify({"ok": True, "online": True, "tested_model": model})
    except Exception as exc:
        logger.warning("Test modello giudice '%s' (provider_id=%s): offline — %s", model, provider_id, exc)
        return jsonify({"ok": True, "online": False, "error": str(exc), "tested_model": model})
