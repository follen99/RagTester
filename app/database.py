"""
SQLite database layer — zero-ORM, just sqlite3 + a thin context manager.
All schema migrations live in SCHEMA_SQL at the bottom of this file.
"""
from __future__ import annotations

import json
import logging
import shutil
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

logger = logging.getLogger(__name__)

DB_PATH = Path(__file__).parent.parent / "data" / "rag_tester.db"


@contextmanager
def get_db():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    # Esplicito invece di affidarsi al default di sqlite3.connect: runner,
    # evaluator e poller scrivono in concorrenza, e un lock contesso deve
    # attendere invece di far fallire l'intero job con "database is locked".
    conn.execute("PRAGMA busy_timeout=15000")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db() -> None:
    with get_db() as conn:
        conn.executescript(SCHEMA_SQL)
        _run_post_init_migrations(conn)
    # Fuori dal `with get_db()`: questa migrazione ricrea la tabella `evaluations`
    # (drop+rename), e ha bisogno di controllare da sé foreign_keys e transazione
    # — get_db() le apre già entrambe forzate, lasciando poco margine di manovra.
    _migrate_evaluations_to_multijudge()


def _run_post_init_migrations(conn: sqlite3.Connection) -> None:
    """Apply additive migrations needed by older local DBs."""
    cols = {
        row["name"]
        for row in conn.execute("PRAGMA table_info(run_results)").fetchall()
    }
    if "is_selected" not in cols:
        conn.execute(
            "ALTER TABLE run_results ADD COLUMN is_selected INTEGER NOT NULL DEFAULT 1"
        )
    if "raw_response" not in cols:
        conn.execute(
            "ALTER TABLE run_results ADD COLUMN raw_response TEXT"
        )

    # Storico per-item (doc/patch.md C5): senza questi campi ogni riesecuzione
    # sovrascriveva la riga e non restava traccia di quanti tentativi fossero
    # serviti, di cosa fosse fallito prima, né di quando la risposta è arrivata.
    for column, ddl in (
        ("attempt_count", "INTEGER DEFAULT 0"),
        ("last_error", "TEXT"),
        ("answered_at", "TEXT"),
    ):
        if column not in cols:
            conn.execute(f"ALTER TABLE run_results ADD COLUMN {column} {ddl}")

    # New migration: add hardware_info column to runs table
    run_cols = {
        row["name"]
        for row in conn.execute("PRAGMA table_info(runs)").fetchall()
    }
    if "hardware_info" not in run_cols:
        conn.execute("ALTER TABLE runs ADD COLUMN hardware_info TEXT")

    # Cosa il job è stato incaricato di fare (doc/patch.md C1): senza, una run
    # ripresa più volte con modalità diverse è indistinguibile da una eseguita
    # in un colpo solo.
    job_cols = {
        row["name"]
        for row in conn.execute("PRAGMA table_info(async_jobs)").fetchall()
    }
    if "params" not in job_cols:
        conn.execute("ALTER TABLE async_jobs ADD COLUMN params TEXT")

    # Tracciabilità del giudizio (doc/patch.md C2): senza questi campi un
    # punteggio anomalo non è verificabile a posteriori. Le righe già esistenti
    # restano a NULL — è corretto, per loro l'informazione non è recuperabile.
    eval_cols = {
        row["name"]
        for row in conn.execute("PRAGMA table_info(evaluations)").fetchall()
    }
    for column, ddl in (
        ("raw_response", "TEXT"),
        ("attempts", "INTEGER DEFAULT 1"),
        ("judge_temperature", "REAL"),
        ("prompt_hash", "TEXT"),
    ):
        if column not in eval_cols:
            conn.execute(f"ALTER TABLE evaluations ADD COLUMN {column} {ddl}")

    # Indici su evaluations(result_id/evaluation_version_id): create qui solo se
    # la colonna esiste già (DB nuovo, dove SCHEMA_SQL l'ha creata direttamente).
    # Su un DB pre-esistente non ancora migrato la colonna non c'è: in quel caso
    # è _migrate_evaluations_to_multijudge a creare gli stessi indici, a valle
    # del rebuild della tabella.
    if "evaluation_version_id" in eval_cols:
        conn.execute("CREATE INDEX IF NOT EXISTS idx_evaluations_result ON evaluations(result_id)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_evaluations_version ON evaluations(evaluation_version_id)")

    # `pause_reason` è stato aggiunto dopo la prima versione di judge_campaigns:
    # su un DB dove la tabella esiste già senza questa colonna (campagne create
    # prima di questa modifica), va aggiunta qui — altrimenti ogni UPDATE che la
    # referenzia fallirebbe con "no such column" sulle installazioni esistenti.
    campaign_cols = {
        row["name"]
        for row in conn.execute("PRAGMA table_info(judge_campaigns)").fetchall()
    }
    if "pause_reason" not in campaign_cols:
        conn.execute("ALTER TABLE judge_campaigns ADD COLUMN pause_reason TEXT")

    # Rotazione multi-chiave (agosto 2026): su un DB pre-esistente la colonna
    # non c'è ancora. Nessun backfill necessario — NULL è già lo stato
    # corretto per "nessuna chiave aggiuntiva, usa solo api_key" (vedi
    # llm_client.py::_resolve_provider_keys).
    provider_cols = {
        row["name"]
        for row in conn.execute("PRAGMA table_info(llm_providers)").fetchall()
    }
    if "api_keys" not in provider_cols:
        conn.execute("ALTER TABLE llm_providers ADD COLUMN api_keys TEXT")

    # Priorità di esecuzione manuale (agosto 2026): stesso trattamento delle
    # altre colonne additive di judge_campaign_cells qui sopra.
    cell_cols = {
        row["name"]
        for row in conn.execute("PRAGMA table_info(judge_campaign_cells)").fetchall()
    }
    if "priority" not in cell_cols:
        conn.execute("ALTER TABLE judge_campaign_cells ADD COLUMN priority INTEGER NOT NULL DEFAULT 0")
    if "enabled" not in cell_cols:
        conn.execute("ALTER TABLE judge_campaign_cells ADD COLUMN enabled INTEGER NOT NULL DEFAULT 1")
    if "judge_enabled" not in cell_cols:
        conn.execute("ALTER TABLE judge_campaign_cells ADD COLUMN judge_enabled INTEGER NOT NULL DEFAULT 1")

    _migrate_global_rate_limits_to_scoped(conn)


def _resolve_role_scope(conn: sqlite3.Connection, settings: dict[str, str], role: str) -> str | None:
    """
    Stessa risoluzione di `get_llm_client`/`_build_client` in llm_client.py, ma
    duplicata qui (senza importare llm_client, per non introdurre un ciclo:
    llm_client importerà `get_db` da questo modulo) — serve solo a calcolare lo
    scope_key del giudice/generatore CORRENTE per la migrazione one-shot dei
    vecchi limiti globali.
    """
    provider_id_raw = (settings.get(f"{role}_provider_id") or "").strip()
    role_model = (settings.get(f"{role}_model") or "").strip()

    if provider_id_raw:
        try:
            provider_id = int(provider_id_raw)
        except ValueError:
            provider_id = None
        if provider_id:
            row = conn.execute(
                "SELECT models FROM llm_providers WHERE id = ?", (provider_id,)
            ).fetchone()
            if row is not None:
                model = role_model
                if not model:
                    try:
                        models = json.loads(row["models"]) if row["models"] else []
                        model = models[0] if models else ""
                    except (TypeError, ValueError, IndexError):
                        model = ""
                if model:
                    return f"p{provider_id}::{model}"
                return None

    kind = settings.get("llm_provider", "ollama")
    if kind == "google":
        model = role_model or settings.get("google_model", "gemini-2.0-flash")
    else:
        kind = "ollama"
        model = role_model or settings.get("ollama_model", "llama3.2")
    if not model:
        return None
    return f"default:{kind}::{model}"


def _migrate_global_rate_limits_to_scoped(conn: sqlite3.Connection) -> None:
    """
    I vecchi `llm_tpm`/`llm_rpm`/`llm_rpd` in `settings` erano un budget unico
    condiviso da OGNI chiamata LLM — non tenevano conto del fatto che con più
    giudici (Fase 3) provider diversi hanno quote diverse. Diventano inerti
    (il limitatore ora legge solo `model_rate_limits`, per scope), ma un
    utente che li aveva già configurati non deve ritrovarsi silenziosamente
    senza alcun limite: si copiano UNA VOLA SOLA, alla prima transizione, nei
    modelli che stavano effettivamente usando quel budget (giudice e
    generatore di dataset correnti). Se `model_rate_limits` non è vuota questa
    funzione è già stata eseguita (o l'utente ha già configurato scope
    specifici) — non fare nulla, per non sovrascrivere scelte già fatte.
    """
    has_rows = conn.execute("SELECT 1 FROM model_rate_limits LIMIT 1").fetchone()
    if has_rows:
        return

    settings_rows = conn.execute(
        "SELECT key, value FROM settings WHERE key IN "
        "('llm_tpm','llm_rpm','llm_rpd','llm_provider','ollama_model','google_model',"
        "'evaluator_model','question_gen_model','judge_provider_id','question_gen_provider_id')"
    ).fetchall()
    settings = {r["key"]: r["value"] for r in settings_rows}

    tpm = int(float(settings.get("llm_tpm") or 0))
    rpm = int(float(settings.get("llm_rpm") or 0))
    rpd = int(float(settings.get("llm_rpd") or 0))
    if tpm <= 0 and rpm <= 0 and rpd <= 0:
        return  # niente da migrare: i vecchi limiti erano già "nessun limite"

    for role in ("evaluator", "question_gen"):
        scope_key = _resolve_role_scope(conn, settings, role)
        if not scope_key:
            continue
        prefix, model = scope_key.split("::", 1)
        provider_id = None
        if prefix.startswith("p"):
            provider_id = int(prefix[1:])
            row = conn.execute("SELECT kind FROM llm_providers WHERE id = ?", (provider_id,)).fetchone()
            provider_kind = row["kind"] if row else "openai_compatible"
        else:
            provider_kind = prefix.split(":", 1)[1]  # "default:<kind>" -> "<kind>"
        conn.execute(
            """INSERT OR IGNORE INTO model_rate_limits
               (scope_key, provider_id, provider_kind, model, tpm, rpm, rpd)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (scope_key, provider_id, provider_kind, model, tpm, rpm, rpd),
        )
    logger.info(
        "Migrazione rate limits: budget globale (tpm=%s rpm=%s rpd=%s) copiato "
        "sugli scope del giudice/generatore correnti.", tpm, rpm, rpd,
    )


def _guess_provider_kind(evaluator_model: str) -> str:
    """Deduce il provider da una stringa storica di `evaluator_model`.

    Copre le due forme realmente presenti nel DB (`models/gemini-...` e nomi
    Ollama tipo `tripolskypetr/...`); non serve altro perché la migrazione
    guarda solo dati già esistenti, non input futuro.
    """
    m = (evaluator_model or "").lower()
    if m.startswith("models/") or "gemini" in m:
        return "google"
    return "ollama"


def _migrate_evaluations_to_multijudge() -> None:
    """
    Fase 3 (multi-giudice, vedi
    ~/Documents/uni-repos/tesi-magistrale/doc/context/sperimentazione.md §7):
    `evaluations.result_id` aveva `UNIQUE`, che impone una sola valutazione per
    risposta. SQLite non toglie un vincolo UNIQUE con `ALTER TABLE`: l'unico modo
    è ricreare la tabella (crea nuova → copia → verifica → drop → rename).

    Ogni gruppo storico `(run_id, evaluator_model)` diventa una riga di
    `evaluation_versions` — quello più vecchio per run è marcato `is_baseline=1`:
    sono i punteggi già pubblicati nel Cap. 8, e questa funzione li ricopia
    senza modificarli (nessun UPDATE su una riga esistente di `evaluations`,
    mai). Guardia d'ingresso: se `evaluations` non ha ancora `evaluation_version_id`
    la migrazione gira; se ce l'ha già (DB nuovo o già migrato), è un no-op.
    """
    if not DB_PATH.exists():
        return

    probe = sqlite3.connect(DB_PATH)
    try:
        cols = {r[1] for r in probe.execute("PRAGMA table_info(evaluations)").fetchall()}
    finally:
        probe.close()
    if not cols or "evaluation_version_id" in cols:
        return  # tabella assente (verrà creata già nella forma nuova) o già migrata

    n_rows = sqlite3.connect(DB_PATH).execute("SELECT COUNT(*) FROM evaluations").fetchone()[0]
    logger.info("Migrazione multi-giudice: %d righe in `evaluations` da riorganizzare.", n_rows)

    # 1. Backup del file DB intero PRIMA di qualsiasi DDL. Se fallisce, la
    #    migrazione non parte: meglio restare sullo schema vecchio che rischiare
    #    dati sperimentali già pubblicati nella tesi.
    backup_dir = DB_PATH.parent / "backup"
    backup_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    backup_path = backup_dir / f"rag_tester.db.pre-multijudge-{ts}"
    shutil.copy2(DB_PATH, backup_path)
    logger.info("Backup pre-migrazione multi-giudice: %s", backup_path)

    # isolation_level=None (autocommit): controllo esplicito di BEGIN/COMMIT/
    # ROLLBACK, senza la gestione implicita delle transazioni di sqlite3.
    conn = sqlite3.connect(DB_PATH, isolation_level=None)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("PRAGMA foreign_keys=OFF")
        conn.execute("BEGIN IMMEDIATE")
        try:
            # 2. Un gruppo (run_id, evaluator_model) -> una evaluation_versions.
            groups = conn.execute(
                """SELECT rr.run_id AS run_id, e.evaluator_model AS evaluator_model,
                          MIN(e.evaluated_at) AS first_eval, MAX(e.evaluated_at) AS last_eval,
                          MAX(e.judge_temperature) AS judge_temperature,
                          MAX(e.prompt_hash) AS prompt_hash
                   FROM evaluations e
                   JOIN run_results rr ON rr.id = e.result_id
                   GROUP BY rr.run_id, e.evaluator_model
                   ORDER BY rr.run_id, first_eval"""
            ).fetchall()

            # Baseline = il gruppo con il MIN(evaluated_at) più antico, per ogni run.
            oldest_per_run: dict[int, tuple[str, str]] = {}
            for g in groups:
                key = g["run_id"]
                candidate = (g["first_eval"], g["evaluator_model"])
                if key not in oldest_per_run or candidate[0] < oldest_per_run[key][0]:
                    oldest_per_run[key] = candidate

            version_id_by_group: dict[tuple[int, str], int] = {}
            for g in groups:
                run_id = g["run_id"]
                model = g["evaluator_model"]
                is_baseline = 1 if oldest_per_run.get(run_id) == (g["first_eval"], model) else 0
                temperature = g["judge_temperature"] if g["judge_temperature"] is not None else 0.2
                cur = conn.execute(
                    """INSERT INTO evaluation_versions
                       (run_id, label, provider_id, provider_kind, judge_model,
                        judge_temperature, prompt_hash, status, is_baseline,
                        created_at, completed_at)
                       VALUES (?, ?, NULL, ?, ?, ?, ?, 'done', ?, ?, ?)""",
                    (
                        run_id,
                        f"Giudice storico — {model}",
                        _guess_provider_kind(model),
                        model,
                        temperature,
                        g["prompt_hash"],
                        is_baseline,
                        g["first_eval"],
                        g["last_eval"],
                    ),
                )
                version_id_by_group[(run_id, model)] = cur.lastrowid

            # 3. Rebuild di `evaluations` nella nuova forma.
            conn.execute(
                """CREATE TABLE evaluations_new (
                    id                     INTEGER PRIMARY KEY AUTOINCREMENT,
                    evaluation_version_id  INTEGER NOT NULL
                        REFERENCES evaluation_versions(id) ON DELETE CASCADE,
                    result_id              INTEGER NOT NULL
                        REFERENCES run_results(id) ON DELETE CASCADE,
                    evaluator_model        TEXT NOT NULL,
                    answer_correctness     INTEGER,
                    context_relevance      INTEGER,
                    faithfulness           INTEGER,
                    answer_relevance       INTEGER,
                    raw_response           TEXT,
                    attempts               INTEGER DEFAULT 1,
                    judge_temperature      REAL,
                    prompt_hash            TEXT,
                    evaluated_at           TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now')),
                    UNIQUE(evaluation_version_id, result_id)
                )"""
            )

            old_rows = conn.execute(
                """SELECT e.*, rr.run_id AS run_id
                   FROM evaluations e
                   JOIN run_results rr ON rr.id = e.result_id"""
            ).fetchall()

            for row in old_rows:
                version_id = version_id_by_group[(row["run_id"], row["evaluator_model"])]
                conn.execute(
                    """INSERT INTO evaluations_new
                       (id, evaluation_version_id, result_id, evaluator_model,
                        answer_correctness, context_relevance, faithfulness, answer_relevance,
                        raw_response, attempts, judge_temperature, prompt_hash, evaluated_at)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        row["id"], version_id, row["result_id"], row["evaluator_model"],
                        row["answer_correctness"], row["context_relevance"],
                        row["faithfulness"], row["answer_relevance"],
                        row["raw_response"], row["attempts"], row["judge_temperature"],
                        row["prompt_hash"], row["evaluated_at"],
                    ),
                )

            # 4. Verifica DENTRO la stessa transazione, prima di rendere permanente
            #    lo swap: stesso conteggio di righe e stessa somma dei 4 punteggi.
            #    Qualunque riga persa o alterata fa fallire il confronto.
            score_sum_expr = (
                "COALESCE(SUM(COALESCE(answer_correctness,0) + COALESCE(context_relevance,0) "
                "+ COALESCE(faithfulness,0) + COALESCE(answer_relevance,0)), 0)"
            )
            old_count, old_sum = conn.execute(
                f"SELECT COUNT(*), {score_sum_expr} FROM evaluations"
            ).fetchone()
            new_count, new_sum = conn.execute(
                f"SELECT COUNT(*), {score_sum_expr} FROM evaluations_new"
            ).fetchone()
            if old_count != new_count or old_sum != new_sum:
                raise RuntimeError(
                    f"Migrazione multi-giudice: verifica fallita "
                    f"(righe {old_count}->{new_count}, somma punteggi {old_sum}->{new_sum}). "
                    "Rollback, nessuna modifica applicata."
                )

            conn.execute("DROP TABLE evaluations")
            conn.execute("ALTER TABLE evaluations_new RENAME TO evaluations")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_evaluations_result ON evaluations(result_id)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_evaluations_version ON evaluations(evaluation_version_id)")

            conn.execute("COMMIT")
            logger.info(
                "Migrazione multi-giudice completata: %d evaluation_versions create, "
                "%d valutazioni ricopiate (invariate).",
                len(version_id_by_group), new_count,
            )
        except Exception:
            conn.execute("ROLLBACK")
            raise
    finally:
        conn.execute("PRAGMA foreign_keys=ON")
        conn.close()


# ---------------------------------------------------------------------------
# Schema
# ---------------------------------------------------------------------------
SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS projects (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT NOT NULL,
    description TEXT,
    endpoint    TEXT NOT NULL,
    created_at  TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now')),
    updated_at  TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now'))
);

CREATE TABLE IF NOT EXISTS project_versions (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id  INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    version     TEXT NOT NULL DEFAULT 'v1',
    notes       TEXT,
    created_at  TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now')),
    UNIQUE(project_id, version)
);

CREATE TABLE IF NOT EXISTS documents (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id  INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    filename    TEXT NOT NULL,
    content     TEXT NOT NULL,
    created_at  TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now'))
);

CREATE TABLE IF NOT EXISTS golden_items (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id      INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    query           TEXT NOT NULL,
    expected_answer TEXT NOT NULL,
    source_file     TEXT,
    category        TEXT NOT NULL DEFAULT 'standard',
    created_at      TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now')),
    updated_at      TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now'))
);

CREATE TABLE IF NOT EXISTS runs (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id       INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    version_id       INTEGER REFERENCES project_versions(id) ON DELETE SET NULL,
    name             TEXT NOT NULL,
    status           TEXT NOT NULL DEFAULT 'pending',
    rag_model        TEXT,
    embedding_model  TEXT,
    top_k            INTEGER,
    endpoint         TEXT NOT NULL,
    hardware_info    TEXT,               -- JSON snapshot of system hardware
    started_at       TEXT,
    completed_at     TEXT,
    created_at       TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now'))
);

CREATE TABLE IF NOT EXISTS run_results (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id              INTEGER NOT NULL REFERENCES runs(id) ON DELETE CASCADE,
    golden_item_id      INTEGER REFERENCES golden_items(id) ON DELETE SET NULL,
    is_selected         INTEGER NOT NULL DEFAULT 1,
    category            TEXT NOT NULL DEFAULT 'standard',
    query               TEXT NOT NULL,
    expected_answer     TEXT NOT NULL,
    generated_answer    TEXT,
    raw_response        TEXT,
    retrieved_contexts  TEXT,
    latency_sec         REAL,
    status              TEXT NOT NULL DEFAULT 'pending',
    n_retrieved         INTEGER DEFAULT 0,
    retrieval_scores    TEXT,
    output_token_count  INTEGER DEFAULT 0,
    -- Storico dell'esecuzione: la riga viene sovrascritta a ogni riesecuzione,
    -- quindi senza questi campi non si sa se una risposta arriva dal primo
    -- tentativo o dal quarto, né cosa fosse fallito prima.
    attempt_count       INTEGER DEFAULT 0,  -- tentativi HTTP spesi sull'ultimo giro
    last_error          TEXT,               -- ultimo errore visto, anche se poi è andata
    answered_at         TEXT                -- quando è arrivata questa risposta
);

-- Registry dei provider LLM configurabili dalle Impostazioni (Fase 3, §7.3):
-- affiancato a `llm_provider`/`ollama_*`/`google_*` in `settings`, non
-- sostitutivo. Serve soprattutto al ruolo di giudice, per poter usare famiglie
-- diverse da quella del RAG sotto test (self-enhancement bias).
CREATE TABLE IF NOT EXISTS llm_providers (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT NOT NULL UNIQUE,
    kind        TEXT NOT NULL,              -- 'openai_compatible' | 'ollama' | 'google'
    base_url    TEXT,
    api_key     TEXT,                       -- prima chiave abilitata di api_keys — vedi sotto
    models      TEXT,                       -- JSON array: cache scoperta o elenco manuale
    notes       TEXT,
    -- Rotazione multi-chiave (agosto 2026): JSON array
    -- [{"label": str, "key": str, "enabled": bool}, ...]. `api_key` resta e
    -- viene tenuta allineata alla prima chiave abilitata di questa lista, così
    -- ogni percorso che legge ancora `provider["api_key"]` (probe di
    -- connettività, provider con 0/1 chiave) funziona invariato senza doverlo
    -- sapere. NULL/vuoto = nessuna rotazione, comportamento identico a prima
    -- dell'introduzione di questa colonna.
    api_keys    TEXT,
    created_at  TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now')),
    updated_at  TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now'))
);

-- Rate limits per singolo modello-giudice (provider, modello), non più un
-- unico budget globale (`llm_tpm`/`llm_rpm`/`llm_rpd` in `settings`, ora
-- inerti — vedi migrazione one-shot in _run_post_init_migrations). Nessuna
-- riga per uno scope = quel modello è illimitato: così un giudice appena
-- aggiunto parte senza limiti finché l'utente non li imposta esplicitamente.
CREATE TABLE IF NOT EXISTS model_rate_limits (
    scope_key     TEXT PRIMARY KEY,   -- 'p3::gemma-4-31b-it' o 'default:google::gemini-2.0-flash'
    provider_id   INTEGER REFERENCES llm_providers(id) ON DELETE CASCADE,
    provider_kind TEXT NOT NULL,
    model         TEXT NOT NULL,
    tpm           INTEGER NOT NULL DEFAULT 0,
    rpm           INTEGER NOT NULL DEFAULT 0,
    rpd           INTEGER NOT NULL DEFAULT 0,
    updated_at    TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now'))
);

-- Consumo giornaliero per scope, per giorno di calendario UTC: è questa
-- tabella che rende i contatori RPD/TPM resistenti al riavvio dell'app (prima
-- vivevano solo in un'istanza di processo di RateLimiter, azzerata ad ogni
-- restart). La finestra al minuto (RPM/TPM istantanei) resta invece solo in
-- memoria: 60s non ha senso persisterli.
CREATE TABLE IF NOT EXISTS model_rate_usage (
    scope_key  TEXT NOT NULL,
    day_key    TEXT NOT NULL,          -- 'YYYY-MM-DD' UTC
    requests   INTEGER NOT NULL DEFAULT 0,
    tokens     INTEGER NOT NULL DEFAULT 0,
    updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now')),
    PRIMARY KEY (scope_key, day_key)
);

-- Una run può avere N valutazioni indipendenti e coesistenti, una per giudice
-- (Fase 3, §7.2: la valutazione diventa entità di prima classe). I punteggi
-- per singolo item appendono a QUESTA entità, non direttamente alla run.
CREATE TABLE IF NOT EXISTS evaluation_versions (
    id                   INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id               INTEGER NOT NULL REFERENCES runs(id) ON DELETE CASCADE,
    label                TEXT NOT NULL,
    provider_id          INTEGER REFERENCES llm_providers(id) ON DELETE SET NULL,
    provider_kind        TEXT NOT NULL,     -- snapshot: sopravvive alla cancellazione del provider
    judge_model          TEXT NOT NULL,     -- stringa esatta, es. 'models/gemini-3.1-flash-lite-preview'
    judge_temperature    REAL NOT NULL DEFAULT 0.2,
    prompt_hash          TEXT,              -- NULL = sconosciuto (righe pre-tracciabilità C2)
    status               TEXT NOT NULL DEFAULT 'pending',
    is_baseline          INTEGER NOT NULL DEFAULT 0,
    -- Consuntivo del job di valutazione, persistito qui e non solo nei log:
    -- è l'affidabilità operativa del giudice (Blocco 5/6), un risultato di
    -- prima classe per rispondere a "un SLM locale può fare da giudice?".
    n_evaluated          INTEGER DEFAULT 0,
    n_skipped            INTEGER DEFAULT 0,
    n_failed_judgements  INTEGER DEFAULT 0,
    n_second_opinions    INTEGER DEFAULT 0,
    created_at           TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now')),
    completed_at         TEXT
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_evaluation_versions_baseline
    ON evaluation_versions(run_id) WHERE is_baseline = 1;
CREATE INDEX IF NOT EXISTS idx_evaluation_versions_run ON evaluation_versions(run_id);

CREATE TABLE IF NOT EXISTS evaluations (
    id                     INTEGER PRIMARY KEY AUTOINCREMENT,
    -- Fase 3: sostituisce il vecchio `result_id UNIQUE`, che permetteva una
    -- sola valutazione per risposta. Ora l'unicità è per (versione, risultato):
    -- la stessa risposta può avere N giudizi indipendenti.
    evaluation_version_id  INTEGER NOT NULL REFERENCES evaluation_versions(id) ON DELETE CASCADE,
    result_id              INTEGER NOT NULL REFERENCES run_results(id) ON DELETE CASCADE,
    evaluator_model        TEXT NOT NULL,
    answer_correctness     INTEGER,
    context_relevance      INTEGER,
    faithfulness           INTEGER,
    answer_relevance       INTEGER,
    -- Traccia di come è stato prodotto il giudizio: senza questi campi un
    -- punteggio anomalo (o un -1) non è verificabile in alcun modo.
    raw_response           TEXT,               -- output grezzo del giudice, così com'è
    attempts               INTEGER DEFAULT 1,  -- chiamate LLM spese per questo item
    judge_temperature      REAL,               -- temperatura effettivamente usata
    prompt_hash            TEXT,               -- impronta di _EVAL_PROMPT: prova che
                                                -- il prompt non è cambiato fra le run
    evaluated_at           TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now')),
    UNIQUE(evaluation_version_id, result_id)
);
-- Indici su evaluations(result_id/evaluation_version_id) creati in Python
-- (vedi _run_post_init_migrations e _migrate_evaluations_to_multijudge), non
-- qui: su un DB pre-esistente lo schema vecchio non ha ancora
-- evaluation_version_id finché la migrazione non gira, e CREATE INDEX
-- fallirebbe con "no such column" prima ancora di arrivarci.

-- Override manuale dell'identità di un modello (services/model_identity.py),
-- per i casi in cui l'euristica di normalizzazione del nome sbaglia famiglia/
-- base_id. Il default è sempre l'auto-derivazione: questa tabella esiste
-- solo per le eccezioni che l'utente corregge dal preflight della campagna.
CREATE TABLE IF NOT EXISTS model_aliases (
    raw_name    TEXT PRIMARY KEY,   -- nome esatto così come appare in rag_model/judge_model
    family      TEXT NOT NULL,
    base_id     TEXT NOT NULL,      -- famiglia+taglia, es. 'llama3.2-3b' — usato per l'affinità 'self'
    variant     TEXT,               -- es. 'uncensored', per lignaggi derivati dalla community
    notes       TEXT,
    updated_at  TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now'))
);

-- Campagna di meta-valutazione (Cap. 4 Parte II della tesi): un reticolo
-- completo giudice × generatore su un substrato di risposte CONGELATO
-- all'avvio, così il bilanciamento (tutti i giudici sugli stessi identici
-- item) è garantito per costruzione e non da disciplina manuale — una
-- deselezione fatta a campagna avviata non altera più nulla.
CREATE TABLE IF NOT EXISTS judge_campaigns (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id    INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    name          TEXT NOT NULL,
    status        TEXT NOT NULL DEFAULT 'draft',  -- draft, running, paused, done, error
    params        TEXT,             -- JSON: judge_specs, run_ids, epsilon, opzioni preflight accettate
    frozen_at     TEXT,             -- NULL finché il substrato non è stato congelato
    -- Perché la campagna è in pausa (es. rate limit saturo su un giudice):
    -- NULL quando 'running'/'done'. Distinto da judge_campaign_cells.error,
    -- che è per singola cella — questo è il motivo per cui l'INTERA campagna
    -- si è fermata, non solo una cella.
    pause_reason  TEXT,
    created_at    TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now')),
    completed_at  TEXT
);

-- Il substrato congelato: esattamente i result_id ammissibili al momento del
-- congelamento, per run coinvolta nella campagna. Ogni cella della campagna
-- valuta solo questi item, indipendentemente da is_selected/status successivi.
CREATE TABLE IF NOT EXISTS judge_campaign_items (
    campaign_id  INTEGER NOT NULL REFERENCES judge_campaigns(id) ON DELETE CASCADE,
    run_id       INTEGER NOT NULL REFERENCES runs(id) ON DELETE CASCADE,
    result_id    INTEGER NOT NULL REFERENCES run_results(id) ON DELETE CASCADE,
    PRIMARY KEY (campaign_id, result_id)
);
CREATE INDEX IF NOT EXISTS idx_judge_campaign_items_run
    ON judge_campaign_items(campaign_id, run_id);

-- Una cella = un giudice applicato a una run (con eventuale ripetizione),
-- dentro una campagna. L'affinità (self/family/hetero, services/model_identity.py)
-- è calcolata e congelata alla creazione della cella: è la base con cui il
-- resto del sistema esclude automaticamente la diagonale dalle statistiche di
-- accordo e dalla stima del modello additivo, senza flag manuali.
CREATE TABLE IF NOT EXISTS judge_campaign_cells (
    id                      INTEGER PRIMARY KEY AUTOINCREMENT,
    campaign_id             INTEGER NOT NULL REFERENCES judge_campaigns(id) ON DELETE CASCADE,
    run_id                  INTEGER NOT NULL REFERENCES runs(id) ON DELETE CASCADE,
    judge_model             TEXT NOT NULL,
    provider_kind           TEXT NOT NULL,
    provider_id             INTEGER REFERENCES llm_providers(id) ON DELETE SET NULL,
    repetition              INTEGER NOT NULL DEFAULT 1,
    affinity                TEXT NOT NULL,  -- 'self' | 'family' | 'hetero'
    evaluation_version_id   INTEGER REFERENCES evaluation_versions(id) ON DELETE SET NULL,
    status                  TEXT NOT NULL DEFAULT 'pending',  -- pending, running, done, error
    -- Ordine di esecuzione manuale (agosto 2026): valori più bassi eseguono
    -- prima. Condiviso da TUTTE le celle della stessa run (si imposta per
    -- run, mai per singola cella — set_run_priority() in judge_campaign.py),
    -- così una run intera può essere anticipata o posposta rispetto alle
    -- altre senza toccare l'ordine dei suoi giudici. Default 0 per tutte:
    -- senza override esplicito l'ordine resta quello di creazione (run_id,
    -- poi id), comportamento identico a prima di questa colonna.
    priority                INTEGER NOT NULL DEFAULT 0,
    -- Inclusione manuale nell'esecuzione corrente (agosto 2026), due
    -- dimensioni indipendenti: `enabled` = 0 esclude TUTTI i giudici su
    -- QUELLA run (set_run_enabled()); `judge_enabled` = 0 esclude QUEL
    -- giudice su TUTTE le run (set_judge_enabled()) — il caso "questo
    -- giudice ha finito il budget, escludilo ovunque subito", complementare
    -- a "questa run non provarla per ora". run_campaign() seleziona solo
    -- celle con ENTRAMBI = 1: una cella esclusa da uno qualunque dei due non
    -- viene mai scelta. Non toccano celle già 'done'/'error', e non
    -- interrompono una cella già 'running' (finisce comunque). Default 1 per
    -- entrambe: comportamento identico a prima di queste colonne.
    enabled                 INTEGER NOT NULL DEFAULT 1,
    judge_enabled           INTEGER NOT NULL DEFAULT 1,
    n_done                  INTEGER DEFAULT 0,
    n_failed                INTEGER DEFAULT 0,
    error                   TEXT,
    created_at              TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now')),
    completed_at            TEXT,
    UNIQUE(campaign_id, run_id, judge_model, provider_kind, repetition)
);
CREATE INDEX IF NOT EXISTS idx_judge_campaign_cells_campaign
    ON judge_campaign_cells(campaign_id, status);

CREATE TABLE IF NOT EXISTS settings (
    key     TEXT PRIMARY KEY,
    value   TEXT NOT NULL,
    updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now'))
);

INSERT OR IGNORE INTO settings (key, value) VALUES
    ('llm_provider',        'ollama'),
    ('ollama_base_url',     'http://localhost:11434'),
    ('ollama_model',        'llama3.2'),
    ('ollama_embed_model',  'nomic-embed-text'),
    ('google_api_key',      ''),
    ('google_model',        'gemini-2.0-flash'),
    ('question_gen_model',  ''),
    ('evaluator_model',     ''),
    -- Fase 3: id di llm_providers da usare per ciascun ruolo, affiancato a
    -- llm_provider/ollama_*/google_* (vedi get_llm_client in llm_client.py).
    -- Stringa vuota = comportamento invariato (nessun provider dal registro).
    ('question_gen_provider_id', ''),
    ('judge_provider_id',   ''),
    -- Allineato al top-K di RAG-Maker (Cap. 5, Step 4: "top-K chunk, default 4").
    -- Finché il parametro non veniva trasmesso questo valore era inerte; ora che
    -- viene inviato al RAG deve combaciare con la configurazione del retriever,
    -- altrimenti cambia la profondità di retrieval fra una campagna e l'altra.
    ('default_top_k',       '4'),
    ('eval_temperature',    '0.2'),
    ('eval_top_p',          '0.95'),
    ('llm_tpm',             '0'),
    ('llm_rpm',             '0'),
    ('llm_rpd',             '0'),
    ('llm_rate_preset',     'none'),
    ('llm_rate_presets',    '[{"name":"gemini 3.1 flash lite","tpm":250000,"rpm":15,"rpd":500},{"name":"gemma 4 31B","tpm":0,"rpm":15,"rpd":1500},{"name":"gemma 3 27B","tpm":15000,"rpm":30,"rpd":14400}]');

CREATE TABLE IF NOT EXISTS question_categories (
    name            TEXT PRIMARY KEY,
    description     TEXT NOT NULL,
    prompt_template TEXT NOT NULL,
    is_builtin      INTEGER DEFAULT 0
);

INSERT OR IGNORE INTO question_categories (name, description, prompt_template, is_builtin) VALUES
    ('standard', 'Domande dirette e chiare basate sui fatti principali.', 'Genera domande fattuali e dirette sulle informazioni principali del testo.', 1),
    ('edge_case', 'Domande su dettagli minori o casi limite.', 'Genera domande su eccezioni, note a piè di pagina, limiti o casi particolari menzionati nel testo.', 1),
    ('adversarial', 'Domande trabocchetto o che richiedono deduzione logica.', 'Genera domande complesse, che richiedono ragionamento multi-step o che sfidano apparenti contraddizioni nel testo.', 1),
    ('factual', 'Estrazione di dati esatti, numeri o date.', 'Genera domande la cui risposta è un numero esatto, una data, un nome proprio o una statistica precisa.', 1);

CREATE TABLE IF NOT EXISTS async_jobs (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    job_key     TEXT UNIQUE NOT NULL,
    job_type    TEXT NOT NULL,           -- 'question_gen', 'run_execution', 'evaluation'
    project_id  INTEGER REFERENCES projects(id) ON DELETE CASCADE,
    run_id      INTEGER REFERENCES runs(id) ON DELETE CASCADE,
    status      TEXT NOT NULL DEFAULT 'pending',  -- pending, running, done, error, cancelled
    progress    INTEGER DEFAULT 0,       -- done count
    total       INTEGER DEFAULT 0,
    current_item TEXT,                   -- current query/file being processed
    result_data TEXT,                    -- JSON with results (added count, etc)
    error_msg   TEXT,
    cancel_requested INTEGER DEFAULT 0,
    params      TEXT,                    -- JSON: cosa il job e' stato incaricato di fare
                                         -- (mode, modello giudice, limiti attivi...)
    created_at  TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now')),
    updated_at  TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now'))
);

-- run_results non aveva alcun indice: ogni query per-run faceva SCAN dell'intera
-- tabella (2805 righe), e /progress la esegue OGNI 1.5s durante una run, oltre a
-- get_run e list_runs. È la causa diretta della lentezza dell'interfaccia.
CREATE INDEX IF NOT EXISTS idx_run_results_run ON run_results(run_id);
-- Copre il filtro del runner (status='pending' AND is_selected=1) senza toccare
-- la tabella: le colonne servono tutte all'indice.
CREATE INDEX IF NOT EXISTS idx_run_results_run_status
    ON run_results(run_id, status, is_selected);
CREATE INDEX IF NOT EXISTS idx_runs_project ON runs(project_id);

CREATE INDEX IF NOT EXISTS idx_async_jobs_key ON async_jobs(job_key);
CREATE INDEX IF NOT EXISTS idx_async_jobs_project ON async_jobs(project_id);
CREATE INDEX IF NOT EXISTS idx_async_jobs_run ON async_jobs(run_id);
"""