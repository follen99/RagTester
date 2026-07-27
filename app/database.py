"""
SQLite database layer — zero-ORM, just sqlite3 + a thin context manager.
All schema migrations live in SCHEMA_SQL at the bottom of this file.
"""
from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path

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

CREATE TABLE IF NOT EXISTS evaluations (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    result_id           INTEGER NOT NULL UNIQUE REFERENCES run_results(id) ON DELETE CASCADE,
    evaluator_model     TEXT NOT NULL,
    answer_correctness  INTEGER,
    context_relevance   INTEGER,
    faithfulness        INTEGER,
    answer_relevance    INTEGER,
    -- Traccia di come è stato prodotto il giudizio: senza questi campi un
    -- punteggio anomalo (o un -1) non è verificabile in alcun modo.
    raw_response        TEXT,               -- output grezzo del giudice, così com'è
    attempts            INTEGER DEFAULT 1,  -- chiamate LLM spese per questo item
    judge_temperature   REAL,               -- temperatura effettivamente usata
    prompt_hash         TEXT,               -- impronta di _EVAL_PROMPT: prova che
                                            -- il prompt non è cambiato fra le run
    evaluated_at        TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now'))
);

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