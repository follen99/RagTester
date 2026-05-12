# Project Context: RagTester

================================================================================
### PROJECT STRUCTURE ###
================================================================================

> Total Size: 288.18 KB | Est. Tokens: ~73,774
📁 RagTester/
├── 📁 app/ (81.9% | ~60.4k t)
│   ├── 📄 database.py (2.8% | ~2.1k t)
│   ├── 📁 routes/ (15.8% | ~11.7k t)
│   │   ├── 📄 compare.py (1.3% | ~971t)
│   │   ├── 📄 dataset.py (3.5% | ~2.6k t)
│   │   ├── 📄 golden.py (0.2% | ~137t)
│   │   ├── 📄 runs.py (10.4% | ~7.6k t)
│   │   └── 📄 utils.py (0.4% | ~318t)
│   ├── 📁 services/ (32.2% | ~23.7k t)
│   │   ├── 📄 benchmark_report.py (23.2% | ~17.1k t)
│   │   ├── 📄 evaluator.py (2.7% | ~2.0k t)
│   │   ├── 📄 job_manager.py (1.8% | ~1.4k t)
│   │   ├── 📄 question_gen.py (1.4% | ~998t)
│   │   └── 📄 runner.py (3.0% | ~2.2k t)
│   └── 📁 static/ (31.1% | ~22.9k t)
│       └── 📁 js/ (31.1% | ~22.9k t)
│           └── 📁 views/ (31.1% | ~22.9k t)
│               ├── 📄 compare.js (2.9% | ~2.1k t)
│               ├── 📄 dataset.js (6.3% | ~4.6k t)
│               └── 📄 runs.js (22.0% | ~16.2k t)
├── 📄 ragtester.md (18.1% | ~13.3k t)
└── 📁 test/
    └── 📄 test_patch_step1.py


================================================================================
### FILE CONTENTS ###
================================================================================

--- START OF FILE: ragtester.md ---

# Project Context: RagTester

================================================================================
### PROJECT STRUCTURE ###
================================================================================

> Total Size: 192.46 KB | Est. Tokens: ~49,269
📁 RagTester/
├── 📁 app/ (100.0% | ~49.3k t)
│   ├── 📄 database.py (4.1% | ~2.0k t)
│   ├── 📁 routes/ (19.9% | ~9.8k t)
│   │   ├── 📄 compare.py (1.3% | ~640t)
│   │   ├── 📄 dataset.py (5.3% | ~2.6k t)
│   │   ├── 📄 golden.py (0.3% | ~137t)
│   │   ├── 📄 runs.py (12.4% | ~6.1k t)
│   │   └── 📄 utils.py (0.6% | ~318t)
│   ├── 📁 services/ (34.9% | ~17.2k t)
│   │   ├── 📄 benchmark_report.py (22.0% | ~10.9k t)
│   │   ├── 📄 evaluator.py (4.0% | ~2.0k t)
│   │   ├── 📄 job_manager.py (2.3% | ~1.1k t)
│   │   ├── 📄 question_gen.py (2.0% | ~990t)
│   │   └── 📄 runner.py (4.6% | ~2.2k t)
│   └── 📁 static/ (41.1% | ~20.3k t)
│       └── 📁 js/ (41.1% | ~20.3k t)
│           └── 📁 views/ (41.1% | ~20.3k t)
│               ├── 📄 compare.js (3.7% | ~1.8k t)
│               ├── 📄 dataset.js (9.4% | ~4.6k t)
│               └── 📄 runs.js (28.1% | ~13.9k t)
└── 📁 test/
    └── 📄 test_patch_step1.py


================================================================================
### FILE CONTENTS ###
================================================================================

--- START OF FILE: app/database.py ---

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

    # New migration: add hardware_info column to runs table
    run_cols = {
        row["name"]
        for row in conn.execute("PRAGMA table_info(runs)").fetchall()
    }
    if "hardware_info" not in run_cols:
        conn.execute("ALTER TABLE runs ADD COLUMN hardware_info TEXT")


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
    output_token_count  INTEGER DEFAULT 0
);

CREATE TABLE IF NOT EXISTS evaluations (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    result_id           INTEGER NOT NULL UNIQUE REFERENCES run_results(id) ON DELETE CASCADE,
    evaluator_model     TEXT NOT NULL,
    answer_correctness  INTEGER,
    context_relevance   INTEGER,
    faithfulness        INTEGER,
    answer_relevance    INTEGER,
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
    ('default_top_k',       '8'),
    ('eval_temperature',    '0.2'),
    ('eval_top_p',          '0.95');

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
    created_at  TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now')),
    updated_at  TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now'))
);

CREATE INDEX IF NOT EXISTS idx_async_jobs_key ON async_jobs(job_key);
CREATE INDEX IF NOT EXISTS idx_async_jobs_project ON async_jobs(project_id);
CREATE INDEX IF NOT EXISTS idx_async_jobs_run ON async_jobs(run_id);
"""

--- END OF FILE: app/database.py ---
----------------------------------------

--- START OF FILE: app/services/benchmark_report.py ---

#!/usr/bin/env python3
"""
RAG Benchmark Report Generator
Generates an HTML comparison report from multiple RAG benchmark JSON files.

Usage:
  python rag_benchmark_report.py --folder ./runs
  python rag_benchmark_report.py --filelist paths.txt
  python rag_benchmark_report.py  (auto-discovers in current directory)

paths.txt format (one per line, can be folder or .json file):
  ./runs/run1/
  ./runs/run2/result.json
  /absolute/path/to/file.json
"""

# ═══════════════════════════════════════════════════════════════════════════
# ESTRUCTURA DEL REPORT
# ═══════════════════════════════════════════════════════════════════════════
#
# 📋 SEZIONI DEL REPORT HTML:
#
# 1. RUN CONFIGURATION Cards
#    - Scheda per ogni run con colore distintivo (c0-c7)
#    - Info: modello RAG, embedding, evaluator, top-k, n_questions, success_rate
#    - HW: CPU, GPU, RAM, timestamp
#
# 2. AGGREGATE METRICS Table
#    - Tabella con bold sul valore migliore per colonna
#    - Colonne: I 4 metriche di quality (correctness, context_rel, faithfulness, answer_rel)
#    - Colonne perf: avg_quality, avg_latency (↓ lower is better), avg_tok/s (↑), 
#      avg_output_tokens, avg_retrieval_score, avg_n_retrieved
#
# 3. QUALITY ANALYSIS Section (4 tabs)
#    - Radar chart: visualizza i 4 metric di quality per run (0-100)
#    - Bar chart: metriche di quality raggruppate per metrica
#    - Line chart: qualità media per ogni domanda (per-question)
#    - Bar by category: qualità media per categoria (se presenti)
#    - Tutti con Export PNG button
#
# 4. PERFORMANCE Section
#    - Scatter plot: latency (x) vs quality (y) per ogni question
#    - Line chart: tokens/s per question
#    - Bar chart: avg latency per run (lower is better)
#    - Bar chart: avg tok/s per run (higher is better)
#
# 5. PER-QUESTION DETAIL Table
#    - Riga per domanda con badge colorato (verde ≥80, giallo ≥50, rosso <50)
#    - Colonna per run: badge qualità + latenza + tok/s
#
# 🧮 METRICHE DERIVATE (calcolate automaticamente):
#    - tokens_per_sec = output_token_count / latency_sec
#    - avg_retrieval_score = media degli score di retrieval
#    - avg_quality = media dei 4 evaluation metrics (correctness, context_rel, faithfulness, answer_rel)
#    - success_rate = (count successful results / total results) * 100%
#    - quality per question = media dei 4 eval scores per quella domanda
#
# ═══════════════════════════════════════════════════════════════════════════


"""
RAG Benchmark Report Generator
Generates an HTML comparison report from multiple RAG benchmark JSON files.

Usage:
  python rag_benchmark_report.py --folder ./runs
  python rag_benchmark_report.py --filelist paths.txt
  python rag_benchmark_report.py  (auto-discovers in current directory)

paths.txt format (one per line, can be folder or .json file):
  ./runs/run1/
  ./runs/run2/result.json
  /absolute/path/to/file.json
"""


import argparse
import json
import math
import os
import sys
from pathlib import Path
from datetime import datetime, timezone
from collections import defaultdict


# ─────────────────────────────────────────────
# Data Loading
# ─────────────────────────────────────────────

def find_json_files(path: Path) -> list[Path]:
    """Return all *_evaluated.json files under a path (file or folder)."""
    if path.is_file() and path.suffix == ".json":
        return [path]
    if path.is_dir():
        return sorted(path.glob("*_evaluated.json"))
    return []


def collect_files(args) -> list[Path]:
    files: list[Path] = []

    if args.filelist:
        filelist = Path(args.filelist)
        if not filelist.exists():
            sys.exit(f"[ERROR] filelist not found: {filelist}")
        for line in filelist.read_text().splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            p = Path(line)
            found = find_json_files(p)
            if not found:
                print(f"[WARN] No JSON found at: {p}", file=sys.stderr)
            files.extend(found)

    if args.folder:
        folder = Path(args.folder)
        if not folder.is_dir():
            sys.exit(f"[ERROR] folder not found: {folder}")
        files.extend(find_json_files(folder))

    if not args.folder and not args.filelist:
        # auto-discover in cwd
        files.extend(find_json_files(Path(".")))

    # deduplicate preserving order
    seen = set()
    unique = []
    for f in files:
        key = f.resolve()
        if key not in seen:
            seen.add(key)
            unique.append(f)
    return unique


def load_runs(files: list[Path]) -> list[dict]:
    runs = []
    for f in files:
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
            data["_source_file"] = str(f)
            runs.append(data)
        except Exception as e:
            print(f"[WARN] Could not load {f}: {e}", file=sys.stderr)
    return runs


# ─────────────────────────────────────────────
# Derived Metrics
# ─────────────────────────────────────────────

def enrich_run(run: dict) -> dict:
    """Add derived fields to each result entry."""
    meta = run.get("run_metadata", {})
    for r in run.get("results", []):
        latency = r.get("latency_sec") or 0
        tokens = r.get("output_token_count") or 0
        r["tokens_per_sec"] = round(tokens / latency, 2) if latency > 0 else None

        scores = r.get("retrieval_scores") or []
        r["avg_retrieval_score"] = round(sum(scores) / len(scores), 2) if scores else None

        ev = r.get("evaluation") or {}
        quality_keys = ["answer_correctness", "context_relevance", "faithfulness", "answer_relevance"]
        vals = [ev.get(k) for k in quality_keys if ev.get(k) is not None]
        r["avg_quality"] = round(sum(vals) / len(vals), 2) if vals else None

    return run


def run_label(run: dict) -> str:
    meta = run.get("run_metadata", {})
    return meta.get("rag_model", Path(run["_source_file"]).stem)


def run_short_label(run: dict) -> str:
    """Shorter label for chart axes."""
    label = run_label(run)
    # truncate very long model names
    return label if len(label) <= 30 else label[:27] + "…"


def aggregate_run(run: dict) -> dict:
    """Compute per-run aggregated stats."""
    # Only consider results that have a successful status AND have been evaluated
    results = [
        r for r in run.get("results", []) 
        if r.get("status") == "success" and r.get("evaluation") is not None and len(r.get("evaluation", {})) > 0
    ]
    if not results:
        return {}

    def mean(vals):
        vals = [v for v in vals if v is not None]
        return round(sum(vals) / len(vals), 2) if vals else None

    ev_keys = ["answer_correctness", "context_relevance", "faithfulness", "answer_relevance"]
    agg = {
        "n_questions": len(results),
        "avg_latency": mean([r.get("latency_sec") for r in results]),
        "avg_tokens_per_sec": mean([r.get("tokens_per_sec") for r in results]),
        "avg_output_tokens": mean([r.get("output_token_count") for r in results]),
        "avg_n_retrieved": mean([r.get("n_retrieved") for r in results]),
        "avg_retrieval_score": mean([r.get("avg_retrieval_score") for r in results]),
        "avg_quality": mean([r.get("avg_quality") for r in results]),
    }
    for k in ev_keys:
        agg[f"avg_{k}"] = mean([r.get("evaluation", {}).get(k) for r in results])

    total_latency = sum(r.get("latency_sec") or 0 for r in results)
    total_tokens = sum(r.get("output_token_count") or 0 for r in results)
    agg["total_tokens_per_sec"] = round(total_tokens / total_latency, 2) if total_latency > 0 else None
    agg["success_rate"] = round(len(results) / len(run.get("results", [])) * 100, 1)

    return agg


# ─────────────────────────────────────────────
# HTML Generation
# ─────────────────────────────────────────────

CSS = """
@import url('https://fonts.googleapis.com/css2?family=DM+Serif+Display:ital@0;1&family=DM+Mono:wght@400;500&family=Lato:wght@300;400;700&display=swap');

*, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }

:root {
  --bg: #f7f6f3;
  --surface: #ffffff;
  --surface2: #f0efe9;
  --border: #dedad2;
  --accent: #1a6b4a;
  --accent2: #e8633a;
  --accent3: #3a6bbf;
  --accent4: #9b3abf;
  --text: #1c1c1a;
  --text-muted: #6b6860;
  --text-light: #9a9890;
  --shadow: 0 1px 3px rgba(0,0,0,.07), 0 4px 12px rgba(0,0,0,.04);
  --shadow-lg: 0 2px 8px rgba(0,0,0,.1), 0 12px 32px rgba(0,0,0,.06);
  --radius: 10px;
  --radius-sm: 6px;

  /* chart palette */
  --c0: #1a6b4a; --c1: #e8633a; --c2: #3a6bbf; --c3: #9b3abf;
  --c4: #c49a1a; --c5: #3abfbf; --c6: #bf3a6b; --c7: #6bbf3a;
}

body {
  font-family: 'Lato', sans-serif;
  background: var(--bg);
  color: var(--text);
  font-size: 15px;
  line-height: 1.65;
}

/* ── Layout ── */
.page-wrap { max-width: 1320px; margin: 0 auto; padding: 0 28px 80px; }

header {
  background: var(--surface);
  border-bottom: 1px solid var(--border);
  padding: 28px 0 22px;
  margin-bottom: 40px;
  position: sticky; top: 0; z-index: 100;
}
.header-inner { max-width: 1320px; margin: 0 auto; padding: 0 28px; display: flex; align-items: baseline; gap: 18px; flex-wrap: wrap; }
header h1 { font-family: 'DM Serif Display', serif; font-size: 1.9rem; color: var(--accent); letter-spacing: -.5px; }
header .subtitle { font-size: .85rem; color: var(--text-muted); }

/* ── Sections ── */
.section { margin-bottom: 48px; }
.section-title {
  font-family: 'DM Serif Display', serif;
  font-size: 1.35rem; color: var(--text);
  border-bottom: 2px solid var(--accent);
  padding-bottom: 6px; margin-bottom: 22px;
  display: flex; align-items: center; gap: 10px;
}
.section-title .icon { font-size: 1.1rem; }

/* ── Cards ── */
.card {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  padding: 22px 24px;
  box-shadow: var(--shadow);
}
.card-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(280px, 1fr)); gap: 16px; }

/* ── Run meta card ── */
.run-card { position: relative; overflow: hidden; }
.run-card::before {
  content: '';
  position: absolute; top: 0; left: 0; right: 0; height: 4px;
}
.run-card.c0::before { background: var(--c0); }
.run-card.c1::before { background: var(--c1); }
.run-card.c2::before { background: var(--c2); }
.run-card.c3::before { background: var(--c3); }
.run-card.c4::before { background: var(--c4); }
.run-card.c5::before { background: var(--c5); }
.run-card.c6::before { background: var(--c6); }
.run-card.c7::before { background: var(--c7); }

.run-card h3 { font-size: .82rem; text-transform: uppercase; letter-spacing: .08em; color: var(--text-muted); margin-bottom: 6px; }
.run-card .model-name { font-family: 'DM Mono', monospace; font-size: .92rem; color: var(--text); font-weight: 500; word-break: break-all; margin-bottom: 12px; }
.run-card .meta-row { display: flex; justify-content: space-between; font-size: .8rem; color: var(--text-muted); border-top: 1px solid var(--border); padding-top: 8px; margin-top: 8px; }
.run-card .meta-kv { display: grid; grid-template-columns: auto 1fr; gap: 2px 10px; font-size: .8rem; }
.run-card .meta-kv .k { color: var(--text-muted); }
.run-card .meta-kv .v { font-family: 'DM Mono', monospace; font-size: .78rem; }

/* ── Stat chips ── */
.chip-row { display: flex; flex-wrap: wrap; gap: 10px; margin-top: 12px; }
.chip {
  background: var(--surface2);
  border: 1px solid var(--border);
  border-radius: 20px;
  padding: 4px 12px;
  font-size: .78rem;
  display: flex; align-items: center; gap: 6px;
}
.chip .chip-val { font-family: 'DM Mono', monospace; font-weight: 500; color: var(--text); }
.chip .chip-lbl { color: var(--text-muted); }

/* ── Score badge ── */
.score-badge {
  display: inline-block;
  padding: 2px 8px;
  border-radius: 4px;
  font-family: 'DM Mono', monospace;
  font-size: .8rem;
  font-weight: 500;
}
.score-badge.high { background: #d4f0e4; color: #1a5c3a; }
.score-badge.mid  { background: #fdf0d8; color: #8a6010; }
.score-badge.low  { background: #fde0d8; color: #9a2a1a; }

/* ── Tables ── */
.table-wrap { overflow-x: auto; }
table { width: 100%; border-collapse: collapse; font-size: .83rem; }
thead th {
  background: var(--surface2);
  font-weight: 700; text-align: left;
  padding: 9px 12px;
  border-bottom: 2px solid var(--border);
  white-space: nowrap;
  font-size: .78rem; text-transform: uppercase; letter-spacing: .06em; color: var(--text-muted);
}
tbody tr { border-bottom: 1px solid var(--border); transition: background .12s; }
tbody tr:hover { background: var(--surface2); }
tbody td { padding: 8px 12px; vertical-align: top; }
tbody td.mono { font-family: 'DM Mono', monospace; font-size: .78rem; }
.best-val { font-weight: 700; color: var(--accent); }

/* ── Charts ── */
.chart-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(480px, 1fr)); gap: 20px; }
.chart-container { position: relative; height: 320px; }
.chart-container.tall { height: 420px; }
.chart-container.short { height: 240px; }

.export-btn {
  display: inline-flex; align-items: center; gap: 5px;
  background: var(--surface2); border: 1px solid var(--border);
  border-radius: var(--radius-sm); padding: 4px 10px;
  font-size: .75rem; cursor: pointer; color: var(--text-muted);
  float: right; margin-bottom: 8px;
  transition: background .15s;
}
.export-btn:hover { background: var(--border); color: var(--text); }

/* ── Per-question table ── */
.q-table thead th { position: sticky; top: 0; z-index: 1; }
.q-badge { display: inline-block; padding: 1px 6px; border-radius: 3px; font-size: .7rem; font-family: 'DM Mono', monospace; }
.diff-positive { color: var(--accent); }
.diff-negative { color: var(--accent2); }

/* ── Tabs ── */
.tabs { display: flex; gap: 2px; margin-bottom: 16px; border-bottom: 2px solid var(--border); }
.tab-btn {
  background: none; border: none; cursor: pointer;
  padding: 8px 16px; font-size: .85rem; color: var(--text-muted);
  border-bottom: 2px solid transparent; margin-bottom: -2px;
  transition: color .15s, border-color .15s;
  font-family: 'Lato', sans-serif;
}
.tab-btn.active { color: var(--accent); border-bottom-color: var(--accent); font-weight: 700; }
.tab-panel { display: none; }
.tab-panel.active { display: block; }

/* ── Radar ── */
.radar-wrap { display: flex; flex-wrap: wrap; gap: 20px; justify-content: center; }

/* ── Footer ── */
footer { text-align: center; font-size: .75rem; color: var(--text-light); padding-top: 24px; border-top: 1px solid var(--border); }

/* ── Responsive ── */
@media (max-width: 700px) {
  .chart-grid { grid-template-columns: 1fr; }
  .card-grid { grid-template-columns: 1fr; }
}

/* ── Print / Export ── */
@media print {
  header { position: static; }
  .export-btn { display: none; }
}
"""

JS_UTILS = """
// Color palette (CSS var values resolved at runtime)
const PALETTE = ['#1a6b4a','#e8633a','#3a6bbf','#9b3abf','#c49a1a','#3abfbf','#bf3a6b','#6bbf3a'];
const PALETTE_ALPHA = (i, a) => hexAlpha(PALETTE[i % PALETTE.length], a);

function hexAlpha(hex, alpha) {
  const r = parseInt(hex.slice(1,3),16), g = parseInt(hex.slice(3,5),16), b = parseInt(hex.slice(5,7),16);
  return `rgba(${r},${g},${b},${alpha})`;
}

function exportChart(canvasId, filename) {
  const canvas = document.getElementById(canvasId);
  if (!canvas) return;
  // white bg for PNG
  const tmpCanvas = document.createElement('canvas');
  tmpCanvas.width = canvas.width; tmpCanvas.height = canvas.height;
  const ctx = tmpCanvas.getContext('2d');
  ctx.fillStyle = '#ffffff';
  ctx.fillRect(0, 0, tmpCanvas.width, tmpCanvas.height);
  ctx.drawImage(canvas, 0, 0);
  const a = document.createElement('a');
  a.href = tmpCanvas.toDataURL('image/png');
  a.download = filename + '.png';
  a.click();
}

// Tab switching
function initTabs() {
  document.querySelectorAll('.tabs').forEach(tabsEl => {
    tabsEl.querySelectorAll('.tab-btn').forEach(btn => {
      btn.addEventListener('click', () => {
        const panel = btn.dataset.panel;
        tabsEl.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
        btn.classList.add('active');
        const container = tabsEl.nextElementSibling;
        container.querySelectorAll('.tab-panel').forEach(p => p.classList.remove('active'));
        container.querySelector(`#${panel}`)?.classList.add('active');
      });
    });
  });
}

// Score coloring
function scoreBadge(val) {
  if (val === null || val === undefined) return '<span class="score-badge">N/A</span>';
  const cls = val >= 80 ? 'high' : val >= 50 ? 'mid' : 'low';
  return `<span class="score-badge ${cls}">${val}</span>`;
}

// Best value in array
function isBest(val, arr, higher=true) {
  const clean = arr.filter(v => v !== null && v !== undefined);
  if (!clean.length) return false;
  return higher ? val === Math.max(...clean) : val === Math.min(...clean);
}
"""


def color_class(i: int) -> str:
    return f"c{i % 8}"


def safe(val, fmt=None, decimals=2):
    if val is None:
        return "—"
    if fmt == "pct":
        return f"{val:.{decimals}f}%"
    if fmt == "dec":
        return f"{val:.{decimals}f}"
    return str(val)


def score_cls(val):
    if val is None:
        return "score-badge"
    if val >= 80:
        return "score-badge high"
    if val >= 50:
        return "score-badge mid"
    return "score-badge low"


def json_val(v):
    if v is None:
        return "null"
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, str):
        return json.dumps(v)
    return str(v)


def build_html(runs: list[dict]) -> str:
    runs = [enrich_run(r) for r in runs]
    aggs = [aggregate_run(r) for r in runs]
    labels = [run_label(r) for r in runs]
    short_labels = [run_short_label(r) for r in runs]

    ev_keys = ["answer_correctness", "context_relevance", "faithfulness", "answer_relevance"]
    ev_labels = ["Correctness", "Context Rel.", "Faithfulness", "Answer Rel."]

    now_utc = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    n_runs = len(runs)

    # ── Per-question merged table data ──
    all_questions = []
    seen_q = set()
    for run in runs:
        for r in run.get("results", []):
            q = r.get("query", "")
            if q not in seen_q:
                seen_q.add(q)
                all_questions.append(q)

    q_map: dict[str, list] = {q: [None] * n_runs for q in all_questions}
    for ri, run in enumerate(runs):
        for r in run.get("results", []):
            q = r.get("query", "")
            if q in q_map:
                q_map[q][ri] = r

    # ── Build sections ──

    # 1. Run metadata cards
    run_cards_html = ""
    for i, (run, agg) in enumerate(zip(runs, aggs)):
        meta = run.get("run_metadata", {})
        hw = meta.get("hardware_info", {})
        ret = meta.get("retriever_config", {})
        ts = meta.get("timestamp", "")
        try:
            ts = datetime.fromisoformat(ts.replace("Z", "+00:00")).strftime("%Y-%m-%d %H:%M")
        except:
            pass

        # Build hardware description clearly
        hw_parts = []
        if hw.get("cpu_model"):
            hw_parts.append(f'<span class="k">CPU</span><span class="v">{hw["cpu_model"]}</span>')
        if hw.get("ram_total_gb") is not None:
            hw_parts.append(f'<span class="k">RAM</span><span class="v">{hw["ram_total_gb"]} GB</span>')
        if hw.get("gpu_model"):
            hw_parts.append(f'<span class="k">GPU</span><span class="v">{hw["gpu_model"]}</span>')
        if hw.get("vram_total_gb") is not None:
            hw_parts.append(f'<span class="k">VRAM</span><span class="v">{hw["vram_total_gb"]} GB</span>')
        hw_html = "".join(hw_parts) if hw_parts else '<span class="k">N/A</span>'

        chips = ""
        if agg.get("avg_quality") is not None:
            chips += f'<div class="chip"><span class="chip-val">{agg["avg_quality"]:.1f}</span><span class="chip-lbl">avg quality</span></div>'
        if agg.get("avg_latency") is not None:
            chips += f'<div class="chip"><span class="chip-val">{agg["avg_latency"]:.2f}s</span><span class="chip-lbl">avg latency</span></div>'
        if agg.get("avg_tokens_per_sec") is not None:
            chips += f'<div class="chip"><span class="chip-val">{agg["avg_tokens_per_sec"]:.1f}</span><span class="chip-lbl">tok/s</span></div>'

        run_cards_html += f"""
        <div class="card run-card {color_class(i)}">
          <h3>Run #{i+1}</h3>
          <div class="model-name">{labels[i]}</div>
          <div class="meta-kv">
            <span class="k">Embedding</span><span class="v">{meta.get('embedding_model','—')}</span>
            <span class="k">Evaluator</span><span class="v">{meta.get('evaluator_model','—')}</span>
            <span class="k">Top-K</span><span class="v">{ret.get('top_k','—')}</span>
            <span class="k">Questions</span><span class="v">{agg.get('n_questions','—')}</span>
            <span class="k">Success</span><span class="v">{agg.get('success_rate','—')}%</span>
            {hw_html}
            <span class="k">Timestamp</span><span class="v">{ts}</span>
          </div>
          <div class="chip-row">{chips}</div>
        </div>"""

    # 2. Summary table (unchanged)
    def td_best(vals, val, higher=True, fmt="dec", decimals=2):
        cls = ""
        clean = [v for v in vals if v is not None]
        if clean and val is not None:
            best = max(clean) if higher else min(clean)
            if abs(val - best) < 1e-6:
                cls = ' class="best-val"'
        return f"<td{cls}>{safe(val, fmt, decimals)}</td>"

    agg_rows = ""
    for i, (run, agg) in enumerate(zip(runs, aggs)):
        dot = f'<span style="display:inline-block;width:10px;height:10px;border-radius:50%;background:var(--c{i%8});margin-right:6px;"></span>'
        agg_rows += f"<tr><td>{dot}{short_labels[i]}</td>"

        quality_vals = [a.get("avg_quality") for a in aggs]
        latency_vals = [a.get("avg_latency") for a in aggs]
        tps_vals = [a.get("avg_tokens_per_sec") for a in aggs]
        tokens_vals = [a.get("avg_output_tokens") for a in aggs]
        retrieval_vals = [a.get("avg_retrieval_score") for a in aggs]
        nret_vals = [a.get("avg_n_retrieved") for a in aggs]

        for ek in ev_keys:
            vals = [a.get(f"avg_{ek}") for a in aggs]
            val = agg.get(f"avg_{ek}")
            agg_rows += td_best(vals, val, True, "dec", 1)

        agg_rows += td_best(quality_vals, agg.get("avg_quality"), True, "dec", 1)
        agg_rows += td_best(latency_vals, agg.get("avg_latency"), False, "dec", 2)
        agg_rows += td_best(tps_vals, agg.get("avg_tokens_per_sec"), True, "dec", 1)
        agg_rows += td_best(tokens_vals, agg.get("avg_output_tokens"), True, "dec", 0)
        agg_rows += td_best(retrieval_vals, agg.get("avg_retrieval_score"), True, "dec", 1)
        agg_rows += td_best(nret_vals, agg.get("avg_n_retrieved"), True, "dec", 1)
        agg_rows += "</tr>"

    # 3. Per-question table (unchanged)
    q_rows = ""
    for qi, q in enumerate(all_questions):
        results_for_q = q_map[q]
        q_short = q if len(q) <= 80 else q[:77] + "…"

        qual_vals = []
        for r in results_for_q:
            if r:
                ev = r.get("evaluation") or {}
                vals = [ev.get(k) for k in ev_keys if ev.get(k) is not None]
                qual_vals.append(round(sum(vals)/len(vals), 1) if vals else None)
            else:
                qual_vals.append(None)

        q_rows += f'<tr><td class="mono" style="color:var(--text-muted)">Q{qi+1}</td><td style="max-width:280px;font-size:.78rem">{q_short}</td>'
        for ri, r in enumerate(results_for_q):
            if r is None:
                q_rows += "<td>—</td>"
                continue
            ev = r.get("evaluation") or {}
            aq = qual_vals[ri]
            badge = f'<span class="{score_cls(aq)}">{aq if aq is not None else "N/A"}</span>'
            lat = r.get("latency_sec")
            tps = r.get("tokens_per_sec")
            q_rows += f'<td style="text-align:center">{badge}<br><small style="color:var(--text-muted)">{safe(lat,"dec",1)}s · {safe(tps,"dec",0)} t/s</small></td>'
        q_rows += "</tr>"

    # ── Chart data as JS (unchanged) ──
    labels_js = json.dumps(short_labels)
    ev_labels_js = json.dumps(ev_labels)

    def agg_array(key):
        return json.dumps([a.get(key) for a in aggs])

    q_labels_js = json.dumps([f"Q{i+1}" for i in range(len(all_questions))])

    # Radar
    radar_datasets_parts = []
    for ri, agg in enumerate(aggs):
        vals = [agg.get(f"avg_{k}") or 0 for k in ev_keys]
        radar_datasets_parts.append(
            f'{{"label":{json.dumps(short_labels[ri])},'
            f'"data":{json.dumps(vals)},'
            f'"borderColor":PALETTE[{ri%8}],'
            f'"backgroundColor":PALETTE_ALPHA({ri%8},0.18),'
            f'"pointBackgroundColor":PALETTE[{ri%8}]}}'
        )
    radar_datasets_js = "[" + ",".join(radar_datasets_parts) + "]"

    # Bar quality
    bar_raw = [f"[{','.join(str(a.get(f'avg_{k}') or 0) for k in ev_keys)}]" for a in aggs]
    bar_raw_js = "[" + ",".join(bar_raw) + "]"

    # Line per-question quality
    q_datasets_js_parts = []
    for ri, run in enumerate(runs):
        per_q = []
        for q in all_questions:
            r = q_map[q][ri]
            if r:
                ev = r.get("evaluation") or {}
                vals = [ev.get(k) for k in ev_keys if ev.get(k) is not None]
                per_q.append(round(sum(vals)/len(vals), 1) if vals else None)
            else:
                per_q.append(None)
        q_datasets_js_parts.append(
            f'{{"label":{json.dumps(short_labels[ri])},'
            f'"data":{json.dumps(per_q)},'
            f'"borderColor":PALETTE[{ri%8}],'
            f'"backgroundColor":PALETTE_ALPHA({ri%8},0.12),'
            f'"tension":0.35,"pointRadius":4,"pointHoverRadius":6,"fill":false,"spanGaps":true}}'
        )
    q_datasets_js = "[" + ",".join(q_datasets_js_parts) + "]"

    # Scatter latency-quality
    scatter_datasets_parts = []
    for ri, run in enumerate(runs):
        pts = []
        for r in run.get("results", []):
            if r.get("status") != "success":
                continue
            lat = r.get("latency_sec")
            ev = r.get("evaluation") or {}
            vals = [ev.get(k) for k in ev_keys if ev.get(k) is not None]
            qual = round(sum(vals)/len(vals), 1) if vals else None
            if lat is not None and qual is not None:
                pts.append({"x": round(lat, 3), "y": qual})
        scatter_datasets_parts.append(
            f'{{"label":{json.dumps(short_labels[ri])},'
            f'"data":{json.dumps(pts)},'
            f'"backgroundColor":PALETTE_ALPHA({ri%8},0.6),'
            f'"borderColor":PALETTE[{ri%8}],'
            f'"pointRadius":5,"pointHoverRadius":7}}'
        )
    scatter_datasets_js = "[" + ",".join(scatter_datasets_parts) + "]"

    # Tokens/s per question
    tps_datasets_parts = []
    for ri, run in enumerate(runs):
        per_q = []
        for q in all_questions:
            r = q_map[q][ri]
            per_q.append(r.get("tokens_per_sec") if r else None)
        tps_datasets_parts.append(
            f'{{"label":{json.dumps(short_labels[ri])},'
            f'"data":{json.dumps(per_q)},'
            f'"borderColor":PALETTE[{ri%8}],'
            f'"backgroundColor":PALETTE_ALPHA({ri%8},0.12),'
            f'"tension":0.35,"pointRadius":4,"pointHoverRadius":6,"fill":false,"spanGaps":true}}'
        )
    tps_datasets_js = "[" + ",".join(tps_datasets_parts) + "]"

    # Category bar (if categories present)
    categories = sorted(set(
        r.get("category", "—")
        for run in runs
        for r in run.get("results", [])
        if r.get("category")
    ))

    cat_data = {}
    for cat in categories:
        cat_data[cat] = []
        for ri, run in enumerate(runs):
            results_in_cat = [r for r in run.get("results", []) if r.get("category") == cat and r.get("status") == "success"]
            if not results_in_cat:
                cat_data[cat].append(None)
                continue
            qs = []
            for r in results_in_cat:
                ev = r.get("evaluation") or {}
                vals = [ev.get(k) for k in ev_keys if ev.get(k) is not None]
                qs.append(round(sum(vals)/len(vals), 1) if vals else None)
            qs = [v for v in qs if v is not None]
            cat_data[cat].append(round(sum(qs)/len(qs), 1) if qs else None)

    cat_bar_datasets_parts = []
    for ri in range(n_runs):
        vals = [cat_data[cat][ri] for cat in categories]
        cat_bar_datasets_parts.append(
            f'{{"label":{json.dumps(short_labels[ri])},'
            f'"data":{json.dumps(vals)},'
            f'"backgroundColor":PALETTE_ALPHA({ri%8},0.75),'
            f'"borderColor":PALETTE[{ri%8}],'
            f'"borderWidth":1.5}}'
        )
    cat_bar_datasets_js = "[" + ",".join(cat_bar_datasets_parts) + "]"
    categories_js = json.dumps(categories)

    # Per-question table header
    pq_run_headers = "".join(f'<th>{short_labels[i]} <small style="font-size:.65rem">(quality · lat · tps)</small></th>' for i in range(n_runs))

    # Conditional category tab
    cat_tab_button = ""
    cat_tab_panel = ""
    cat_bar_chart_js = ""
    if len(categories) > 1:
        cat_tab_button = "<button class='tab-btn' data-panel='tab-cat'>By Category</button>"
        cat_tab_panel = f"""<div class='tab-panel' id='tab-cat'><div class='card'><button class='export-btn' onclick="exportChart('barCat','bar_category')">⬇ Export PNG</button><div class='chart-container'><canvas id='barCat'></canvas></div></div></div>"""
        cat_bar_chart_js = f"""
// ── Bar by Category ──
new Chart(document.getElementById('barCat'), {{
  type: 'bar',
  data: {{
    labels: {categories_js},
    datasets: {cat_bar_datasets_js}
  }},
  options: {{
    responsive: true, maintainAspectRatio: false,
    scales: {{
      y: {{ min: 0, max: 100, grid: {{ color: '#eeecea' }}, title: {{ display: true, text: 'Avg Quality Score' }} }},
      x: {{ grid: {{ display: false }} }}
    }},
    plugins: {{ legend: {{ position: 'bottom' }} }}
  }}
}});"""

    # Build HTML
    html = f"""<!DOCTYPE html>
<html lang="it">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>RAG Benchmark Report</title>
<script src="https://cdnjs.cloudflare.com/ajax/libs/Chart.js/4.4.1/chart.umd.min.js"></script>
<style>{CSS}</style>
</head>
<body>

<header>
  <div class="header-inner">
    <h1>RAG Benchmark Report</h1>
    <span class="subtitle">Generated {now_utc} &nbsp;·&nbsp; {n_runs} run{'s' if n_runs!=1 else ''} compared</span>
  </div>
</header>

<div class="page-wrap">

  <!-- ── Run Overview ── -->
  <section class="section">
    <div class="section-title"><span class="icon">⚙️</span> Run Configuration</div>
    <div class="card-grid">
      {run_cards_html}
    </div>
  </section>

  <!-- ── Summary Table ── -->
  <section class="section">
    <div class="section-title"><span class="icon">📊</span> Aggregate Metrics</div>
    <div class="card">
      <p style="font-size:.8rem;color:var(--text-muted);margin-bottom:12px">
        <strong>Bold</strong> = best value per column. Quality scores: 0–100.
      </p>
      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Model</th>
              {"".join(f"<th>{l}</th>" for l in ev_labels)}
              <th>Avg Quality</th>
              <th>Avg Latency ↓</th>
              <th>Avg Tok/s ↑</th>
              <th>Avg Tokens</th>
              <th>Avg Ret.Score</th>
              <th>Avg N Retrieved</th>
            </tr>
          </thead>
          <tbody>{agg_rows}</tbody>
        </table>
      </div>
    </div>
  </section>

  <!-- ── Quality Charts ── -->
  <section class="section">
    <div class="section-title"><span class="icon">🎯</span> Quality Analysis</div>

    <div class="tabs">
      <button class="tab-btn active" data-panel="tab-radar">Radar</button>
      <button class="tab-btn" data-panel="tab-bar">Bar Chart</button>
      <button class="tab-btn" data-panel="tab-perq">Per Question</button>
      {cat_tab_button}
    </div>

    <div>
      <!-- Radar -->
      <div class="tab-panel active" id="tab-radar">
        <div class="card">
          <button class="export-btn" onclick="exportChart('radarChart','radar_quality')">⬇ Export PNG</button>
          <div class="chart-container" style="height:380px">
            <canvas id="radarChart"></canvas>
          </div>
        </div>
      </div>

      <!-- Bar -->
      <div class="tab-panel" id="tab-bar">
        <div class="card">
          <button class="export-btn" onclick="exportChart('barQuality','bar_quality')">⬇ Export PNG</button>
          <div class="chart-container">
            <canvas id="barQuality"></canvas>
          </div>
        </div>
      </div>

      <!-- Per Question Line -->
      <div class="tab-panel" id="tab-perq">
        <div class="card">
          <button class="export-btn" onclick="exportChart('linePerQ','line_per_question')">⬇ Export PNG</button>
          <div class="chart-container tall">
            <canvas id="linePerQ"></canvas>
          </div>
        </div>
      </div>

      {cat_tab_panel}
    </div>
  </section>

  <!-- ── Performance Charts ── -->
  <section class="section">
    <div class="section-title"><span class="icon">⚡</span> Performance</div>
    <div class="chart-grid">
      <div class="card">
        <button class="export-btn" onclick="exportChart('scatterLatQ','scatter_lat_quality')">⬇ Export PNG</button>
        <div style="font-weight:700;margin-bottom:8px;font-size:.85rem">Latency vs Quality (per question)</div>
        <div class="chart-container">
          <canvas id="scatterLatQ"></canvas>
        </div>
      </div>
      <div class="card">
        <button class="export-btn" onclick="exportChart('lineTps','line_tokens_per_sec')">⬇ Export PNG</button>
        <div style="font-weight:700;margin-bottom:8px;font-size:.85rem">Tokens/s per question</div>
        <div class="chart-container">
          <canvas id="lineTps"></canvas>
        </div>
      </div>
      <div class="card">
        <button class="export-btn" onclick="exportChart('barLatency','bar_latency')">⬇ Export PNG</button>
        <div style="font-weight:700;margin-bottom:8px;font-size:.85rem">Average Latency (s) by run</div>
        <div class="chart-container short">
          <canvas id="barLatency"></canvas>
        </div>
      </div>
      <div class="card">
        <button class="export-btn" onclick="exportChart('barTps','bar_tps')">⬇ Export PNG</button>
        <div style="font-weight:700;margin-bottom:8px;font-size:.85rem">Average Tokens/s by run</div>
        <div class="chart-container short">
          <canvas id="barTps"></canvas>
        </div>
      </div>
    </div>
  </section>

  <!-- ── Per-Question Detail ── -->
  <section class="section">
    <div class="section-title"><span class="icon">🔍</span> Per-Question Detail</div>
    <div class="card">
      <div class="table-wrap" style="max-height:520px;overflow-y:auto">
        <table class="q-table">
          <thead>
            <tr>
              <th>#</th>
              <th>Query</th>
              {pq_run_headers}
            </tr>
          </thead>
          <tbody>{q_rows}</tbody>
        </table>
      </div>
    </div>
  </section>

</div><!-- page-wrap -->

<footer class="page-wrap">
  RAG Benchmark Report · {now_utc} · {n_runs} model{'s' if n_runs!=1 else ''} evaluated
</footer>

<script>
{JS_UTILS}

// ─── Chart defaults ───
Chart.defaults.font.family = "'Lato', sans-serif";
Chart.defaults.font.size = 12;
Chart.defaults.color = '#6b6860';
Chart.defaults.plugins.legend.position = 'bottom';

const LABELS = {labels_js};
const EV_LABELS = {ev_labels_js};

// ── Radar ──
new Chart(document.getElementById('radarChart'), {{
  type: 'radar',
  data: {{
    labels: EV_LABELS,
    datasets: {radar_datasets_js}
  }},
  options: {{
    responsive: true, maintainAspectRatio: false,
    scales: {{ r: {{ min: 0, max: 100, ticks: {{ stepSize: 20, backdropColor: 'transparent' }},
      grid: {{ color: '#dedad2' }}, pointLabels: {{ font: {{ size: 13 }} }} }} }},
    plugins: {{ legend: {{ position: 'bottom' }} }}
  }}
}});

// ── Bar Quality (re-render) ──
(function() {{
  const existing = Chart.getChart('barQuality');
  if (existing) existing.destroy();
  const rawByRun = {bar_raw_js};
  new Chart(document.getElementById('barQuality'), {{
    type: 'bar',
    data: {{
      labels: EV_LABELS,
      datasets: LABELS.map((lbl, i) => ({{
        label: lbl,
        data: rawByRun[i],
        backgroundColor: PALETTE_ALPHA(i, 0.75),
        borderColor: PALETTE[i],
        borderWidth: 1.5,
      }}))
    }},
    options: {{
      responsive: true, maintainAspectRatio: false,
      scales: {{
        y: {{ min: 0, max: 100, grid: {{ color: '#eeecea' }}, title: {{ display: true, text: 'Score (0–100)' }} }},
        x: {{ grid: {{ display: false }} }}
      }},
      plugins: {{ legend: {{ position: 'bottom' }} }}
    }}
  }});
}})();

// ── Line Per-Question Quality ──
new Chart(document.getElementById('linePerQ'), {{
  type: 'line',
  data: {{
    labels: {q_labels_js},
    datasets: {q_datasets_js}
  }},
  options: {{
    responsive: true, maintainAspectRatio: false,
    scales: {{
      y: {{ min: 0, max: 100, grid: {{ color: '#eeecea' }}, title: {{ display: true, text: 'Avg Quality Score' }} }},
      x: {{ grid: {{ color: '#eeecea' }} }}
    }},
    plugins: {{ legend: {{ position: 'bottom' }}, tooltip: {{ mode: 'index', intersect: false }} }},
    interaction: {{ mode: 'index', intersect: false }}
  }}
}});

{cat_bar_chart_js}

// ── Scatter Latency vs Quality ──
new Chart(document.getElementById('scatterLatQ'), {{
  type: 'scatter',
  data: {{ datasets: {scatter_datasets_js} }},
  options: {{
    responsive: true, maintainAspectRatio: false,
    scales: {{
      x: {{ title: {{ display: true, text: 'Latency (s)' }}, grid: {{ color: '#eeecea' }} }},
      y: {{ min: 0, max: 100, title: {{ display: true, text: 'Avg Quality' }}, grid: {{ color: '#eeecea' }} }}
    }},
    plugins: {{ legend: {{ position: 'bottom' }}, tooltip: {{ callbacks: {{
      label: ctx => `${{ctx.dataset.label}}: lat=${{ctx.parsed.x}}s, quality=${{ctx.parsed.y}}`
    }} }} }}
  }}
}});

// ── Line Tokens/s ──
new Chart(document.getElementById('lineTps'), {{
  type: 'line',
  data: {{
    labels: {q_labels_js},
    datasets: {tps_datasets_js}
  }},
  options: {{
    responsive: true, maintainAspectRatio: false,
    scales: {{
      y: {{ grid: {{ color: '#eeecea' }}, title: {{ display: true, text: 'Tokens/s' }} }},
      x: {{ grid: {{ color: '#eeecea' }} }}
    }},
    plugins: {{ legend: {{ position: 'bottom' }}, tooltip: {{ mode: 'index', intersect: false }} }},
    interaction: {{ mode: 'index', intersect: false }}
  }}
}});

// ── Bar Avg Latency ──
(function() {{
  const latData = {agg_array("avg_latency")};
  new Chart(document.getElementById('barLatency'), {{
    type: 'bar',
    data: {{
      labels: LABELS,
      datasets: [{{
        label: 'Avg Latency (s)',
        data: latData,
        backgroundColor: LABELS.map((_,i) => PALETTE_ALPHA(i, 0.75)),
        borderColor: LABELS.map((_,i) => PALETTE[i]),
        borderWidth: 1.5,
      }}]
    }},
    options: {{
      responsive: true, maintainAspectRatio: false,
      scales: {{
        y: {{ grid: {{ color: '#eeecea' }}, title: {{ display: true, text: 'Seconds ↓' }} }},
        x: {{ grid: {{ display: false }} }}
      }},
      plugins: {{ legend: {{ display: false }} }}
    }}
  }});
}})();

// ── Bar Avg TPS ──
(function() {{
  const tpsData = {agg_array("avg_tokens_per_sec")};
  new Chart(document.getElementById('barTps'), {{
    type: 'bar',
    data: {{
      labels: LABELS,
      datasets: [{{
        label: 'Avg Tokens/s',
        data: tpsData,
        backgroundColor: LABELS.map((_,i) => PALETTE_ALPHA(i, 0.75)),
        borderColor: LABELS.map((_,i) => PALETTE[i]),
        borderWidth: 1.5,
      }}]
    }},
    options: {{
      responsive: true, maintainAspectRatio: false,
      scales: {{
        y: {{ grid: {{ color: '#eeecea' }}, title: {{ display: true, text: 'Tokens/s ↑' }} }},
        x: {{ grid: {{ display: false }} }}
      }},
      plugins: {{ legend: {{ display: false }} }}
    }}
  }});
}})();

initTabs();
</script>
</body>
</html>"""

    return html


# ─────────────────────────────────────────────
# Main
# ─────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="RAG Benchmark HTML Report Generator")
    parser.add_argument("--folder", "-f", metavar="PATH",
                        help="Folder to scan for *_evaluated.json files")
    parser.add_argument("--filelist", "-l", metavar="TXT",
                        help=".txt file listing paths (folders or .json files, one per line)")
    parser.add_argument("--output", "-o", metavar="HTML", default="rag_report.html",
                        help="Output HTML file (default: rag_report.html)")
    args = parser.parse_args()

    files = collect_files(args)
    if not files:
        sys.exit("[ERROR] No *_evaluated.json files found. Check --folder or --filelist.")

    print(f"[INFO] Loaded {len(files)} file(s):")
    for f in files:
        print(f"       {f}")

    runs = load_runs(files)
    if len(runs) < 1:
        sys.exit("[ERROR] No valid runs loaded.")

    if len(runs) == 1:
        print("[WARN] Only 1 run found — report will show single-run stats without comparison.")

    html = build_html(runs)
    out = Path(args.output)
    out.write_text(html, encoding="utf-8")
    print(f"[OK]  Report written to: {out.resolve()}")


if __name__ == "__main__":
    main()

--- END OF FILE: app/services/benchmark_report.py ---
----------------------------------------

--- START OF FILE: app/services/evaluator.py ---



--- END OF FILE: ragtester.md ---
----------------------------------------

--- START OF FILE: app/database.py ---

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

    # New migration: add hardware_info column to runs table
    run_cols = {
        row["name"]
        for row in conn.execute("PRAGMA table_info(runs)").fetchall()
    }
    if "hardware_info" not in run_cols:
        conn.execute("ALTER TABLE runs ADD COLUMN hardware_info TEXT")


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
    output_token_count  INTEGER DEFAULT 0
);

CREATE TABLE IF NOT EXISTS evaluations (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    result_id           INTEGER NOT NULL UNIQUE REFERENCES run_results(id) ON DELETE CASCADE,
    evaluator_model     TEXT NOT NULL,
    answer_correctness  INTEGER,
    context_relevance   INTEGER,
    faithfulness        INTEGER,
    answer_relevance    INTEGER,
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
    ('default_top_k',       '8'),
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
    created_at  TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now')),
    updated_at  TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now'))
);

CREATE INDEX IF NOT EXISTS idx_async_jobs_key ON async_jobs(job_key);
CREATE INDEX IF NOT EXISTS idx_async_jobs_project ON async_jobs(project_id);
CREATE INDEX IF NOT EXISTS idx_async_jobs_run ON async_jobs(run_id);
"""

--- END OF FILE: app/database.py ---
----------------------------------------

--- START OF FILE: app/services/benchmark_report.py ---

#!/usr/bin/env python3
"""
RAG Benchmark Report Generator
Generates an HTML comparison report from multiple RAG benchmark JSON files.
Now includes one-click CSV export for aggregate metrics, per-question details,
chart PNG exports (entire card with transparent margin), and Markdown table exports.
"""

import argparse
import html
import json
import math
import os
import sys
from pathlib import Path
from datetime import datetime, timezone
from collections import defaultdict


# ─────────────────────────────────────────────
# Data Loading
# ─────────────────────────────────────────────

def find_json_files(path: Path) -> list[Path]:
    """Return all *_evaluated.json files under a path (file or folder)."""
    if path.is_file() and path.suffix == ".json":
        return [path]
    if path.is_dir():
        return sorted(path.glob("*_evaluated.json"))
    return []


def collect_files(args) -> list[Path]:
    files: list[Path] = []

    if args.filelist:
        filelist = Path(args.filelist)
        if not filelist.exists():
            sys.exit(f"[ERROR] filelist not found: {filelist}")
        for line in filelist.read_text().splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            p = Path(line)
            found = find_json_files(p)
            if not found:
                print(f"[WARN] No JSON found at: {p}", file=sys.stderr)
            files.extend(found)

    if args.folder:
        folder = Path(args.folder)
        if not folder.is_dir():
            sys.exit(f"[ERROR] folder not found: {folder}")
        files.extend(find_json_files(folder))

    if not args.folder and not args.filelist:
        # auto-discover in cwd
        files.extend(find_json_files(Path(".")))

    # deduplicate preserving order
    seen = set()
    unique = []
    for f in files:
        key = f.resolve()
        if key not in seen:
            seen.add(key)
            unique.append(f)
    return unique


def load_runs(files: list[Path]) -> list[dict]:
    runs = []
    for f in files:
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
            data["_source_file"] = str(f)
            runs.append(data)
        except Exception as e:
            print(f"[WARN] Could not load {f}: {e}", file=sys.stderr)
    return runs


# ─────────────────────────────────────────────
# Derived Metrics
# ─────────────────────────────────────────────

def enrich_run(run: dict) -> dict:
    """Add derived fields to each result entry."""
    meta = run.get("run_metadata", {})
    for r in run.get("results", []):
        latency = r.get("latency_sec") or 0
        tokens = r.get("output_token_count") or 0
        r["tokens_per_sec"] = round(tokens / latency, 2) if latency > 0 else None

        scores = r.get("retrieval_scores") or []
        r["avg_retrieval_score"] = round(sum(scores) / len(scores), 2) if scores else None

        ev = r.get("evaluation") or {}
        quality_keys = ["answer_correctness", "context_relevance", "faithfulness", "answer_relevance"]
        vals = [ev.get(k) for k in quality_keys if ev.get(k) is not None]
        r["avg_quality"] = round(sum(vals) / len(vals), 2) if vals else None

    return run


def run_label(run: dict) -> str:
    meta = run.get("run_metadata", {})
    return meta.get("rag_model", Path(run["_source_file"]).stem)


def run_short_label(run: dict) -> str:
    """Shorter label for chart axes."""
    label = run_label(run)
    return label if len(label) <= 30 else label[:27] + "…"


def aggregate_run(run: dict) -> dict:
    """Compute per-run aggregated stats."""
    results = [
        r for r in run.get("results", []) 
        if r.get("status") == "success" and r.get("evaluation") is not None and len(r.get("evaluation", {})) > 0
    ]
    if not results:
        return {}

    def mean(vals):
        vals = [v for v in vals if v is not None]
        return round(sum(vals) / len(vals), 2) if vals else None

    ev_keys = ["answer_correctness", "context_relevance", "faithfulness", "answer_relevance"]
    agg = {
        "n_questions": len(results),
        "avg_latency": mean([r.get("latency_sec") for r in results]),
        "avg_tokens_per_sec": mean([r.get("tokens_per_sec") for r in results]),
        "avg_output_tokens": mean([r.get("output_token_count") for r in results]),
        "avg_n_retrieved": mean([r.get("n_retrieved") for r in results]),
        "avg_retrieval_score": mean([r.get("avg_retrieval_score") for r in results]),
        "avg_quality": mean([r.get("avg_quality") for r in results]),
    }
    for k in ev_keys:
        agg[f"avg_{k}"] = mean([r.get("evaluation", {}).get(k) for r in results])

    total_latency = sum(r.get("latency_sec") or 0 for r in results)
    total_tokens = sum(r.get("output_token_count") or 0 for r in results)
    agg["total_tokens_per_sec"] = round(total_tokens / total_latency, 2) if total_latency > 0 else None
    agg["success_rate"] = round(len(results) / len(run.get("results", [])) * 100, 1)

    return agg


# ─────────────────────────────────────────────
# HTML Generation
# ─────────────────────────────────────────────

CSS = """
@import url('https://fonts.googleapis.com/css2?family=DM+Serif+Display:ital@0;1&family=DM+Mono:wght@400;500&family=Lato:wght@300;400;700&display=swap');

*, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }

:root {
  --bg: #f7f6f3;
  --surface: #ffffff;
  --surface2: #f0efe9;
  --border: #dedad2;
  --accent: #1a6b4a;
  --accent2: #e8633a;
  --accent3: #3a6bbf;
  --accent4: #9b3abf;
  --text: #1c1c1a;
  --text-muted: #6b6860;
  --text-light: #9a9890;
  --shadow: 0 1px 3px rgba(0,0,0,.07), 0 4px 12px rgba(0,0,0,.04);
  --shadow-lg: 0 2px 8px rgba(0,0,0,.1), 0 12px 32px rgba(0,0,0,.06);
  --radius: 10px;
  --radius-sm: 6px;

  /* chart palette */
  --c0: #1a6b4a; --c1: #e8633a; --c2: #3a6bbf; --c3: #9b3abf;
  --c4: #c49a1a; --c5: #3abfbf; --c6: #bf3a6b; --c7: #6bbf3a;
}

body {
  font-family: 'Lato', sans-serif;
  background: var(--bg);
  color: var(--text);
  font-size: 15px;
  line-height: 1.65;
}

/* ── Layout ── */
.page-wrap { max-width: 1320px; margin: 0 auto; padding: 0 28px 80px; }

header {
  background: var(--surface);
  border-bottom: 1px solid var(--border);
  padding: 28px 0 22px;
  margin-bottom: 40px;
  position: sticky; top: 0; z-index: 100;
}
.header-inner { max-width: 1320px; margin: 0 auto; padding: 0 28px; display: flex; align-items: baseline; gap: 18px; flex-wrap: wrap; }
header h1 { font-family: 'DM Serif Display', serif; font-size: 1.9rem; color: var(--accent); letter-spacing: -.5px; }
header .subtitle { font-size: .85rem; color: var(--text-muted); }

/* ── Sections ── */
.section { margin-bottom: 48px; }
.section-title {
  font-family: 'DM Serif Display', serif;
  font-size: 1.35rem; color: var(--text);
  border-bottom: 2px solid var(--accent);
  padding-bottom: 6px; margin-bottom: 22px;
  display: flex; align-items: center; gap: 10px;
}
.section-title .icon { font-size: 1.1rem; }

/* ── Cards ── */
.card {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  padding: 22px 24px;
  box-shadow: var(--shadow);
}
.card-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(280px, 1fr)); gap: 16px; }

/* ── Run meta card ── */
.run-card { position: relative; overflow: hidden; }
.run-card::before {
  content: '';
  position: absolute; top: 0; left: 0; right: 0; height: 4px;
}
.run-card.c0::before { background: var(--c0); }
.run-card.c1::before { background: var(--c1); }
.run-card.c2::before { background: var(--c2); }
.run-card.c3::before { background: var(--c3); }
.run-card.c4::before { background: var(--c4); }
.run-card.c5::before { background: var(--c5); }
.run-card.c6::before { background: var(--c6); }
.run-card.c7::before { background: var(--c7); }

.run-card h3 { font-size: .82rem; text-transform: uppercase; letter-spacing: .08em; color: var(--text-muted); margin-bottom: 6px; }
.run-card .model-name { font-family: 'DM Mono', monospace; font-size: .92rem; color: var(--text); font-weight: 500; word-break: break-all; margin-bottom: 12px; }
.run-card .meta-row { display: flex; justify-content: space-between; font-size: .8rem; color: var(--text-muted); border-top: 1px solid var(--border); padding-top: 8px; margin-top: 8px; }
.run-card .meta-kv { display: grid; grid-template-columns: auto 1fr; gap: 2px 10px; font-size: .8rem; }
.run-card .meta-kv .k { color: var(--text-muted); }
.run-card .meta-kv .v { font-family: 'DM Mono', monospace; font-size: .78rem; }

/* ── Stat chips ── */
.chip-row { display: flex; flex-wrap: wrap; gap: 10px; margin-top: 12px; }
.chip {
  background: var(--surface2);
  border: 1px solid var(--border);
  border-radius: 20px;
  padding: 4px 12px;
  font-size: .78rem;
  display: flex; align-items: center; gap: 6px;
}
.chip .chip-val { font-family: 'DM Mono', monospace; font-weight: 500; color: var(--text); }
.chip .chip-lbl { color: var(--text-muted); }

/* ── Score badge ── */
.score-badge {
  display: inline-block;
  padding: 2px 8px;
  border-radius: 4px;
  font-family: 'DM Mono', monospace;
  font-size: .8rem;
  font-weight: 500;
}
.score-badge.high { background: #d4f0e4; color: #1a5c3a; }
.score-badge.mid  { background: #fdf0d8; color: #8a6010; }
.score-badge.low  { background: #fde0d8; color: #9a2a1a; }

/* ── Tables ── */
.table-wrap { overflow-x: auto; }
table { width: 100%; border-collapse: collapse; font-size: .83rem; }
thead th {
  background: var(--surface2);
  font-weight: 700; text-align: left;
  padding: 9px 12px;
  border-bottom: 2px solid var(--border);
  white-space: nowrap;
  font-size: .78rem; text-transform: uppercase; letter-spacing: .06em; color: var(--text-muted);
}
tbody tr { border-bottom: 1px solid var(--border); transition: background .12s; }
tbody tr:hover { background: var(--surface2); }
tbody td { padding: 8px 12px; vertical-align: top; }
tbody td.mono { font-family: 'DM Mono', monospace; font-size: .78rem; }
.best-val { font-weight: 700; color: var(--accent); }

/* ── Charts ── */
.chart-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(480px, 1fr)); gap: 20px; }
.chart-container { position: relative; height: 320px; }
.chart-container.tall { height: 420px; }
.chart-container.short { height: 240px; }

.export-btn {
  display: inline-flex; align-items: center; gap: 5px;
  background: var(--surface2); border: 1px solid var(--border);
  border-radius: var(--radius-sm); padding: 4px 10px;
  font-size: .75rem; cursor: pointer; color: var(--text-muted);
  margin-bottom: 8px;
  transition: background .15s;
  font-family: 'Lato', sans-serif;
}
.export-btn:hover { background: var(--border); color: var(--text); }

/* ── Per-question table ── */
.q-table thead th { position: sticky; top: 0; z-index: 1; }
.q-badge { display: inline-block; padding: 1px 6px; border-radius: 3px; font-size: .7rem; font-family: 'DM Mono', monospace; }
.diff-positive { color: var(--accent); }
.diff-negative { color: var(--accent2); }

/* ── Tabs ── */
.tabs { display: flex; gap: 2px; margin-bottom: 16px; border-bottom: 2px solid var(--border); }
.tab-btn {
  background: none; border: none; cursor: pointer;
  padding: 8px 16px; font-size: .85rem; color: var(--text-muted);
  border-bottom: 2px solid transparent; margin-bottom: -2px;
  transition: color .15s, border-color .15s;
  font-family: 'Lato', sans-serif;
}
.tab-btn.active { color: var(--accent); border-bottom-color: var(--accent); font-weight: 700; }
.tab-panel { display: none; }
.tab-panel.active { display: block; }

/* ── Radar ── */
.radar-wrap { display: flex; flex-wrap: wrap; gap: 20px; justify-content: center; }

/* ── Footer ── */
footer { text-align: center; font-size: .75rem; color: var(--text-light); padding-top: 24px; border-top: 1px solid var(--border); }

/* ── Responsive ── */
@media (max-width: 700px) {
  .chart-grid { grid-template-columns: 1fr; }
  .card-grid { grid-template-columns: 1fr; }
}

/* ── Print / Export ── */
@media print {
  header { position: static; }
  .export-btn { display: none; }
}

/* ── Header export buttons ── */
.export-btn-header {
  background: var(--surface2);
  border: 1px solid var(--border);
  border-radius: 20px;
  padding: 6px 16px;
  font-size: .8rem;
  cursor: pointer;
  font-family: 'Lato', sans-serif;
  color: var(--text-muted);
  transition: background .15s;
}
.export-btn-header:hover { background: var(--border); color: var(--text); }

/* ── Export card wrapper (for PNG capture) ── */
.export-card-wrapper {
  background: transparent;
  padding: 20px;
  display: inline-block;   /* fits content exactly */
}

/* ── Category filter ── */
.filter-card { padding: 16px 20px; }
.filter-actions { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; margin-bottom: 10px; }
.filter-summary { font-size: .8rem; color: var(--text-muted); margin-left: auto; }
.filter-list { display: flex; flex-wrap: wrap; gap: 8px; }
.filter-item {
  display: inline-flex; align-items: center; gap: 6px;
  background: var(--surface2);
  border: 1px solid var(--border);
  border-radius: 16px;
  padding: 4px 10px;
  font-size: .78rem;
}
.filter-item input { accent-color: var(--accent); }

/* Use full width for tabbed charts to avoid horizontal squish */
.tab-panel .export-card-wrapper {
  display: block;
  width: 100%;
}
.tab-panel .card {
  width: 100%;
}

/* Assicura che i canvas dentro le card dei tab prendano tutta la larghezza */
.tab-panel .card .chart-container {
    width: 100% !important;
}
.tab-panel .card .chart-container canvas {
    width: 100% !important;
    height: 100% !important;
}
"""

JS_UTILS = """
// Color palette
const PALETTE = ['#1a6b4a','#e8633a','#3a6bbf','#9b3abf','#c49a1a','#3abfbf','#bf3a6b','#6bbf3a'];
const PALETTE_ALPHA = (i, a) => hexAlpha(PALETTE[i % PALETTE.length], a);

function hexAlpha(hex, alpha) {
  const r = parseInt(hex.slice(1,3),16), g = parseInt(hex.slice(3,5),16), b = parseInt(hex.slice(5,7),16);
  return `rgba(${r},${g},${b},${alpha})`;
}

function initTabs() {
  document.querySelectorAll('.tabs').forEach(tabsEl => {
    tabsEl.querySelectorAll('.tab-btn').forEach(btn => {
      btn.addEventListener('click', () => {
        const panel = btn.dataset.panel;
        tabsEl.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
        btn.classList.add('active');
        const container = tabsEl.nextElementSibling;
        container.querySelectorAll('.tab-panel').forEach(p => p.classList.remove('active'));
        container.querySelector(`#${panel}`)?.classList.add('active');
      });
    });
  });
}

function scoreBadge(val) {
  if (val === null || val === undefined) return '<span class="score-badge">N/A</span>';
  const cls = val >= 80 ? 'high' : val >= 50 ? 'mid' : 'low';
  return `<span class="score-badge ${cls}">${val}</span>`;
}

// ── CSV Utilities ──
function jsonToCSV(data) {
    if (!data || !data.length) return '';
    const headers = Object.keys(data[0]);
    const csvRows = [headers.join(',')];
    for (const row of data) {
        const values = headers.map(h => {
            let val = row[h];
            if (val === null || val === undefined) return '';
            if (typeof val === 'string') return '"' + val.replace(/"/g, '""') + '"';
            return val;
        });
        csvRows.push(values.join(','));
    }
    return csvRows.join('\\n');
}

function downloadCSV(csv, filename) {
    const blob = new Blob([csv], { type: 'text/csv;charset=utf-8;' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = filename;
    a.click();
    URL.revokeObjectURL(url);
}

function exportAggregateCSV() {
  const csv = jsonToCSV(CURRENT_AGG_DATA);
    downloadCSV(csv, 'aggregate_metrics.csv');
}
function exportQuestionsCSV() {
  const csv = jsonToCSV(CURRENT_QUESTIONS_DATA);
    downloadCSV(csv, 'questions_detail.csv');
}
function exportRadarCSV() {
  const csv = jsonToCSV(CURRENT_CHART_DATA.radar);
    downloadCSV(csv, 'radar_quality.csv');
}
function exportScatterCSV() {
  const csv = jsonToCSV(CURRENT_CHART_DATA.scatter);
    downloadCSV(csv, 'scatter_latency_quality.csv');
}
function exportCategoriesCSV() {
  const csv = jsonToCSV(CURRENT_CHART_DATA.categories);
    downloadCSV(csv, 'quality_by_category.csv');
}

// ── PNG Export (entire card with transparent margin) ──
function exportCardPNG(wrapperId, filename) {
    const wrapper = document.getElementById(wrapperId);
    if (!wrapper) return;
    html2canvas(wrapper, {
        backgroundColor: null,   // transparent background
        scale: 2,                // high resolution for print
    }).then(canvas => {
        const a = document.createElement('a');
        a.href = canvas.toDataURL('image/png');
        a.download = filename + '.png';
        a.click();
    });
}

// ── Markdown Table Export (versione corretta) ──
function downloadTableAsMarkdown(tableId, filename) {
    const table = document.getElementById(tableId);
    if (!table) return;
    // Prendi le righe solo dal tbody (se esiste) altrimenti da tutta la tabella
    const tbody = table.querySelector('tbody') || table;
    const rows = Array.from(tbody.querySelectorAll('tr'));
    let md = '';

    // Cerca l'intestazione nel thead (se presente)
    const thead = table.querySelector('thead');
    let headers = [];
    if (thead) {
        const headerRow = thead.querySelector('tr');
        if (headerRow) {
            headers = Array.from(headerRow.querySelectorAll('th')).map(th => cleanCell(th.innerText));
        }
    }
    if (headers.length === 0) {
        // Fallback: cerca th nelle prime righe del tbody (caso non standard)
        if (rows.length > 0) {
            const firstRowCells = rows[0].querySelectorAll('th');
            if (firstRowCells.length > 0) {
                headers = Array.from(firstRowCells).map(th => cleanCell(th.innerText));
                rows.shift(); // rimuovi la riga di intestazione
            }
        }
    }

    if (headers.length > 0) {
        md += '| ' + headers.join(' | ') + ' |\\n';
        md += '|' + headers.map(() => '---').join('|') + '|\\n';
    }

    for (const row of rows) {
        const cells = row.querySelectorAll('td');
        if (cells.length === 0) continue;
        const rowData = Array.from(cells).map(td => cleanCell(td.innerText).replace(/\\|/g, '\\\\|'));
        md += '| ' + rowData.join(' | ') + ' |\\n';
    }

    const blob = new Blob([md], { type: 'text/markdown;charset=utf-8;' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = filename + '.md';
    a.click();
    URL.revokeObjectURL(url);
}

function cleanCell(text) {
    // Sostituisce newline, ritorni a capo e spazi multipli con uno spazio singolo
    return text.replace(/\\s+/g, ' ').trim();
}

// funzione che prende direttamente i dati e li converte in markdown, senza passare per la tabella HTML (utile se vogliamo includere anche dati non mostrati nella tabella)
function downloadPerQuestionMarkdown() {
    if (!CURRENT_QUESTIONS_DATA || !CURRENT_QUESTIONS_DATA.length) return;
  const first = CURRENT_QUESTIONS_DATA[0];
  let runsCount = 0;
  while (first.hasOwnProperty(`run${runsCount+1}_quality`)) runsCount++;

  if (runsCount === 0) return;

  let md = '| # | Query | Category |';
  for (let i = 1; i <= runsCount; i++) {
    md += ` ${LABELS[i-1]} (Quality · Lat · Tps) |`;
  }
  md += '\\n|' + Array(runsCount + 3).fill('---').join('|') + '|\\n';

  for (const q of CURRENT_QUESTIONS_DATA) {
    md += `| ${q.query_id} | ${q.query_text} | ${q.category || ''} |`;
    for (let i = 1; i <= runsCount; i++) {
      const qv = q[`run${i}_quality`];
      const lat = q[`run${i}_latency`];
      const tps = q[`run${i}_tokens_per_sec`];
      const qualityStr = (qv !== null && qv !== undefined) ? Number(qv).toFixed(1) : 'N/A';
      const latStr = (lat !== null && lat !== undefined) ? Number(lat).toFixed(1) + 's' : 'N/A';
      const tpsStr = (tps !== null && tps !== undefined) ? Number(tps).toFixed(0) + ' t/s' : 'N/A';
      md += ` [${qualityStr}] - [${latStr}] - [${tpsStr}] |`;
    }
    md += '\\n';
  }

    const blob = new Blob([md], { type: 'text/markdown;charset=utf-8;' });
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = 'per_question.md';
    a.click();
    URL.revokeObjectURL(a.href);
}
"""

JS_FILTERS = """
function escapeHtml(text) {
  return String(text || '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

function normalizeCategory(q) {
  const raw = (q.category || '').trim();
  return raw ? raw : FALLBACK_CATEGORY;
}

function getAllCategories() {
  const cats = new Set(QUESTIONS_DATA.map(normalizeCategory));
  return Array.from(cats).sort((a, b) => a.localeCompare(b));
}

function getSelectedCategories() {
  const selected = new Set();
  document.querySelectorAll('.filter-item input[type="checkbox"]').forEach(cb => {
    if (cb.checked) selected.add(cb.value);
  });
  return selected;
}

function updateFilterSummary(selectedCount, totalCount, shownCount) {
  const summaryEl = document.getElementById('cat-summary');
  if (!summaryEl) return;
  summaryEl.textContent = `${shownCount} of ${totalCount} questions shown · ${selectedCount} categories selected`;
}

function buildFilterUI() {
  const listEl = document.getElementById('cat-filter-list');
  if (!listEl) return;
  const categories = getAllCategories();
  listEl.innerHTML = categories.map(cat => (
    `<label class="filter-item"><input type="checkbox" value="${escapeHtml(cat)}" checked> ${escapeHtml(cat)}</label>`
  )).join('');

  listEl.querySelectorAll('input[type="checkbox"]').forEach(cb => {
    cb.addEventListener('change', () => applyCategoryFilter());
  });

  const selectAll = document.getElementById('cat-select-all');
  const clearAll = document.getElementById('cat-clear-all');
  selectAll?.addEventListener('click', () => {
    listEl.querySelectorAll('input[type="checkbox"]').forEach(cb => cb.checked = true);
    applyCategoryFilter();
  });
  clearAll?.addEventListener('click', () => {
    listEl.querySelectorAll('input[type="checkbox"]').forEach(cb => cb.checked = false);
    applyCategoryFilter();
  });
}

function mean(values) {
  const clean = values.filter(v => v !== null && v !== undefined && !Number.isNaN(v));
  if (!clean.length) return null;
  const sum = clean.reduce((a, b) => a + b, 0);
  return sum / clean.length;
}

function roundVal(val, decimals) {
  if (val === null || val === undefined) return null;
  const factor = Math.pow(10, decimals);
  return Math.round(val * factor) / factor;
}

function formatVal(val, fmt, decimals) {
  if (val === null || val === undefined) return '—';
  if (fmt === 'dec') return Number(val).toFixed(decimals);
  if (fmt === 'pct') return Number(val).toFixed(decimals) + '%';
  return String(val);
}

function scoreClass(val) {
  if (val === null || val === undefined) return 'score-badge';
  if (val >= 80) return 'score-badge high';
  if (val >= 50) return 'score-badge mid';
  return 'score-badge low';
}

function computeAggregates(filteredQuestions) {
  const aggs = [];
  for (let i = 0; i < LABELS.length; i++) {
    const meta = AGG_DATA[i] || {};
    const prefix = `run${i + 1}_`;
    const quality = filteredQuestions.map(q => q[prefix + 'quality']);
    const correctness = filteredQuestions.map(q => q[prefix + 'correctness']);
    const contextRel = filteredQuestions.map(q => q[prefix + 'context_rel']);
    const faithfulness = filteredQuestions.map(q => q[prefix + 'faithfulness']);
    const answerRel = filteredQuestions.map(q => q[prefix + 'answer_rel']);
    const latency = filteredQuestions.map(q => q[prefix + 'latency']);
    const tps = filteredQuestions.map(q => q[prefix + 'tokens_per_sec']);
    const outputTokens = filteredQuestions.map(q => q[prefix + 'output_tokens']);
    const nRetrieved = filteredQuestions.map(q => q[prefix + 'n_retrieved']);
    const retrievalScore = filteredQuestions.map(q => q[prefix + 'retrieval_score']);

    const successCount = quality.filter(v => v !== null && v !== undefined).length;
    const totalCount = filteredQuestions.length;

    aggs.push({
      run_id: meta.run_id,
      run_name: meta.run_name || LABELS[i],
      model: meta.model || '',
      embedding: meta.embedding || '',
      top_k: meta.top_k || '',
      n_questions: totalCount,
      avg_latency: roundVal(mean(latency), 2),
      avg_tokens_per_sec: roundVal(mean(tps), 2),
      avg_output_tokens: roundVal(mean(outputTokens), 2),
      avg_n_retrieved: roundVal(mean(nRetrieved), 2),
      avg_retrieval_score: roundVal(mean(retrievalScore), 2),
      avg_quality: roundVal(mean(quality), 2),
      avg_answer_correctness: roundVal(mean(correctness), 2),
      avg_context_relevance: roundVal(mean(contextRel), 2),
      avg_faithfulness: roundVal(mean(faithfulness), 2),
      avg_answer_relevance: roundVal(mean(answerRel), 2),
      success_rate: totalCount ? roundVal(successCount / totalCount * 100, 1) : null,
    });
  }
  return aggs;
}

function computeCategoryData(filteredQuestions, categories) {
  return categories.map(cat => {
    const row = { category: cat };
    for (let i = 0; i < LABELS.length; i++) {
      const prefix = `run${i + 1}_`;
      const vals = filteredQuestions
        .filter(q => normalizeCategory(q) === cat)
        .map(q => q[prefix + 'quality'])
        .filter(v => v !== null && v !== undefined);
      row[`run_${LABELS[i]}`] = vals.length ? roundVal(mean(vals), 1) : null;
    }
    return row;
  });
}

function computeScatterData(filteredQuestions) {
  const scatter = [];
  for (let i = 0; i < LABELS.length; i++) {
    const prefix = `run${i + 1}_`;
    filteredQuestions.forEach(q => {
      const lat = q[prefix + 'latency'];
      const qual = q[prefix + 'quality'];
      if (lat !== null && lat !== undefined && qual !== null && qual !== undefined) {
        scatter.push({
          run: LABELS[i],
          query: (q.query_text || '').slice(0, 80),
          latency: roundVal(lat, 3),
          quality: roundVal(qual, 1)
        });
      }
    });
  }
  return scatter;
}

function renderAggregateTable(aggs) {
  const tbody = document.querySelector('#agg-table tbody');
  if (!tbody) return;

  const bestClass = (val, vals, higher) => {
    if (val === null || val === undefined) return '';
    const clean = vals.filter(v => v !== null && v !== undefined);
    if (!clean.length) return '';
    const best = higher ? Math.max(...clean) : Math.min(...clean);
    return Math.abs(val - best) < 1e-6 ? ' class="best-val"' : '';
  };

  const qualityVals = aggs.map(a => a.avg_quality);
  const latencyVals = aggs.map(a => a.avg_latency);
  const tpsVals = aggs.map(a => a.avg_tokens_per_sec);
  const tokensVals = aggs.map(a => a.avg_output_tokens);
  const retrievalVals = aggs.map(a => a.avg_retrieval_score);
  const nretVals = aggs.map(a => a.avg_n_retrieved);

  const rows = aggs.map((agg, i) => {
    const dot = `<span style="display:inline-block;width:10px;height:10px;border-radius:50%;background:var(--c${i % 8});margin-right:6px;"></span>`;
    let row = `<tr><td>${dot}${escapeHtml(LABELS[i])}</td>`;

    const evKeys = ['avg_answer_correctness', 'avg_context_relevance', 'avg_faithfulness', 'avg_answer_relevance'];
    evKeys.forEach(key => {
      const vals = aggs.map(a => a[key]);
      const val = agg[key];
      row += `<td${bestClass(val, vals, true)}>${formatVal(val, 'dec', 1)}</td>`;
    });

    row += `<td${bestClass(agg.avg_quality, qualityVals, true)}>${formatVal(agg.avg_quality, 'dec', 1)}</td>`;
    row += `<td${bestClass(agg.avg_latency, latencyVals, false)}>${formatVal(agg.avg_latency, 'dec', 2)}</td>`;
    row += `<td${bestClass(agg.avg_tokens_per_sec, tpsVals, true)}>${formatVal(agg.avg_tokens_per_sec, 'dec', 1)}</td>`;
    row += `<td${bestClass(agg.avg_output_tokens, tokensVals, true)}>${formatVal(agg.avg_output_tokens, 'dec', 0)}</td>`;
    row += `<td${bestClass(agg.avg_retrieval_score, retrievalVals, true)}>${formatVal(agg.avg_retrieval_score, 'dec', 1)}</td>`;
    row += `<td${bestClass(agg.avg_n_retrieved, nretVals, true)}>${formatVal(agg.avg_n_retrieved, 'dec', 1)}</td>`;
    row += '</tr>';
    return row;
  });

  tbody.innerHTML = rows.join('');
}

function renderPerQuestionTable(filteredQuestions) {
  const tbody = document.querySelector('#q-table tbody');
  if (!tbody) return;
  const rows = filteredQuestions.map((q, idx) => {
    const qShort = (q.query_text || '').length <= 80 ? (q.query_text || '') : (q.query_text || '').slice(0, 77) + '…';
    const cat = normalizeCategory(q);
    let row = `<tr><td class="mono" style="color:var(--text-muted)">Q${idx + 1}</td>` +
      `<td style="max-width:280px;font-size:.78rem">${escapeHtml(qShort)}</td>` +
      `<td style="font-size:.78rem;color:var(--text-muted)">${escapeHtml(cat)}</td>`;

    for (let i = 0; i < LABELS.length; i++) {
      const prefix = `run${i + 1}_`;
      const quality = q[prefix + 'quality'];
      const lat = q[prefix + 'latency'];
      const tps = q[prefix + 'tokens_per_sec'];

      if ((quality === null || quality === undefined) && (lat === null || lat === undefined) && (tps === null || tps === undefined)) {
        row += '<td>—</td>';
        continue;
      }

      const badge = `<span class="${scoreClass(quality)}">${quality !== null && quality !== undefined ? quality : 'N/A'}</span>`;
      row += `<td style="text-align:center">${badge}<br><small style="color:var(--text-muted)">` +
        `${formatVal(lat, 'dec', 1)}s · ${formatVal(tps, 'dec', 0)} t/s</small></td>`;
    }
    row += '</tr>';
    return row;
  });
  tbody.innerHTML = rows.join('');
}

function updateCharts(filteredQuestions, aggs, categories) {
  const labels = filteredQuestions.map((_, i) => `Q${i + 1}`);

  const radarDatasets = aggs.map((agg, i) => ({
    label: LABELS[i],
    data: [
      agg.avg_answer_correctness || 0,
      agg.avg_context_relevance || 0,
      agg.avg_faithfulness || 0,
      agg.avg_answer_relevance || 0,
    ],
    borderColor: PALETTE[i % 8],
    backgroundColor: PALETTE_ALPHA(i % 8, 0.18),
    pointBackgroundColor: PALETTE[i % 8]
  }));

  const barRaw = aggs.map(agg => [
    agg.avg_answer_correctness || 0,
    agg.avg_context_relevance || 0,
    agg.avg_faithfulness || 0,
    agg.avg_answer_relevance || 0,
  ]);

  const perQDatasets = LABELS.map((lbl, i) => {
    const prefix = `run${i + 1}_`;
    const data = filteredQuestions.map(q => q[prefix + 'quality'] ?? null);
    return {
      label: lbl,
      data,
      borderColor: PALETTE[i % 8],
      backgroundColor: PALETTE_ALPHA(i % 8, 0.12),
      tension: 0.35,
      pointRadius: 4,
      pointHoverRadius: 6,
      fill: false,
      spanGaps: true,
    };
  });

  const tpsDatasets = LABELS.map((lbl, i) => {
    const prefix = `run${i + 1}_`;
    const data = filteredQuestions.map(q => q[prefix + 'tokens_per_sec'] ?? null);
    return {
      label: lbl,
      data,
      borderColor: PALETTE[i % 8],
      backgroundColor: PALETTE_ALPHA(i % 8, 0.12),
      tension: 0.35,
      pointRadius: 4,
      pointHoverRadius: 6,
      fill: false,
      spanGaps: true,
    };
  });

  const scatterDatasets = LABELS.map((lbl, i) => {
    const prefix = `run${i + 1}_`;
    const pts = [];
    filteredQuestions.forEach(q => {
      const lat = q[prefix + 'latency'];
      const qual = q[prefix + 'quality'];
      if (lat !== null && lat !== undefined && qual !== null && qual !== undefined) {
        pts.push({ x: roundVal(lat, 3), y: roundVal(qual, 1) });
      }
    });
    return {
      label: lbl,
      data: pts,
      backgroundColor: PALETTE_ALPHA(i % 8, 0.6),
      borderColor: PALETTE[i % 8],
      pointRadius: 5,
      pointHoverRadius: 7
    };
  });

  if (radarChart) {
    radarChart.data.labels = EV_LABELS;
    radarChart.data.datasets = radarDatasets;
    radarChart.update();
  }
  if (barQualityChart) {
    barQualityChart.data.labels = EV_LABELS;
    barQualityChart.data.datasets = barRaw.map((data, i) => ({
      label: LABELS[i],
      data,
      backgroundColor: PALETTE_ALPHA(i, 0.75),
      borderColor: PALETTE[i],
      borderWidth: 1.5,
    }));
    barQualityChart.update();
  }
  if (linePerQChart) {
    linePerQChart.data.labels = labels;
    linePerQChart.data.datasets = perQDatasets;
    linePerQChart.update();
  }
  if (scatterChart) {
    scatterChart.data.datasets = scatterDatasets;
    scatterChart.update();
  }
  if (lineTpsChart) {
    lineTpsChart.data.labels = labels;
    lineTpsChart.data.datasets = tpsDatasets;
    lineTpsChart.update();
  }
  if (barLatencyChart) {
    barLatencyChart.data.labels = LABELS;
    barLatencyChart.data.datasets[0].data = aggs.map(a => a.avg_latency);
    barLatencyChart.update();
  }
  if (barTpsChart) {
    barTpsChart.data.labels = LABELS;
    barTpsChart.data.datasets[0].data = aggs.map(a => a.avg_tokens_per_sec);
    barTpsChart.update();
  }

  const catCanvas = document.getElementById('barCat');
  if (catCanvas && barCatChart) {
    const catData = computeCategoryData(filteredQuestions, categories);
    barCatChart.data.labels = categories;
    barCatChart.data.datasets = LABELS.map((lbl, i) => ({
      label: lbl,
      data: catData.map(row => row[`run_${lbl}`]),
      backgroundColor: PALETTE_ALPHA(i, 0.75),
      borderColor: PALETTE[i],
      borderWidth: 1.5,
    }));
    barCatChart.update();
  }
}

function applyCategoryFilter() {
  const selected = getSelectedCategories();
  const filteredQuestions = QUESTIONS_DATA.filter(q => selected.has(normalizeCategory(q)));
  const selectedCategories = Array.from(selected).sort((a, b) => a.localeCompare(b));

  CURRENT_QUESTIONS_DATA = filteredQuestions;
  CURRENT_AGG_DATA = computeAggregates(filteredQuestions);
  CURRENT_CHART_DATA = {
    radar: CURRENT_AGG_DATA.map((a, i) => ({
      run: LABELS[i],
      correctness: a.avg_answer_correctness,
      context_relevance: a.avg_context_relevance,
      faithfulness: a.avg_faithfulness,
      answer_relevance: a.avg_answer_relevance,
    })),
    scatter: computeScatterData(filteredQuestions),
    categories: computeCategoryData(filteredQuestions, selectedCategories),
  };

  renderAggregateTable(CURRENT_AGG_DATA);
  renderPerQuestionTable(filteredQuestions);
  updateCharts(filteredQuestions, CURRENT_AGG_DATA, selectedCategories);
  updateFilterSummary(selected.size, QUESTIONS_DATA.length, filteredQuestions.length);
}
"""


def color_class(i: int) -> str:
    return f"c{i % 8}"


def safe(val, fmt=None, decimals=2):
    if val is None:
        return "—"
    if fmt == "pct":
        return f"{val:.{decimals}f}%"
    if fmt == "dec":
        return f"{val:.{decimals}f}"
    return str(val)


def score_cls(val):
    if val is None:
        return "score-badge"
    if val >= 80:
        return "score-badge high"
    if val >= 50:
        return "score-badge mid"
    return "score-badge low"


def json_val(v):
    if v is None:
        return "null"
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, str):
        return json.dumps(v)
    return str(v)


def html_escape(value: str) -> str:
  return html.escape(value or "", quote=True)


def build_html(runs: list[dict]) -> str:
    runs = [enrich_run(r) for r in runs]
    aggs = [aggregate_run(r) for r in runs]
    labels = [run_label(r) for r in runs]
    short_labels = [run_short_label(r) for r in runs]

    ev_keys = ["answer_correctness", "context_relevance", "faithfulness", "answer_relevance"]
    ev_labels = ["Correctness", "Context Rel.", "Faithfulness", "Answer Rel."]

    now_utc = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    n_runs = len(runs)

    # ── Per-question merged table data ──
    all_questions = []
    seen_q = set()
    for run in runs:
        for r in run.get("results", []):
            q = r.get("query", "")
            if q not in seen_q:
                seen_q.add(q)
                all_questions.append(q)

    q_map: dict[str, list] = {q: [None] * n_runs for q in all_questions}
    for ri, run in enumerate(runs):
        for r in run.get("results", []):
            q = r.get("query", "")
            if q in q_map:
                q_map[q][ri] = r

    category_map = {}
    for run in runs:
      for r in run.get("results", []):
        q = r.get("query", "")
        if q and q not in category_map:
          category_map[q] = r.get("category", "")

    # ── CSV Data ──
    agg_data = []
    for i, (run, agg) in enumerate(zip(runs, aggs)):
        meta = run.get("run_metadata", {})
        agg_data.append({
            "run_id": i + 1,
            "run_name": short_labels[i],
            "model": meta.get("rag_model", ""),
            "embedding": meta.get("embedding_model", ""),
            "top_k": meta.get("retriever_config", {}).get("top_k", ""),
            "total_queries": agg.get("n_questions"),
            "success_rate": agg.get("success_rate"),
            "correctness": agg.get("avg_answer_correctness"),
            "context_relevance": agg.get("avg_context_relevance"),
            "faithfulness": agg.get("avg_faithfulness"),
            "answer_relevance": agg.get("avg_answer_relevance"),
            "avg_quality": agg.get("avg_quality"),
            "avg_latency_sec": agg.get("avg_latency"),
            "avg_tokens_per_sec": agg.get("avg_tokens_per_sec"),
            "avg_output_tokens": agg.get("avg_output_tokens"),
            "avg_retrieval_score": agg.get("avg_retrieval_score"),
            "avg_n_retrieved": agg.get("avg_n_retrieved"),
        })

    questions_data = []
    for qi, q in enumerate(all_questions):
      row = {
        "query_id": qi + 1,
        "query_text": q[:100] + ("…" if len(q) > 100 else ""),
        "category": category_map.get(q, "")
      }
      for ri in range(n_runs):
          r = q_map[q][ri]
          prefix = f"run{ri+1}_"
          if r is None:
              row.update({prefix + k: None for k in ["quality","correctness","context_rel","faithfulness","answer_rel","latency","tokens_per_sec","output_tokens","n_retrieved","retrieval_score"]})
          else:
              ev = r.get("evaluation") or {}
              q_vals = [ev.get(k) for k in ev_keys if ev.get(k) is not None]
              quality = round(sum(q_vals)/len(q_vals), 1) if q_vals else None
              row.update({
                  prefix + "quality": quality,
                  prefix + "correctness": ev.get("answer_correctness"),
                  prefix + "context_rel": ev.get("context_relevance"),
                  prefix + "faithfulness": ev.get("faithfulness"),
                  prefix + "answer_rel": ev.get("answer_relevance"),
                  prefix + "latency": r.get("latency_sec"),
                  prefix + "tokens_per_sec": r.get("tokens_per_sec"),
                  prefix + "output_tokens": r.get("output_token_count"),
                  prefix + "n_retrieved": r.get("n_retrieved"),
                  prefix + "retrieval_score": r.get("avg_retrieval_score"),
              })
      questions_data.append(row)

    scatter_data = []
    for ri, run in enumerate(runs):
        for r in run.get("results", []):
            if r.get("status") != "success": continue
            lat = r.get("latency_sec")
            ev = r.get("evaluation") or {}
            vals = [ev.get(k) for k in ev_keys if ev.get(k) is not None]
            qual = round(sum(vals)/len(vals), 1) if vals else None
            if lat is not None and qual is not None:
                scatter_data.append({
                    "run": short_labels[ri],
                    "query": r.get("query", "")[:80],
                    "latency": round(lat, 3),
                    "quality": qual
                })

    categories = sorted(set(
        r.get("category", "—") for run in runs for r in run.get("results", []) if r.get("category")
    ))
    cat_data = {}
    for cat in categories:
        cat_data[cat] = []
        for ri, run in enumerate(runs):
            results_in_cat = [r for r in run.get("results", []) if r.get("category") == cat and r.get("status") == "success"]
            if not results_in_cat:
                cat_data[cat].append(None)
                continue
            qs = []
            for r in results_in_cat:
                ev = r.get("evaluation") or {}
                vals = [ev.get(k) for k in ev_keys if ev.get(k) is not None]
                qs.append(round(sum(vals)/len(vals), 1) if vals else None)
            qs = [v for v in qs if v is not None]
            cat_data[cat].append(round(sum(qs)/len(qs), 1) if qs else None)

    categories_data = []
    for cat in categories:
        row = {"category": cat}
        for ri in range(n_runs):
            row[f"run_{short_labels[ri]}"] = cat_data[cat][ri]
        categories_data.append(row)

    chart_data = {
        "radar": [{"run": short_labels[i], "correctness": a.get("avg_answer_correctness"), "context_relevance": a.get("avg_context_relevance"), "faithfulness": a.get("avg_faithfulness"), "answer_relevance": a.get("avg_answer_relevance")} for i, a in enumerate(aggs)],
        "scatter": scatter_data,
        "categories": categories_data
    }

    agg_data_json = json.dumps(agg_data)
    questions_json = json.dumps(questions_data)
    chart_data_json = json.dumps(chart_data)

    # ── Chart data for JS ──
    labels_js = json.dumps(short_labels)
    ev_labels_js = json.dumps(ev_labels)

    radar_datasets_parts = []
    for ri, agg in enumerate(aggs):
        vals = [agg.get(f"avg_{k}") or 0 for k in ev_keys]
        radar_datasets_parts.append(
            f'{{"label":{json.dumps(short_labels[ri])},"data":{json.dumps(vals)},"borderColor":PALETTE[{ri%8}],"backgroundColor":PALETTE_ALPHA({ri%8},0.18),"pointBackgroundColor":PALETTE[{ri%8}]}}'
        )
    radar_datasets_js = "[" + ",".join(radar_datasets_parts) + "]"

    bar_raw = [f"[{','.join(str(a.get(f'avg_{k}') or 0) for k in ev_keys)}]" for a in aggs]
    bar_raw_js = "[" + ",".join(bar_raw) + "]"

    q_datasets_js_parts = []
    for ri, run in enumerate(runs):
        per_q = []
        for q in all_questions:
            r = q_map[q][ri]
            if r:
                ev = r.get("evaluation") or {}
                vals = [ev.get(k) for k in ev_keys if ev.get(k) is not None]
                per_q.append(round(sum(vals)/len(vals), 1) if vals else None)
            else:
                per_q.append(None)
        q_datasets_js_parts.append(
            f'{{"label":{json.dumps(short_labels[ri])},"data":{json.dumps(per_q)},"borderColor":PALETTE[{ri%8}],"backgroundColor":PALETTE_ALPHA({ri%8},0.12),"tension":0.35,"pointRadius":4,"pointHoverRadius":6,"fill":false,"spanGaps":true}}'
        )
    q_datasets_js = "[" + ",".join(q_datasets_js_parts) + "]"

    scatter_datasets_parts = []
    for ri, run in enumerate(runs):
        pts = []
        for r in run.get("results", []):
            if r.get("status") != "success": continue
            lat = r.get("latency_sec")
            ev = r.get("evaluation") or {}
            vals = [ev.get(k) for k in ev_keys if ev.get(k) is not None]
            qual = round(sum(vals)/len(vals), 1) if vals else None
            if lat is not None and qual is not None:
                pts.append({"x": round(lat, 3), "y": qual})
        scatter_datasets_parts.append(
            f'{{"label":{json.dumps(short_labels[ri])},"data":{json.dumps(pts)},"backgroundColor":PALETTE_ALPHA({ri%8},0.6),"borderColor":PALETTE[{ri%8}],"pointRadius":5,"pointHoverRadius":7}}'
        )
    scatter_datasets_js = "[" + ",".join(scatter_datasets_parts) + "]"

    tps_datasets_parts = []
    for ri, run in enumerate(runs):
        per_q = [q_map[q][ri].get("tokens_per_sec") if q_map[q][ri] else None for q in all_questions]
        tps_datasets_parts.append(
            f'{{"label":{json.dumps(short_labels[ri])},"data":{json.dumps(per_q)},"borderColor":PALETTE[{ri%8}],"backgroundColor":PALETTE_ALPHA({ri%8},0.12),"tension":0.35,"pointRadius":4,"pointHoverRadius":6,"fill":false,"spanGaps":true}}'
        )
    tps_datasets_js = "[" + ",".join(tps_datasets_parts) + "]"

    cat_bar_datasets_parts = []
    for ri in range(n_runs):
        vals = [cat_data[cat][ri] for cat in categories]
        cat_bar_datasets_parts.append(
            f'{{"label":{json.dumps(short_labels[ri])},"data":{json.dumps(vals)},"backgroundColor":PALETTE_ALPHA({ri%8},0.75),"borderColor":PALETTE[{ri%8}],"borderWidth":1.5}}'
        )
    cat_bar_datasets_js = "[" + ",".join(cat_bar_datasets_parts) + "]"
    categories_js = json.dumps(categories)

    cat_tab_button = ""
    cat_tab_panel = ""
    cat_bar_chart_js = ""
    if len(categories) > 1:
        cat_tab_button = "<button class='tab-btn' data-panel='tab-cat'>By Category</button>"
        cat_tab_panel = f"""
        <div class='tab-panel' id='tab-cat'>
          <div id='export-card-cat' class='export-card-wrapper'>
            <div class='card'>
              <div style='font-weight:700;margin-bottom:8px;font-size:.85rem'>Quality by Category (bars)</div>
              <button class='export-btn' onclick="exportCardPNG('export-card-cat','bar_category')">⬇ PNG</button>
              <button class='export-btn' onclick="exportCategoriesCSV()">📥 CSV</button>
              <div class='chart-container'><canvas id='barCat'></canvas></div>
            </div>
          </div>
        </div>"""
        cat_bar_chart_js = f"""
barCatChart = new Chart(document.getElementById('barCat'), {{
  type: 'bar',
  data: {{
    labels: {categories_js},
    datasets: {cat_bar_datasets_js}
  }},
  options: {{
    responsive: true, maintainAspectRatio: false,
    scales: {{
      y: {{ min: 0, max: 100, grid: {{ color: '#eeecea' }}, title: {{ display: true, text: 'Avg Quality Score' }} }},
      x: {{ grid: {{ display: false }} }}
    }},
    plugins: {{ legend: {{ position: 'bottom' }} }}
  }}
}});"""

    # ── Build HTML ──

    # Run metadata cards
    run_cards_html = ""
    for i, (run, agg) in enumerate(zip(runs, aggs)):
        meta = run.get("run_metadata", {})
        hw = meta.get("hardware_info", {})
        ret = meta.get("retriever_config", {})
        ts = meta.get("timestamp", "")
        try:
            ts = datetime.fromisoformat(ts.replace("Z", "+00:00")).strftime("%Y-%m-%d %H:%M")
        except:
            pass

        hw_parts = []
        if hw.get("cpu_model"):
            hw_parts.append(f'<span class="k">CPU</span><span class="v">{hw["cpu_model"]}</span>')
        if hw.get("ram_total_gb") is not None:
            hw_parts.append(f'<span class="k">RAM</span><span class="v">{hw["ram_total_gb"]} GB</span>')
        if hw.get("gpu_model"):
            hw_parts.append(f'<span class="k">GPU</span><span class="v">{hw["gpu_model"]}</span>')
        if hw.get("vram_total_gb") is not None:
            hw_parts.append(f'<span class="k">VRAM</span><span class="v">{hw["vram_total_gb"]} GB</span>')
        hw_html = "".join(hw_parts) if hw_parts else '<span class="k">N/A</span>'

        chips = ""
        if agg.get("avg_quality") is not None:
            chips += f'<div class="chip"><span class="chip-val">{agg["avg_quality"]:.1f}</span><span class="chip-lbl">avg quality</span></div>'
        if agg.get("avg_latency") is not None:
            chips += f'<div class="chip"><span class="chip-val">{agg["avg_latency"]:.2f}s</span><span class="chip-lbl">avg latency</span></div>'
        if agg.get("avg_tokens_per_sec") is not None:
            chips += f'<div class="chip"><span class="chip-val">{agg["avg_tokens_per_sec"]:.1f}</span><span class="chip-lbl">tok/s</span></div>'

        run_cards_html += f"""
        <div class="card run-card {color_class(i)}">
          <h3>Run #{i+1}</h3>
          <div class="model-name">{labels[i]}</div>
          <div class="meta-kv">
            <span class="k">Embedding</span><span class="v">{meta.get('embedding_model','—')}</span>
            <span class="k">Evaluator</span><span class="v">{meta.get('evaluator_model','—')}</span>
            <span class="k">Top-K</span><span class="v">{ret.get('top_k','—')}</span>
            <span class="k">Questions</span><span class="v">{agg.get('n_questions','—')}</span>
            <span class="k">Success</span><span class="v">{agg.get('success_rate','—')}%</span>
            {hw_html}
            <span class="k">Timestamp</span><span class="v">{ts}</span>
          </div>
          <div class="chip-row">{chips}</div>
        </div>"""

    # Summary table
    def td_best(vals, val, higher=True, fmt="dec", decimals=2):
        cls = ""
        clean = [v for v in vals if v is not None]
        if clean and val is not None:
            best = max(clean) if higher else min(clean)
            if abs(val - best) < 1e-6:
                cls = ' class="best-val"'
        return f"<td{cls}>{safe(val, fmt, decimals)}</td>"

    agg_rows = ""
    for i, (run, agg) in enumerate(zip(runs, aggs)):
        dot = f'<span style="display:inline-block;width:10px;height:10px;border-radius:50%;background:var(--c{i%8});margin-right:6px;"></span>'
        agg_rows += f"<tr><td>{dot}{short_labels[i]}</td>"

        quality_vals = [a.get("avg_quality") for a in aggs]
        latency_vals = [a.get("avg_latency") for a in aggs]
        tps_vals = [a.get("avg_tokens_per_sec") for a in aggs]
        tokens_vals = [a.get("avg_output_tokens") for a in aggs]
        retrieval_vals = [a.get("avg_retrieval_score") for a in aggs]
        nret_vals = [a.get("avg_n_retrieved") for a in aggs]

        for ek in ev_keys:
            vals = [a.get(f"avg_{ek}") for a in aggs]
            val = agg.get(f"avg_{ek}")
            agg_rows += td_best(vals, val, True, "dec", 1)

        agg_rows += td_best(quality_vals, agg.get("avg_quality"), True, "dec", 1)
        agg_rows += td_best(latency_vals, agg.get("avg_latency"), False, "dec", 2)
        agg_rows += td_best(tps_vals, agg.get("avg_tokens_per_sec"), True, "dec", 1)
        agg_rows += td_best(tokens_vals, agg.get("avg_output_tokens"), True, "dec", 0)
        agg_rows += td_best(retrieval_vals, agg.get("avg_retrieval_score"), True, "dec", 1)
        agg_rows += td_best(nret_vals, agg.get("avg_n_retrieved"), True, "dec", 1)
        agg_rows += "</tr>"

    # Per-question table rows
    q_rows = ""
    for qi, q in enumerate(all_questions):
        results_for_q = q_map[q]
        q_short = q if len(q) <= 80 else q[:77] + "…"

        qual_vals = []
        for r in results_for_q:
            if r:
                ev = r.get("evaluation") or {}
                vals = [ev.get(k) for k in ev_keys if ev.get(k) is not None]
                qual_vals.append(round(sum(vals)/len(vals), 1) if vals else None)
            else:
                qual_vals.append(None)

        cat = html_escape(category_map.get(q, ""))
        q_rows += f'<tr><td class="mono" style="color:var(--text-muted)">Q{qi+1}</td><td style="max-width:280px;font-size:.78rem">{q_short}</td><td style="font-size:.78rem;color:var(--text-muted)">{cat}</td>'
        for ri, r in enumerate(results_for_q):
            if r is None:
                q_rows += "<td>—</td>"
                continue
            ev = r.get("evaluation") or {}
            aq = qual_vals[ri]
            badge = f'<span class="{score_cls(aq)}">{aq if aq is not None else "N/A"}</span>'
            lat = r.get("latency_sec")
            tps = r.get("tokens_per_sec")
            q_rows += f'<td style="text-align:center">{badge}<br><small style="color:var(--text-muted)">{safe(lat,"dec",1)}s · {safe(tps,"dec",0)} t/s</small></td>'
        q_rows += "</tr>"

    pq_run_headers = "".join(
        f'<th>{short_labels[i]} <small style="font-size:.65rem">(quality · lat · tps)</small></th>'
        for i in range(n_runs)
    )

    # ── HTML assembly ──
    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>RAG Benchmark Report</title>
<script src="https://cdnjs.cloudflare.com/ajax/libs/Chart.js/4.4.1/chart.umd.min.js"></script>
<script src="https://html2canvas.hertzen.com/dist/html2canvas.min.js"></script>
<style>{CSS}</style>
</head>
<body>

<header>
  <div class="header-inner">
    <div>
      <h1>RAG Benchmark Report</h1>
      <span class="subtitle">Generated {now_utc} &nbsp;·&nbsp; {n_runs} run{'s' if n_runs!=1 else ''} compared</span>
    </div>
    <div style="margin-left:auto; display:flex; gap:10px; align-items:center;">
      <button onclick="exportAggregateCSV()" class="export-btn-header">📥 Aggregate CSV</button>
      <button onclick="exportQuestionsCSV()" class="export-btn-header">📥 Per-Question CSV</button>
    </div>
  </div>
</header>

<div class="page-wrap">

  <!-- ── Category Filter ── -->
  <section class="section">
    <div class="section-title"><span class="icon">🏷️</span> Category Filter</div>
    <div class="card filter-card">
      <div class="filter-actions">
        <button class="export-btn" id="cat-select-all">Select all</button>
        <button class="export-btn" id="cat-clear-all">Clear all</button>
        <div class="filter-summary" id="cat-summary"></div>
      </div>
      <div class="filter-list" id="cat-filter-list"></div>
    </div>
  </section>

  <!-- ── Run Overview ── -->
  <section class="section">
    <div class="section-title"><span class="icon">⚙️</span> Run Configuration</div>
    <div class="card-grid">
      {run_cards_html}
    </div>
  </section>

  <!-- ── Summary Table ── -->
  <section class="section">
    <div class="section-title"><span class="icon">📊</span> Aggregate Metrics</div>
    <div class="card">
      <p style="font-size:.8rem;color:var(--text-muted);margin-bottom:12px">
        <strong>Bold</strong> = best value per column. Quality scores: 0–100.
      </p>
      <div style="display:flex; gap:8px; margin-bottom:8px;">
        <button class="export-btn" onclick="exportAggregateCSV()">📥 CSV</button>
        <button class="export-btn" onclick="downloadTableAsMarkdown('agg-table','aggregate_metrics')">📥 MD</button>
      </div>
      <div class="table-wrap">
        <table id="agg-table">
          <thead>
            <tr>
              <th>Model</th>
              {"".join(f"<th>{l}</th>" for l in ev_labels)}
              <th>Avg Quality</th>
              <th>Avg Latency ↓</th>
              <th>Avg Tok/s ↑</th>
              <th>Avg Tokens</th>
              <th>Avg Ret.Score</th>
              <th>Avg N Retrieved</th>
            </tr>
          </thead>
          <tbody>{agg_rows}</tbody>
        </table>
      </div>
    </div>
  </section>

  <!-- ── Quality Charts ── -->
  <section class="section">
    <div class="section-title"><span class="icon">🎯</span> Quality Analysis</div>

    <div class="tabs">
      <button class="tab-btn active" data-panel="tab-radar">Radar</button>
      <button class="tab-btn" data-panel="tab-bar">Bar Chart</button>
      <button class="tab-btn" data-panel="tab-perq">Per Question</button>
      {cat_tab_button}
    </div>

    <div>
      <!-- Radar -->
      <div class="tab-panel active" id="tab-radar">
        <div id='export-card-radar' class='export-card-wrapper'>
          <div class='card'>
            <div style='font-weight:700;margin-bottom:8px;font-size:.85rem'>Quality Radar (avg by metric)</div>
            <button class='export-btn' onclick="exportCardPNG('export-card-radar','radar_quality')">⬇ PNG</button>
            <button class='export-btn' onclick="exportRadarCSV()">📥 CSV</button>
            <div class='chart-container' style='height:380px'>
              <canvas id='radarChart'></canvas>
            </div>
          </div>
        </div>
      </div>

      <!-- Bar -->
      <div class="tab-panel" id="tab-bar">
        <div id='export-card-bar' class='export-card-wrapper'>
          <div class='card'>
            <div style='font-weight:700;margin-bottom:8px;font-size:.85rem'>Quality by Metric (bars)</div>
            <button class='export-btn' onclick="exportCardPNG('export-card-bar','bar_quality')">⬇ PNG</button>
            <button class='export-btn' onclick="exportAggregateCSV()">📥 CSV</button>
            <div class='chart-container'>
              <canvas id='barQuality'></canvas>
            </div>
          </div>
        </div>
      </div>

      <!-- Per Question Line -->
      <div class="tab-panel" id="tab-perq">
        <div id='export-card-line' class='export-card-wrapper'>
          <div class='card'>
            <div style='font-weight:700;margin-bottom:8px;font-size:.85rem'>Quality per Question (line)</div>
            <button class='export-btn' onclick="exportCardPNG('export-card-line','line_per_question')">⬇ PNG</button>
            <button class='export-btn' onclick="exportQuestionsCSV()">📥 CSV</button>
            <div class='chart-container tall'>
              <canvas id='linePerQ'></canvas>
            </div>
          </div>
        </div>
      </div>

      {cat_tab_panel}
    </div>
  </section>

  <!-- ── Performance Charts ── -->
  <section class="section">
    <div class="section-title"><span class="icon">⚡</span> Performance</div>
    <div class="chart-grid">
      <div id='export-card-scatter' class='export-card-wrapper'>
        <div class='card'>
          <button class='export-btn' onclick="exportCardPNG('export-card-scatter','scatter_lat_quality')">⬇ PNG</button>
          <button class='export-btn' onclick="exportScatterCSV()">📥 CSV</button>
          <div style='font-weight:700;margin-bottom:8px;font-size:.85rem'>Latency vs Quality (per question)</div>
          <div class='chart-container'>
            <canvas id='scatterLatQ'></canvas>
          </div>
        </div>
      </div>
      <div id='export-card-tps' class='export-card-wrapper'>
        <div class='card'>
          <button class='export-btn' onclick="exportCardPNG('export-card-tps','line_tokens_per_sec')">⬇ PNG</button>
          <button class='export-btn' onclick="exportQuestionsCSV()">📥 CSV</button>
          <div style='font-weight:700;margin-bottom:8px;font-size:.85rem'>Tokens/s per question</div>
          <div class='chart-container'>
            <canvas id='lineTps'></canvas>
          </div>
        </div>
      </div>
      <div id='export-card-lat' class='export-card-wrapper'>
        <div class='card'>
          <button class='export-btn' onclick="exportCardPNG('export-card-lat','bar_latency')">⬇ PNG</button>
          <button class='export-btn' onclick="exportAggregateCSV()">📥 CSV</button>
          <div style='font-weight:700;margin-bottom:8px;font-size:.85rem'>Average Latency (s) by run</div>
          <div class='chart-container short'>
            <canvas id='barLatency'></canvas>
          </div>
        </div>
      </div>
      <div id='export-card-tpsbar' class='export-card-wrapper'>
        <div class='card'>
          <button class='export-btn' onclick="exportCardPNG('export-card-tpsbar','bar_tps')">⬇ PNG</button>
          <button class='export-btn' onclick="exportAggregateCSV()">📥 CSV</button>
          <div style='font-weight:700;margin-bottom:8px;font-size:.85rem'>Average Tokens/s by run</div>
          <div class='chart-container short'>
            <canvas id='barTps'></canvas>
          </div>
        </div>
      </div>
    </div>
  </section>

  <!-- ── Per-Question Detail ── -->
  <section class="section">
    <div class="section-title"><span class="icon">🔍</span> Per-Question Detail</div>
    <div class="card">
      <div style="display:flex; gap:8px; margin-bottom:8px;">
        <button class="export-btn" onclick="exportQuestionsCSV()">📥 CSV</button>
        <button class="export-btn" onclick="downloadPerQuestionMarkdown()">📥 MD</button>
      </div>
      <div class="table-wrap" style="max-height:520px;overflow-y:auto">
        <table id="q-table" class="q-table">
          <thead>
            <tr>
              <th>#</th>
              <th>Query</th>
              <th>Category</th>
              {pq_run_headers}
            </tr>
          </thead>
          <tbody>{q_rows}</tbody>
        </table>
      </div>
    </div>
  </section>

</div><!-- page-wrap -->

<footer class="page-wrap">
  RAG Benchmark Report · {now_utc} · {n_runs} model{'s' if n_runs!=1 else ''} evaluated
</footer>

<script>
{JS_UTILS}
{JS_FILTERS}

Chart.defaults.font.family = "'Lato', sans-serif";
Chart.defaults.font.size = 12;
Chart.defaults.color = '#6b6860';
Chart.defaults.plugins.legend.position = 'bottom';

const LABELS = {labels_js};
const EV_LABELS = {ev_labels_js};
const AGG_DATA = {agg_data_json};
const QUESTIONS_DATA = {questions_json};
const CHART_DATA = {chart_data_json};

const FALLBACK_CATEGORY = 'Uncategorized';
let CURRENT_QUESTIONS_DATA = [...QUESTIONS_DATA];
let CURRENT_AGG_DATA = [...AGG_DATA];
let CURRENT_CHART_DATA = {{ ...CHART_DATA }};

let radarChart;
let barQualityChart;
let linePerQChart;
let scatterChart;
let lineTpsChart;
let barLatencyChart;
let barTpsChart;
let barCatChart;

// ── Radar ──
radarChart = new Chart(document.getElementById('radarChart'), {{
  type: 'radar',
  data: {{
    labels: EV_LABELS,
    datasets: {radar_datasets_js}
  }},
  options: {{
    responsive: true, maintainAspectRatio: false,
    scales: {{ r: {{ min: 0, max: 100, ticks: {{ stepSize: 20, backdropColor: 'transparent' }},
      grid: {{ color: '#dedad2' }}, pointLabels: {{ font: {{ size: 13 }} }} }} }},
    plugins: {{ legend: {{ position: 'bottom' }} }}
  }}
}});

// ── Bar Quality ──
(function() {{
  const existing = Chart.getChart('barQuality');
  if (existing) existing.destroy();
  const rawByRun = {bar_raw_js};
  barQualityChart = new Chart(document.getElementById('barQuality'), {{
    type: 'bar',
    data: {{
      labels: EV_LABELS,
      datasets: LABELS.map((lbl, i) => ({{
        label: lbl,
        data: rawByRun[i],
        backgroundColor: PALETTE_ALPHA(i, 0.75),
        borderColor: PALETTE[i],
        borderWidth: 1.5,
      }}))
    }},
    options: {{
      responsive: true, maintainAspectRatio: false,
      scales: {{
        y: {{ min: 0, max: 100, grid: {{ color: '#eeecea' }}, title: {{ display: true, text: 'Score (0–100)' }} }},
        x: {{ grid: {{ display: false }} }}
      }},
      plugins: {{ legend: {{ position: 'bottom' }} }}
    }}
  }});
}})();

// ── Line Per-Question Quality ──
linePerQChart = new Chart(document.getElementById('linePerQ'), {{
  type: 'line',
  data: {{
    labels: {json.dumps([f"Q{i+1}" for i in range(len(all_questions))])},
    datasets: {q_datasets_js}
  }},
  options: {{
    responsive: true, maintainAspectRatio: false,
    scales: {{
      y: {{ min: 0, max: 100, grid: {{ color: '#eeecea' }}, title: {{ display: true, text: 'Avg Quality Score' }} }},
      x: {{ grid: {{ color: '#eeecea' }} }}
    }},
    plugins: {{ legend: {{ position: 'bottom' }}, tooltip: {{ mode: 'index', intersect: false }} }},
    interaction: {{ mode: 'index', intersect: false }}
  }}
}});

{cat_bar_chart_js}

// ── Scatter ──
scatterChart = new Chart(document.getElementById('scatterLatQ'), {{
  type: 'scatter',
  data: {{ datasets: {scatter_datasets_js} }},
  options: {{
    responsive: true, maintainAspectRatio: false,
    scales: {{
      x: {{ title: {{ display: true, text: 'Latency (s)' }}, grid: {{ color: '#eeecea' }} }},
      y: {{ min: 0, max: 100, title: {{ display: true, text: 'Avg Quality' }}, grid: {{ color: '#eeecea' }} }}
    }},
    plugins: {{ legend: {{ position: 'bottom' }}, tooltip: {{ callbacks: {{
      label: ctx => `${{ctx.dataset.label}}: lat=${{ctx.parsed.x}}s, quality=${{ctx.parsed.y}}`
    }} }} }}
  }}
}});

// ── Line Tokens/s ──
lineTpsChart = new Chart(document.getElementById('lineTps'), {{
  type: 'line',
  data: {{
    labels: {json.dumps([f"Q{i+1}" for i in range(len(all_questions))])},
    datasets: {tps_datasets_js}
  }},
  options: {{
    responsive: true, maintainAspectRatio: false,
    scales: {{
      y: {{ grid: {{ color: '#eeecea' }}, title: {{ display: true, text: 'Tokens/s' }} }},
      x: {{ grid: {{ color: '#eeecea' }} }}
    }},
    plugins: {{ legend: {{ position: 'bottom' }}, tooltip: {{ mode: 'index', intersect: false }} }},
    interaction: {{ mode: 'index', intersect: false }}
  }}
}});

// ── Bar Avg Latency ──
(function() {{
  const latData = {json.dumps([a.get("avg_latency") for a in aggs])};
  barLatencyChart = new Chart(document.getElementById('barLatency'), {{
    type: 'bar',
    data: {{
      labels: LABELS,
      datasets: [{{
        label: 'Avg Latency (s)',
        data: latData,
        backgroundColor: LABELS.map((_,i) => PALETTE_ALPHA(i, 0.75)),
        borderColor: LABELS.map((_,i) => PALETTE[i]),
        borderWidth: 1.5,
      }}]
    }},
    options: {{
      responsive: true, maintainAspectRatio: false,
      scales: {{
        y: {{ grid: {{ color: '#eeecea' }}, title: {{ display: true, text: 'Seconds ↓' }} }},
        x: {{ grid: {{ display: false }} }}
      }},
      plugins: {{ legend: {{ display: false }} }}
    }}
  }});
}})();

// ── Bar Avg TPS ──
(function() {{
  const tpsData = {json.dumps([a.get("avg_tokens_per_sec") for a in aggs])};
  barTpsChart = new Chart(document.getElementById('barTps'), {{
    type: 'bar',
    data: {{
      labels: LABELS,
      datasets: [{{
        label: 'Avg Tokens/s',
        data: tpsData,
        backgroundColor: LABELS.map((_,i) => PALETTE_ALPHA(i, 0.75)),
        borderColor: LABELS.map((_,i) => PALETTE[i]),
        borderWidth: 1.5,
      }}]
    }},
    options: {{
      responsive: true, maintainAspectRatio: false,
      scales: {{
        y: {{ grid: {{ color: '#eeecea' }}, title: {{ display: true, text: 'Tokens/s ↑' }} }},
        x: {{ grid: {{ display: false }} }}
      }},
      plugins: {{ legend: {{ display: false }} }}
    }}
  }});
}})();

buildFilterUI();
applyCategoryFilter();
initTabs();
</script>
</body>
</html>"""

    return html


# ─────────────────────────────────────────────
# Main
# ─────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="RAG Benchmark HTML Report Generator")
    parser.add_argument("--folder", "-f", metavar="PATH",
                        help="Folder to scan for *_evaluated.json files")
    parser.add_argument("--filelist", "-l", metavar="TXT",
                        help=".txt file listing paths (folders or .json files, one per line)")
    parser.add_argument("--output", "-o", metavar="HTML", default="rag_report.html",
                        help="Output HTML file (default: rag_report.html)")
    args = parser.parse_args()

    files = collect_files(args)
    if not files:
        sys.exit("[ERROR] No *_evaluated.json files found. Check --folder or --filelist.")

    print(f"[INFO] Loaded {len(files)} file(s):")
    for f in files:
        print(f"       {f}")

    runs = load_runs(files)
    if len(runs) < 1:
        sys.exit("[ERROR] No valid runs loaded.")

    if len(runs) == 1:
        print("[WARN] Only 1 run found — report will show single-run stats without comparison.")

    html = build_html(runs)
    out = Path(args.output)
    out.write_text(html, encoding="utf-8")
    print(f"[OK]  Report written to: {out.resolve()}")


if __name__ == "__main__":
    main()

--- END OF FILE: app/services/benchmark_report.py ---
----------------------------------------

--- START OF FILE: app/services/evaluator.py ---

"""
Evaluator service.
Uses an LLM-as-judge to score run results on 4 metrics (0-100 each).
Works with both Ollama and Google Gemini.
"""
from __future__ import annotations

import json
import logging
import re
import time

from ..database import get_db
from .llm_client import get_llm_client, generate_with_limits

logger = logging.getLogger(__name__)

_EVAL_PROMPT = """You are an expert evaluator for RAG (Retrieval-Augmented Generation) systems.

Evaluate the generated answer using the four metrics below and return ONLY valid JSON.

QUERY:
{query}

EXPECTED ANSWER:
{expected_answer}

GENERATED ANSWER:
{generated_answer}

RETRIEVED CONTEXTS:
{contexts}

Scoring range: integer 0-100 for each metric.

- answer_correctness: factual alignment with the expected answer.
- context_relevance: how useful the retrieved contexts are for answering the query.
- faithfulness: whether the answer is grounded in the provided contexts (no hallucinations).
- answer_relevance: directness and pertinence of the answer to the user query.

{context_note}

Return ONLY this JSON object, no text before or after:
{{"answer_correctness": 0, "context_relevance": 0, "faithfulness": 0, "answer_relevance": 0}}
"""


def _extract_context_texts(value: object, text_keys: set[str]) -> list[str]:
    texts: list[str] = []
    if isinstance(value, str):
        if value.strip():
            texts.append(value)
        return texts
    if isinstance(value, dict):
        for key, val in value.items():
            if key in text_keys and isinstance(val, str) and val.strip():
                texts.append(val)
            else:
                texts.extend(_extract_context_texts(val, text_keys))
        return texts
    if isinstance(value, list):
        for item in value:
            texts.extend(_extract_context_texts(item, text_keys))
        return texts
    return texts


def _contexts_have_text(contexts: list) -> bool:
    if not contexts:
        return False

    # Chiavi comuni per il testo in vari standard (incluso Langchain, OpenAI, etc.)
    text_keys = {"text", "content", "page_content", "document", "snippet"}
    return bool(_extract_context_texts(contexts, text_keys))


def _extract_json(text: str) -> dict | None:
    text = text.strip()
    text = re.sub(r"^```(?:json)?\s*", "", text)
    text = re.sub(r"\s*```$", "", text)
    pattern = r"\{[^{}]*(?:\{[^{}]*\}[^{}]*)*\}"
    for match in re.findall(pattern, text, re.DOTALL):
        try:
            value = json.loads(match)
            if isinstance(value, dict):
                return value
        except json.JSONDecodeError:
            continue
    return None


def _coerce_score(value: object) -> int:
    try:
        if value is None:
            return 0
        return int(float(value))
    except (TypeError, ValueError):
        return 0


def _evaluate_single(item: dict, settings: dict[str, str]) -> dict | None:
    contexts = item.get("retrieved_contexts") or []
    if isinstance(contexts, str):
        try:
            contexts = json.loads(contexts)
        except Exception:
            contexts = [contexts]
    text_keys = {"text", "content", "page_content", "document", "snippet"}
    extracted_texts = _extract_context_texts(contexts, text_keys)
    if extracted_texts:
        contexts_text = "\n\n".join(extracted_texts)
    else:
        contexts_text = "\n".join(str(c) for c in contexts) if contexts else "No contexts retrieved"

    if not _contexts_have_text(contexts):
        context_note = (
            "IMPORTANT: The retrieved contexts contain only metadata (titles, URLs, scores) "
            "without the actual document text. Therefore, it is IMPOSSIBLE to reliably assess "
            "faithfulness and context relevance. For this evaluation ONLY, set:\n"
            "- context_relevance = 0\n"
            "- faithfulness = 0\n"
            "Still evaluate answer_correctness and answer_relevance normally by comparing "
            "EXPECTED ANSWER and GENERATED ANSWER.\n"
            "These two scores will be 0 by default for runs where full texts are not exposed, "
            "ensuring consistent comparisons."
        )
    else:
        context_note = ""

    prompt = _EVAL_PROMPT.format(
        query=item.get("query", ""),
        expected_answer=item.get("expected_answer", ""),
        generated_answer=item.get("generated_answer", ""),
        contexts=contexts_text,
        context_note=context_note,
    )

    temperature = float(settings.get("eval_temperature", "0.2"))
    client = get_llm_client(settings, role="evaluator")

    last_error: Exception | None = None
    for attempt in range(1, 4):
        try:
            raw = generate_with_limits(client, settings, prompt, temperature)
            parsed = _extract_json(raw)
            if not parsed:
                logger.warning("Could not parse evaluation JSON (attempt %d): %s", attempt, raw[:200])
                last_error = None
            else:
                result = {
                    "answer_correctness": max(0, min(100, _coerce_score(parsed.get("answer_correctness", 0)))),
                    "context_relevance":  max(0, min(100, _coerce_score(parsed.get("context_relevance", 0)))),
                    "faithfulness":       max(0, min(100, _coerce_score(parsed.get("faithfulness", 0)))),
                    "answer_relevance":   max(0, min(100, _coerce_score(parsed.get("answer_relevance", 0)))),
                }
                return result
        except Exception as exc:
            last_error = exc

        if attempt < 3:
            time.sleep(0.3)

    if last_error is not None:
        logger.error("Evaluation error after retries: %s", last_error)
    return None


def evaluate_run(run_id: int, settings: dict[str, str], progress_callback=None) -> None:
    """
    Evaluate all un-evaluated successful results for a run.
    Inserts rows into `evaluations` table.
    """
    with get_db() as conn:
        pending = conn.execute(
            """SELECT rr.* FROM run_results rr
               LEFT JOIN evaluations e ON e.result_id = rr.id
               WHERE rr.run_id = ? AND rr.is_selected = 1 AND rr.status = 'success' AND e.id IS NULL""",
            (run_id,),
        ).fetchall()

    if not pending:
        logger.info("No pending evaluations for run %d", run_id)
        return

    provider = settings.get("llm_provider", "ollama")
    evaluator_model = (
        settings.get("evaluator_model", "").strip()
        or (settings.get("google_model") if provider == "google" else settings.get("ollama_model", ""))
    )

    logger.info("Evaluating run %d: %d items with %s/%s", run_id, len(pending), provider, evaluator_model)

    total = len(pending)
    for i, row in enumerate(pending):
        item = dict(row)
        score = _evaluate_single(item, settings)
        if score is None:
            logger.warning("Skipping result_id=%d (evaluation failed)", row["id"])
            continue

        with get_db() as conn:
            conn.execute(
                """INSERT OR REPLACE INTO evaluations
                   (result_id, evaluator_model, answer_correctness, context_relevance, faithfulness, answer_relevance)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (
                    row["id"],
                    evaluator_model,
                    score["answer_correctness"],
                    score["context_relevance"],
                    score["faithfulness"],
                    score["answer_relevance"],
                ),
            )

        if progress_callback:
            should_continue = progress_callback(i + 1, total, row["query"])
            if should_continue is False:
                logger.info("Evaluation for run %d cancelled by user", run_id)
                return

        # Small delay to avoid rate-limiting on cloud providers
        if provider == "google":
            time.sleep(0.5)

    logger.info("Evaluation complete for run %d", run_id)


--- END OF FILE: app/services/evaluator.py ---
----------------------------------------

--- START OF FILE: app/services/job_manager.py ---

"""
Job Manager - Thread-safe async job tracking using SQLite.
Replaces in-memory dicts _gen_jobs and _run_progress.
"""
from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from typing import Optional

from ..database import get_db


def generate_job_key(prefix: str) -> str:
    """Generate unique job key."""
    return f"{prefix}_{uuid.uuid4().hex[:12]}"


_STALE_JOB_MINUTES = 15


def _mark_stale_jobs(run_id: Optional[int], job_type: Optional[str]) -> None:
    """Mark running jobs as error when they have no recent heartbeat."""
    now = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    params: list[object] = [f"-{_STALE_JOB_MINUTES} minutes"]
    where = (
        "status = 'running' AND "
        "datetime(replace(replace(updated_at, 'T', ' '), 'Z', '')) < datetime('now', ?)"
    )

    if run_id is not None:
        where += " AND run_id = ?"
        params.append(run_id)
    if job_type is not None:
        where += " AND job_type = ?"
        params.append(job_type)

    with get_db() as conn:
        conn.execute(
            f"""UPDATE async_jobs
               SET status = 'error',
                   error_msg = 'stale job: no heartbeat',
                   updated_at = ?
               WHERE {where}""",
            (now, *params),
        )


def create_job(job_type: str, project_id: int, run_id: Optional[int] = None) -> str:
    """Create a new job record and return its key."""
    job_key = generate_job_key(job_type[:3])
    with get_db() as conn:
        conn.execute(
            """INSERT INTO async_jobs (job_key, job_type, project_id, run_id, status)
               VALUES (?, ?, ?, ?, 'pending')""",
            (job_key, job_type, project_id, run_id)
        )
    return job_key


def get_job(job_key: str) -> Optional[dict]:
    """Get job by key."""
    with get_db() as conn:
        row = conn.execute(
            "SELECT * FROM async_jobs WHERE job_key = ?",
            (job_key,)
        ).fetchone()
    return dict(row) if row else None


def update_job_progress(job_key: str, done: int, total: int, current_item: str = "") -> None:
    """Update job progress."""
    now = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    with get_db() as conn:
        conn.execute(
            """UPDATE async_jobs 
               SET progress = ?, total = ?, current_item = ?, updated_at = ?, status = 'running'
               WHERE job_key = ?""",
            (done, total, current_item, now, job_key)
        )


def set_job_done(job_key: str, result_data: dict) -> None:
    """Mark job as completed."""
    now = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    with get_db() as conn:
        conn.execute(
            """UPDATE async_jobs 
               SET status = 'done', result_data = ?, updated_at = ?
               WHERE job_key = ?""",
            (json.dumps(result_data), now, job_key)
        )


def set_job_error(job_key: str, error_msg: str) -> None:
    """Mark job as failed."""
    now = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    with get_db() as conn:
        conn.execute(
            """UPDATE async_jobs 
               SET status = 'error', error_msg = ?, updated_at = ?
               WHERE job_key = ?""",
            (str(error_msg)[:500], now, job_key)  # Limit error length
        )


def request_cancel(job_key: str) -> bool:
    """Request job cancellation. Returns True if job exists."""
    with get_db() as conn:
        cur = conn.execute(
            "UPDATE async_jobs SET cancel_requested = 1 WHERE job_key = ?",
            (job_key,)
        )
        return cur.rowcount > 0


def is_cancel_requested(job_key: str) -> bool:
    """Check if cancellation was requested."""
    with get_db() as conn:
        row = conn.execute(
            "SELECT cancel_requested FROM async_jobs WHERE job_key = ?",
            (job_key,)
        ).fetchone()
    return bool(row and row["cancel_requested"])


def set_job_cancelled(job_key: str) -> None:
    """Mark job as cancelled."""
    now = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    with get_db() as conn:
        conn.execute(
            "UPDATE async_jobs SET status = 'cancelled', updated_at = ? WHERE job_key = ?",
            (now, job_key)
        )


def get_run_jobs(run_id: int, job_type: Optional[str] = None) -> list[dict]:
    """Get all jobs for a specific run."""
    _mark_stale_jobs(run_id, job_type)
    with get_db() as conn:
        if job_type:
            rows = conn.execute(
                """SELECT * FROM async_jobs 
                   WHERE run_id = ? AND job_type = ?
                   ORDER BY created_at DESC""",
                (run_id, job_type)
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM async_jobs WHERE run_id = ? ORDER BY created_at DESC",
                (run_id,)
            ).fetchall()
    return [dict(r) for r in rows]


def cleanup_old_jobs(max_age_hours: int = 24) -> int:
    """Remove completed jobs older than specified hours. Returns count deleted."""
    with get_db() as conn:
        cur = conn.execute(
            """DELETE FROM async_jobs 
               WHERE status IN ('done', 'error', 'cancelled')
               AND updated_at < datetime('now', ?)""",
            (f"-{max_age_hours} hours",)
        )
        return cur.rowcount


--- END OF FILE: app/services/job_manager.py ---
----------------------------------------

--- START OF FILE: app/services/question_gen.py ---

"""
Generates question/answer pairs from document content using an LLM.
Returns a list of dicts: {query, expected_answer, source_file, category}.
"""
from __future__ import annotations

import json
import logging
import re

from .llm_client import get_llm_client, generate_with_limits

logger = logging.getLogger(__name__)

_GENERATION_PROMPT = """Sei un esperto nella creazione di dataset di valutazione per sistemi RAG.

Dato il seguente testo estratto dal documento "{source_file}", genera esattamente {n} domande e risposte.

{category_prompt}

{existing_queries_text}

Le domande devono:
- Essere specifiche e basate sul contenuto del testo
- Avere una risposta verificabile nel testo
- Variare in complessità (fattuali, inferenziali, comparative)
- Essere scritte nella stessa lingua del testo

Rispondi SOLO con un array JSON valido, nessun testo prima o dopo:
[
  {{
    "query": "...",
    "expected_answer": "...",
    "category": "{category_name}"
  }}
]

TESTO:
{text}
"""


def _extract_json_array(text: str) -> list[dict]:
    """Extract first JSON array from LLM output."""
    text = text.strip()
    # Strip markdown code fences if present
    text = re.sub(r"^```(?:json)?\s*", "", text)
    text = re.sub(r"\s*```$", "", text)
    match = re.search(r"\[.*\]", text, re.DOTALL)
    if not match:
        return []
    try:
        return json.loads(match.group())
    except json.JSONDecodeError as exc:
        logger.warning("JSON parse error in question generation: %s", exc)
        return []


def generate_questions_from_document(
    content: str,
    source_file: str,
    settings: dict[str, str],
    n_questions: int = 5,
    category_name: str = "standard",
    category_prompt: str = "Genera domande fattuali e dirette sulle informazioni principali del testo.",
    existing_queries: list[str] = [],
) -> list[dict]:
    """
    Generate n_questions QA pairs from document content.
    Returns list of {query, expected_answer, source_file, category}.
    """
    # Chunk if document is very long (keep first ~3000 words for context)
    words = content.split()
    if len(words) > 3000:
        content = " ".join(words[:3000])
        logger.info("Document truncated to 3000 words for question generation")

    client = get_llm_client(settings, role="question_gen")

    existing_queries_text = ""
    if existing_queries:
        truncated = [q[:80] + "..." if len(q) > 80 else q for q in existing_queries]
        existing_queries_text = (
            "Per evitare di ripetere argomenti, NON generare domande simili a queste già presenti nel dataset:\n- " 
            + "\n- ".join(truncated)
        )

    prompt = _GENERATION_PROMPT.format(
        source_file=source_file,
        n=n_questions,
        text=content,
        category_prompt=category_prompt,
        category_name=category_name,
        existing_queries_text=existing_queries_text,
    )

    try:
        raw = generate_with_limits(client, settings, prompt, 0.7)
        items = _extract_json_array(raw)
    except Exception as exc:
        logger.error("LLM call failed during question generation: %s", exc)
        raise RuntimeError(f"LLM call failed during question generation: {exc}") from exc

    results = []
    for item in items:
        if not isinstance(item, dict):
            continue
        query = item.get("query", "").strip()
        answer = item.get("expected_answer", "").strip()
        if query and answer:
            results.append({
                "query": query,
                "expected_answer": answer,
                "source_file": source_file,
                "category": item.get("category", "standard"),
            })

    if not results:
        raise ValueError(
            f"No valid questions generated for '{source_file}'. "
            "The model response was empty or not a valid JSON array with query/expected_answer fields."
        )

    logger.info("Generated %d questions from %s", len(results), source_file)
    return results


--- END OF FILE: app/services/question_gen.py ---
----------------------------------------

--- START OF FILE: app/services/runner.py ---

"""
RAG runner service.
Queries a RAG endpoint (OpenAI-compatible /v1/chat/completions or custom /api/chat)
for each golden item and stores results in the DB.
"""
from __future__ import annotations

import asyncio
import json
import logging
import time
from typing import Generator
from datetime import datetime, timezone

import httpx

import ast

from ..database import get_db

logger = logging.getLogger(__name__)

_OPENAI_CHAT_PATH = "/v1/chat/completions"
_CUSTOM_CHAT_PATH = "/api/chat"


def _get_hardware_info() -> dict:
    """Collect a snapshot of system hardware (CPU, RAM, GPU, VRAM)."""
    info = {
        "cpu_model": None,
        "ram_total_gb": None,
        "gpu_model": None,
        "vram_total_gb": None,
    }
    # CPU & RAM via psutil
    try:
        import psutil
        info["cpu_model"] = psutil.cpu_freq().max if hasattr(psutil, "cpu_freq") else None  # not ideal; use cpu_name if available?
        # Alternative: use platform
        import platform
        info["cpu_model"] = platform.processor() or None
        mem = psutil.virtual_memory()
        info["ram_total_gb"] = round(mem.total / (1024 ** 3), 1)
    except Exception:
        pass

    # GPU info via GPUtil or torch
    try:
        import GPUtil
        gpus = GPUtil.getGPUs()
        if gpus:
            gpu = gpus[0]  # take first
            info["gpu_model"] = gpu.name
            info["vram_total_gb"] = round(gpu.memoryTotal / 1024, 1)
    except Exception:
        try:
            import torch
            if torch.cuda.is_available():
                info["gpu_model"] = torch.cuda.get_device_name(0)
                mem_bytes = torch.cuda.get_device_properties(0).total_memory
                info["vram_total_gb"] = round(mem_bytes / (1024 ** 3), 1)
        except Exception:
            pass

    # Fallback: nvidia-smi subprocess? Not done for brevity.
    return {k: v for k, v in info.items() if v is not None}  # remove None keys


async def _query_rag(endpoint: str, query: str, timeout: int = 60) -> tuple[str, list[str], float, str]:
    """
    Query RAG endpoint. Tries OpenAI-compatible format first, then custom.
    Returns (answer, contexts, latency_sec, raw_response_json_string).
    """
    endpoint = endpoint.rstrip("/")
    start = time.monotonic()

    payload_openai = {
        "model": "rag",
        "messages": [{"role": "user", "content": query}],
        "stream": False,
    }

    async with httpx.AsyncClient(timeout=timeout) as client:
        # Try OpenAI-compatible endpoint
        try:
            resp = await client.post(f"{endpoint}{_OPENAI_CHAT_PATH}", json=payload_openai)
            if resp.status_code == 200:
                data = resp.json()
                answer = data["choices"][0]["message"]["content"]
                # Extract contexts from metadata if present
                contexts = _extract_contexts_openai(data)
                return answer, contexts, time.monotonic() - start, json.dumps(data, ensure_ascii=False)
        except Exception:
            pass

        # Try custom /api/chat
        try:
            payload_custom = {"message": query}
            resp = await client.post(f"{endpoint}{_CUSTOM_CHAT_PATH}", json=payload_custom)
            resp.raise_for_status()
            data = resp.json()
            answer = data.get("response") or data.get("message") or str(data)
            contexts = data.get("contexts") or data.get("retrieved_contexts") or []
            return answer, contexts, time.monotonic() - start, json.dumps(data, ensure_ascii=False)
        except Exception as exc:
            return f"ERROR: {exc}", [], time.monotonic() - start, json.dumps({"error": str(exc)}, ensure_ascii=False)


def _extract_contexts_openai(data: dict) -> list[str]:
    """Extract context strings from an OpenAI-compatible response."""
    # Common patterns: usage.contexts, choices[0].message.context, etc.
    contexts = (
        data.get("contexts")
        or data.get("retrieved_contexts")
        or []
    )
    # Some implementations embed contexts in the message itself
    if not contexts:
        msg = data.get("choices", [{}])[0].get("message", {})
        contexts = msg.get("contexts") or msg.get("retrieved_contexts") or []
    return contexts if isinstance(contexts, list) else []


def _parse_retrieval_scores(contexts: list[str]) -> list[float]:
    scores = []
    for ctx in contexts:
        if "Score:" in ctx:
            try:
                score_str = ctx.split("Score:")[1].split(")")[0].strip()
                scores.append(float(score_str))
            except (IndexError, ValueError):
                pass
    return scores

def _extract_answer_and_sources(answer_text: str):
    """
    Tenta di parsare un testo che ha la forma di una dict Python con chiavi
    'answer' e 'sources'. Se riesce, restituisce (answer_pulita, lista_sources, lista_score).
    Altrimenti restituisce (answer_originale, [], []).
    """
    # Verifica rapida che inizi con '{' e contenga 'sources'
    if not (answer_text.startswith("{") and "'sources':" in answer_text):
        return answer_text, [], []

    try:
        parsed = ast.literal_eval(answer_text)
        if isinstance(parsed, dict):
            real_answer = parsed.get("answer", answer_text)
            sources = parsed.get("sources", [])
            # Estrai score se i sources sono liste di dict con 'score'
            scores = [
                s["score"] for s in sources
                if isinstance(s, dict) and "score" in s
            ]
            return real_answer, sources, scores
    except (ValueError, SyntaxError):
        pass
    return answer_text, [], []


async def run_tests_for_run(run_id: int, progress_callback=None) -> None:
    """
    Execute all pending golden items for a run.
    Updates run_results rows in-place; safe to resume after interruption.
    """
    with get_db() as conn:
        run = conn.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
        if not run:
            raise ValueError(f"Run {run_id} not found")

        endpoint = run["endpoint"]
        top_k = run["top_k"] or 8

        # Load pending results
        pending = conn.execute(
            """SELECT * FROM run_results
               WHERE run_id = ? AND status = 'pending' AND is_selected = 1""",
            (run_id,),
        ).fetchall()

        # Capture and store hardware info if not already present
        if not run["hardware_info"]:
            hw_json = json.dumps(_get_hardware_info())
            conn.execute("UPDATE runs SET hardware_info = ? WHERE id = ?", (hw_json, run_id))

    if not pending:
        logger.info("No pending items for run %d", run_id)
        _mark_run_complete(run_id)
        return

    logger.info("Run %d: %d pending items against %s", run_id, len(pending), endpoint)
    _set_run_status(run_id, "running")

    total = len(pending)
    for i, row in enumerate(pending):
        answer, contexts, latency, raw_response = await _query_rag(endpoint, row["query"])
        scores = _parse_retrieval_scores(contexts)

        # Se contexts è vuoto ma la risposta potrebbe contenere i sources nidificati
        if not contexts:
            answer, contexts_from_text, scores_from_text = _extract_answer_and_sources(answer)
            if contexts_from_text:
                contexts = contexts_from_text
                scores = scores_from_text  # sovrascrivi gli score con quelli estratti
        
        token_count = len(answer.split())
        status = "error" if answer.startswith("ERROR") else "success"

        with get_db() as conn:
            conn.execute(
                """UPDATE run_results SET
                    generated_answer = ?, raw_response = ?, retrieved_contexts = ?, latency_sec = ?,
                    status = ?, n_retrieved = ?, retrieval_scores = ?, output_token_count = ?
                WHERE id = ?""",
                (answer, raw_response, json.dumps(contexts, ensure_ascii=False), latency, status,
                 len(contexts), json.dumps(scores), token_count, row["id"])
            )

        if progress_callback:
            # Se la callback restituisce False, interrompiamo l'esecuzione
            should_continue = progress_callback(i + 1, total, row["query"], status)
            if should_continue is False:
                logger.info("Run %d cancelled by user", run_id)
                _set_run_status(run_id, "cancelled")
                return

    _mark_run_complete(run_id)
    logger.info("Run %d complete", run_id)


def _set_run_status(run_id: int, status: str) -> None:
    now = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    field = "started_at" if status == "running" else "completed_at"
    with get_db() as conn:
        conn.execute(
            f"UPDATE runs SET status = ?, {field} = ? WHERE id = ?",
            (status, now, run_id),
        )


def _mark_run_complete(run_id: int) -> None:
    _set_run_status(run_id, "completed")

--- END OF FILE: app/services/runner.py ---
----------------------------------------

--- START OF FILE: app/routes/compare.py ---

from flask import Blueprint, jsonify, request, Response
from app.database import get_db
from app.services.exporter import export_run_json
from app.services.benchmark_report import build_html

bp = Blueprint('compare', __name__, url_prefix='/api/projects/<int:pid>/compare')


@bp.route('/runs', methods=['GET'])
def list_comparable_runs(pid):
    """Ritorna le run con evaluation completata per un progetto."""
    with get_db() as db:
        rows = db.execute("""
            SELECT r.id, r.name, r.status, r.created_at,
                   r.endpoint as rag_endpoint, r.rag_model, r.embedding_model,
                   COUNT(e.id) as eval_count
            FROM runs r
            LEFT JOIN run_results rr ON rr.run_id = r.id
            LEFT JOIN evaluations e ON e.result_id = rr.id
            WHERE r.project_id = ?
              AND r.status IN ('evaluated', 'completed')
            GROUP BY r.id
            HAVING eval_count > 0
            ORDER BY r.created_at DESC
        """, (pid,)).fetchall()
    return jsonify([dict(r) for r in rows])


@bp.route('/report', methods=['POST'])
def generate_report(pid):
    """
    Body: { "run_ids": [1, 2, 3] }
    Genera il report HTML comparativo e lo restituisce come stringa HTML.
    """
    data = request.get_json()
    run_ids = data.get('run_ids', [])

    if len(run_ids) < 2:
        return jsonify({'error': 'Seleziona almeno 2 run'}), 400

    runs_data = []
    for rid in run_ids:
        run_dict = export_run_json(rid, include_evaluations=True)
        if run_dict:
            # Ensure _source_file is present for report generation
            run_dict.setdefault('_source_file', f"run_{rid}.json")
            runs_data.append(run_dict)

    if len(runs_data) < 2:
        return jsonify({'error': 'Dati insufficienti per il confronto'}), 400

    html_content = build_html(runs_data)
    return Response(html_content, mimetype='text/html')


@bp.route('/export-data', methods=['POST'])
def export_compare_data(pid):
    """
    Body: { "run_ids": [1, 2, 3] }
    Restituisce un JSON contenente i dati completi delle run selezionate.
    """
    data = request.get_json()
    run_ids = data.get('run_ids', [])

    if not run_ids:
        return jsonify({'error': 'Seleziona almeno una run'}), 400

    exported = []
    for rid in run_ids:
        run_dict = export_run_json(rid, include_evaluations=True)
        if run_dict:
            exported.append(run_dict)

    if not exported:
        return jsonify({'error': 'Nessuna run valida trovata'}), 404

    return jsonify(exported)


@bp.route('/export-metrics', methods=['POST'])
def export_metrics(pid):
    """
    Body: { "run_ids": [1,2], "format": "json" | "csv" }
    Restituisce metriche aggregate + per-query (JSON) o solo aggregate (CSV).
    """
    data = request.get_json()
    run_ids = data.get('run_ids', [])
    fmt = data.get('format', 'json').lower()

    if not run_ids:
        return jsonify({'error': 'Seleziona almeno una run'}), 400

    from app.services.exporter import export_compare_metrics, export_compare_metrics_csv

    if fmt == 'csv':
        csv_data = export_compare_metrics_csv(run_ids)
        return Response(csv_data, mimetype='text/csv',
                        headers={'Content-Disposition': f'attachment; filename=compare_metrics_{pid}.csv'})
    else:
        metrics = export_compare_metrics(run_ids)
        return jsonify(metrics)


@bp.route('/export-single-metrics/<int:run_id>', methods=['GET'])
def export_single_run_metrics(pid, run_id):
    """Esporta metriche lean di una singola run (JSON)."""
    # Opzionale: verifica che la run appartenga al progetto pid
    from app.services.exporter import export_run_metrics
    try:
        metrics = export_run_metrics(run_id, include_per_query=True)
        return jsonify(metrics)
    except ValueError as e:
        return jsonify({'error': str(e)}), 404

--- END OF FILE: app/routes/compare.py ---
----------------------------------------

--- START OF FILE: app/routes/dataset.py ---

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
    request_cancel, is_cancel_requested, set_job_cancelled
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

    def _run():
        total_added = 0
        try:
            for idx, doc in enumerate(docs):
                # Controlla cancellazione
                if is_cancel_requested(job_key):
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
                    existing_queries=existing_queries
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
        except Exception as exc:
            set_job_error(job_key, str(exc))

    threading.Thread(target=_run, daemon=True).start()
    return jsonify({"job_key": job_key, "status": "running"}), 202

@bp.post("/generate/cancel/<path:job_key>")
def cancel_generation(project_id: int, job_key: str):
    if request_cancel(job_key):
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


--- END OF FILE: app/routes/dataset.py ---
----------------------------------------

--- START OF FILE: app/routes/golden.py ---

from __future__ import annotations

from flask import Blueprint, jsonify

from ..database import get_db

bp = Blueprint("golden", __name__, url_prefix="/api/projects/<int:project_id>/golden")


@bp.get("/")
def list_golden(project_id: int):
    with get_db() as conn:
        rows = conn.execute(
            """SELECT id, category, query, expected_answer
               FROM golden_items
               WHERE project_id = ?
               ORDER BY id""",
            (project_id,),
        ).fetchall()
    return jsonify([dict(r) for r in rows])


--- END OF FILE: app/routes/golden.py ---
----------------------------------------

--- START OF FILE: app/routes/runs.py ---

from __future__ import annotations

import asyncio
import json
import threading
from typing import Dict

from flask import Blueprint, jsonify, request

from ..database import get_db
from ..services.runner import run_tests_for_run
from ..services.evaluator import evaluate_run
from ..services.exporter import export_run_json
from ..services.job_manager import (
    create_job, update_job_progress, set_job_done, set_job_error,
    request_cancel, is_cancel_requested, set_job_cancelled, get_run_jobs
)

bp = Blueprint("runs", __name__, url_prefix="/api/projects/<int:project_id>/runs")

# ── Stop-event registry ───────────────────────────────────────────────────────
# Maps job_key → threading.Event so that cancel requests can immediately
# signal the worker thread to abort in-flight HTTP calls, not just between items.
#
# HOW TO USE stop_event IN runner.py / evaluator.py:
# ─────────────────────────────────────────────────
# Both run_tests_for_run() and evaluate_run() now receive a `stop_event`
# (threading.Event). Use it to abort long-running HTTP/LLM calls promptly:
#
#   import httpx
#   # For the RAG HTTP call in runner.py:
#   timeout = httpx.Timeout(RAG_TIMEOUT_SEC, connect=10.0)
#   with httpx.Client(timeout=timeout) as client:
#       for item in pending_items:
#           if stop_event.is_set(): break
#           resp = client.post(endpoint, json=payload)
#           ...
#
#   # For local Ollama eval in evaluator.py (blocking):
#   if stop_event.is_set(): break
#   score = _evaluate_single(result, settings, stop_event)
#
#   # For API-based eval (httpx/openai), pass the event and poll it:
#   if stop_event.wait(timeout=0):  # non-blocking check
#       break
#
# The stop_event is set by _signal_stop_event() when the user presses Stop.
# It COMPLEMENTS the cooperative is_cancel_requested() check — the event
# unblocks threads that are sleeping inside an HTTP wait.
_stop_events: Dict[str, threading.Event] = {}
_stop_events_lock = threading.Lock()

def _register_stop_event(job_key: str, event: threading.Event) -> None:
    with _stop_events_lock:
        _stop_events[job_key] = event

def _unregister_stop_event(job_key: str) -> None:
    with _stop_events_lock:
        _stop_events.pop(job_key, None)

def _signal_stop_event(job_key: str) -> None:
    with _stop_events_lock:
        ev = _stop_events.get(job_key)
    if ev:
        ev.set()


# ── Boot health check ─────────────────────────────────────────────────────────

@bp.get("/health-check")
def jobs_health_check(project_id: int):
    """Return jobs that were left in 'running' state (app crashed/restarted)."""
    with get_db() as conn:
        stale = conn.execute(
            """SELECT j.job_key, j.job_type, j.run_id, j.status,
                      j.progress, j.total, j.current_item, j.created_at,
                      r.name as run_name
               FROM async_jobs j
               LEFT JOIN runs r ON r.id = j.run_id
               WHERE j.status = 'running'
               ORDER BY j.created_at DESC""",
        ).fetchall()
    return jsonify({"stale_jobs": [dict(r) for r in stale]})


@bp.post("/health-check/reset-stale")
def reset_stale_jobs(project_id: int):
    """Reset all 'running' jobs to 'error' (called from boot health popup)."""
    with get_db() as conn:
        cur = conn.execute(
            """UPDATE async_jobs
               SET status = 'error',
                   error_msg = 'Reset automatico al riavvio app',
                   cancel_requested = 1,
                   updated_at = strftime('%Y-%m-%dT%H:%M:%SZ','now')
               WHERE status = 'running'"""
        )
        updated = cur.rowcount
        # Also ensure the parent runs are not stuck in 'running'
        conn.execute(
            """UPDATE runs SET status = 'error'
               WHERE status = 'running'
                 AND id NOT IN (
                   SELECT DISTINCT run_id FROM async_jobs WHERE status = 'running'
                 )"""
        )
    return jsonify({"ok": True, "updated": updated})


def _get_settings() -> dict[str, str]:
    with get_db() as conn:
        rows = conn.execute("SELECT key, value FROM settings").fetchall()
    return {r["key"]: r["value"] for r in rows}


@bp.get("/")
def list_runs(project_id: int):
    with get_db() as conn:
        rows = conn.execute(
            """SELECT r.*,
                      COUNT(rr.id) as total_items,
                      SUM(CASE WHEN rr.status='success' THEN 1 ELSE 0 END) as success_count,
                      SUM(CASE WHEN rr.status='error' THEN 1 ELSE 0 END) as error_count,
                      SUM(CASE WHEN rr.status='pending' THEN 1 ELSE 0 END) as pending_count,
                      COUNT(e.id) as evaluated_count
               FROM runs r
               LEFT JOIN run_results rr ON rr.run_id = r.id
               LEFT JOIN evaluations e ON e.result_id = rr.id
               WHERE r.project_id = ?
               GROUP BY r.id ORDER BY r.created_at DESC""",
            (project_id,),
        ).fetchall()
    return jsonify([dict(r) for r in rows])


@bp.post("/")
def create_run(project_id: int):
    data = request.json or {}
    name = (data.get("name") or "").strip()
    if not name:
        return jsonify({"error": "name is required"}), 400

    question_ids = data.get("question_ids")
    if question_ids is not None:
        if not isinstance(question_ids, list):
            return jsonify({"error": "question_ids must be a list of integer IDs"}), 400
        try:
            question_ids = [int(x) for x in question_ids]
        except (TypeError, ValueError):
            return jsonify({"error": "question_ids must be a list of integer IDs"}), 400

    settings = _get_settings()

    # Resolve endpoint: use project endpoint or override from request
    with get_db() as conn:
        project = conn.execute(
            "SELECT * FROM projects WHERE id = ?", (project_id,)
        ).fetchone()
        if not project:
            return jsonify({"error": "Project not found"}), 404

        endpoint = data.get("endpoint") or project["endpoint"]
        rag_model = data.get("rag_model") or settings.get("ollama_model", "")
        embedding_model = data.get("embedding_model") or settings.get("ollama_embed_model", "")
        top_k = int(data.get("top_k") or settings.get("default_top_k", 8))
        version_id = data.get("version_id")

        # Load golden items (for validation or default population)
        golden_items = conn.execute(
            "SELECT * FROM golden_items WHERE project_id = ? ORDER BY id",
            (project_id,),
        ).fetchall()

        if question_ids is None and not golden_items:
            return jsonify({"error": "No golden items in dataset"}), 400

        if question_ids:
            placeholders = ",".join("?" for _ in question_ids)
            valid_rows = conn.execute(
                f"SELECT id FROM golden_items WHERE project_id = ? AND id IN ({placeholders})",
                (project_id, *question_ids),
            ).fetchall()
            valid_ids = {row["id"] for row in valid_rows}
            invalid = [qid for qid in question_ids if qid not in valid_ids]
            if invalid:
                return jsonify({"error": f"Invalid golden item IDs: {invalid}"}), 400

        cur = conn.execute(
            """INSERT INTO runs (project_id, version_id, name, status, rag_model,
               embedding_model, top_k, endpoint)
               VALUES (?, ?, ?, 'pending', ?, ?, ?, ?)""",
            (project_id, version_id, name, rag_model, embedding_model, top_k, endpoint),
        )
        run_id = cur.lastrowid

        # Pre-populate run_results when requested; otherwise leave empty for manual selection.
        items_to_insert = None
        if question_ids is None:
            items_to_insert = golden_items
        elif question_ids:
            items_to_insert = [item for item in golden_items if item["id"] in set(question_ids)]

        if items_to_insert:
            for item in items_to_insert:
                conn.execute(
                    """INSERT INTO run_results
                       (run_id, golden_item_id, category, query, expected_answer)
                       VALUES (?, ?, ?, ?, ?)""",
                    (run_id, item["id"], item["category"], item["query"], item["expected_answer"]),
                )

    return jsonify({"id": run_id}), 201


@bp.post("/<int:run_id>/execute")
def execute_run(project_id: int, run_id: int):
    # Controlla se c'è già un job running per questa run
    existing = get_run_jobs(run_id, 'run_execution')
    if any(j["status"] == 'running' for j in existing):
        return jsonify({"error": "Run already in progress"}), 409

    data = request.json or {}
    mode = data.get("mode", "resume") # 'resume', 'append', o 'overwrite'

    with get_db() as conn:
        if mode == "overwrite":
            # Elimina le valutazioni esistenti e resetta lo stato dei risultati
            conn.execute("DELETE FROM evaluations WHERE result_id IN (SELECT id FROM run_results WHERE run_id = ?)", (run_id,))
            conn.execute("""UPDATE run_results SET status = 'pending', generated_answer = NULL, raw_response = NULL,
                            retrieved_contexts = NULL, latency_sec = NULL, retrieval_scores = NULL WHERE run_id = ?""", (run_id,))
            conn.execute("UPDATE runs SET status = 'pending' WHERE id = ?", (run_id,))
        elif mode == "append":
            # Aggiunge le domande mancanti dal golden dataset
            conn.execute("""
                INSERT INTO run_results (run_id, golden_item_id, category, query, expected_answer)
                SELECT ?, id, category, query, expected_answer FROM golden_items
                WHERE project_id = ? AND id NOT IN (SELECT golden_item_id FROM run_results WHERE run_id = ?)
            """, (run_id, project_id, run_id))
            conn.execute("UPDATE runs SET status = 'pending' WHERE id = ?", (run_id,))

    # Crea job nel database
    job_key = create_job('run_execution', project_id, run_id)

    # stop_event lets the runner abort in-flight HTTP requests immediately
    stop_event = threading.Event()
    _register_stop_event(job_key, stop_event)

    def _progress(done, total, query, status):
        update_job_progress(job_key, done, total, query[:100] if query else "")
        cancelled = is_cancel_requested(job_key)
        if cancelled:
            stop_event.set()
        return not cancelled

    def _run():
        try:
            asyncio.run(run_tests_for_run(run_id, progress_callback=_progress, stop_event=stop_event))
            if is_cancel_requested(job_key):
                set_job_cancelled(job_key)
                with get_db() as conn:
                    conn.execute(
                        "UPDATE runs SET status = 'cancelled' WHERE id = ? AND status = 'running'",
                        (run_id,)
                    )
            else:
                set_job_done(job_key, {"run_id": run_id})
        except Exception as exc:
            set_job_error(job_key, str(exc))
        finally:
            _unregister_stop_event(job_key)

    threading.Thread(target=_run, daemon=True).start()
    return jsonify({"status": "started", "job_key": job_key}), 202

@bp.post("/<int:run_id>/execute/cancel")
def cancel_run(project_id: int, run_id: int):
    jobs = get_run_jobs(run_id, 'run_execution')
    for job in jobs:
        if job["status"] == 'running':
            request_cancel(job["job_key"])
            _signal_stop_event(job["job_key"])  # unblock any in-flight HTTP call
            return jsonify({"status": "cancelling"})
    return jsonify({"status": "no_active_job"})

@bp.post("/<int:run_id>/evaluate")
def evaluate(project_id: int, run_id: int):
    # Controlla job esistente
    existing = get_run_jobs(run_id, 'evaluation')
    if any(j["status"] == 'running' for j in existing):
        return jsonify({"error": "Evaluation already in progress"}), 409

    data = request.json or {}
    mode = data.get("mode", "resume")

    with get_db() as conn:
        run = conn.execute(
            "SELECT id FROM runs WHERE id = ? AND project_id = ?",
            (run_id, project_id),
        ).fetchone()
        if not run:
            return jsonify({"error": "Run not found"}), 404

        if mode == "overwrite":
            conn.execute(
                """DELETE FROM evaluations
                   WHERE result_id IN (
                     SELECT id FROM run_results
                     WHERE run_id = ? AND is_selected = 1 AND status = 'success'
                   )""",
                (run_id,),
            )
            eligible = conn.execute(
                """SELECT COUNT(*) AS c FROM run_results
                   WHERE run_id = ? AND is_selected = 1 AND status = 'success'""",
                (run_id,),
            ).fetchone()["c"]
        else:
            eligible = conn.execute(
                """SELECT COUNT(*) AS c FROM run_results rr
                   LEFT JOIN evaluations e ON e.result_id = rr.id
                   WHERE rr.run_id = ?
                     AND rr.is_selected = 1
                     AND rr.status = 'success'
                     AND e.id IS NULL""",
                (run_id,),
            ).fetchone()["c"]

    if not eligible:
        return jsonify({
            "error": "No selected answered questions available for evaluation"
        }), 400

    settings = _get_settings()
    job_key = create_job('evaluation', project_id, run_id)

    stop_event = threading.Event()
    _register_stop_event(job_key, stop_event)

    def _progress(done, total, query):
        update_job_progress(job_key, done, total, query[:100] if query else "")
        cancelled = is_cancel_requested(job_key)
        if cancelled:
            stop_event.set()
        return not cancelled

    def _run():
        try:
            evaluate_run(run_id, settings, progress_callback=_progress, stop_event=stop_event)
            if is_cancel_requested(job_key):
                set_job_cancelled(job_key)
            else:
                set_job_done(job_key, {"run_id": run_id})
        except Exception as exc:
            set_job_error(job_key, str(exc))
        finally:
            _unregister_stop_event(job_key)

    threading.Thread(target=_run, daemon=True).start()
    return jsonify({"status": "started", "job_key": job_key}), 202

@bp.post("/<int:run_id>/evaluate/cancel")
def cancel_evaluate(project_id: int, run_id: int):
    jobs = get_run_jobs(run_id, 'evaluation')
    for job in jobs:
        if job["status"] == 'running':
            request_cancel(job["job_key"])
            _signal_stop_event(job["job_key"])  # unblock in-flight LLM call
            return jsonify({"status": "cancelling"})
    return jsonify({"status": "no_active_job"})


@bp.post("/<int:run_id>/jobs/reset")
def reset_run_jobs(project_id: int, run_id: int):
    with get_db() as conn:
        run = conn.execute(
            "SELECT id FROM runs WHERE id = ? AND project_id = ?",
            (run_id, project_id),
        ).fetchone()
        if not run:
            return jsonify({"error": "Run not found"}), 404

        cur = conn.execute(
            """UPDATE async_jobs
               SET status = 'error',
                   error_msg = 'force reset by user',
                   cancel_requested = 1,
                   updated_at = strftime('%Y-%m-%dT%H:%M:%SZ','now')
               WHERE run_id = ? AND status IN ('running', 'pending')""",
            (run_id,),
        )
        updated = cur.rowcount

    return jsonify({"ok": True, "updated": updated})


@bp.get("/<int:run_id>/progress")
def run_progress(project_id: int, run_id: int):
    run_jobs = get_run_jobs(run_id, 'run_execution')
    eval_jobs = get_run_jobs(run_id, 'evaluation')

    run_p_raw = run_jobs[0] if run_jobs else {}
    eval_p_raw = eval_jobs[0] if eval_jobs else {}

    def fmt_job(job):
        if not job:
            return {}
        return {
            "total": job.get("total", 0),
            "done": job.get("progress", 0),
            "current_query": job.get("current_item", ""),
            "status": job.get("status", "unknown"),
            "error": job.get("error_msg")
        }

    # Include lightweight results snapshot so the poller needs only ONE request
    # per tick — avoids the second GET /runs/{id} that caused a race condition
    # where openRunDetail saw status="pending" and skipped starting the poller.
    with get_db() as conn:
        rows = conn.execute(
            """SELECT rr.id, rr.status, rr.is_selected, rr.category, rr.query,
                      rr.generated_answer, rr.latency_sec,
                      e.answer_correctness, e.context_relevance,
                      e.faithfulness, e.answer_relevance
               FROM run_results rr
               LEFT JOIN evaluations e ON e.result_id = rr.id
               WHERE rr.run_id = ? ORDER BY rr.id""",
            (run_id,),
        ).fetchall()

    return jsonify({
        "run": fmt_job(run_p_raw),
        "eval": fmt_job(eval_p_raw),
        "results": [dict(r) for r in rows],
    })


@bp.get("/<int:run_id>")
def get_run(project_id: int, run_id: int):
    with get_db() as conn:
        run = conn.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
        if not run:
            return jsonify({"error": "Not found"}), 404
        results = conn.execute(
            """SELECT rr.*, e.answer_correctness, e.context_relevance,
                      e.faithfulness, e.answer_relevance, e.evaluator_model
               FROM run_results rr
               LEFT JOIN evaluations e ON e.result_id = rr.id
               WHERE rr.run_id = ? ORDER BY rr.id""",
            (run_id,),
        ).fetchall()

    def _parse_json_field(val):
        if isinstance(val, str):
            try:
                return json.loads(val)
            except Exception:
                return []
        return val or []

    def _parse_raw_response(val):
        if isinstance(val, str):
            try:
                return json.loads(val)
            except Exception:
                return val
        return val

    items = []
    for r in results:
        it = dict(r)
        it["retrieved_contexts"] = _parse_json_field(it.get("retrieved_contexts"))
        it["retrieval_scores"] = _parse_json_field(it.get("retrieval_scores"))
        it["raw_response"] = _parse_raw_response(it.get("raw_response"))
        items.append(it)

    return jsonify({"run": dict(run), "results": items})


@bp.put("/<int:run_id>/selection")
def update_run_selection(project_id: int, run_id: int):
    data = request.json or {}
    selected = data.get("selected")
    if selected is None:
        return jsonify({"error": "selected is required"}), 400

    selected_int = 1 if bool(selected) else 0
    result_ids = data.get("result_ids") or []

    with get_db() as conn:
        run = conn.execute(
            "SELECT id FROM runs WHERE id = ? AND project_id = ?",
            (run_id, project_id),
        ).fetchone()
        if not run:
            return jsonify({"error": "Run not found"}), 404

        if result_ids:
            ids = [int(x) for x in result_ids]
            placeholders = ",".join(["?"] * len(ids))
            params = [selected_int, run_id, *ids]
            cur = conn.execute(
                f"""UPDATE run_results
                   SET is_selected = ?
                   WHERE run_id = ? AND id IN ({placeholders})""",
                params,
            )
            updated = cur.rowcount
        else:
            cur = conn.execute(
                "UPDATE run_results SET is_selected = ? WHERE run_id = ?",
                (selected_int, run_id),
            )
            updated = cur.rowcount

    return jsonify({"ok": True, "updated": updated})


@bp.post("/<int:run_id>/selection/select-unprocessed")
def select_unprocessed(project_id: int, run_id: int):
    with get_db() as conn:
        run = conn.execute(
            "SELECT id FROM runs WHERE id = ? AND project_id = ?",
            (run_id, project_id),
        ).fetchone()
        if not run:
            return jsonify({"error": "Run not found"}), 404

        cur = conn.execute(
            """UPDATE run_results
               SET is_selected = 1
               WHERE run_id = ? AND status = 'pending'""",
            (run_id,),
        )
        updated = cur.rowcount

    return jsonify({"ok": True, "updated": updated})


@bp.delete("/<int:run_id>/results/<int:result_id>")
def delete_result(project_id: int, run_id: int, result_id: int):
    with get_db() as conn:
        run = conn.execute(
            "SELECT id FROM runs WHERE id = ? AND project_id = ?",
            (run_id, project_id),
        ).fetchone()
        if not run:
            return jsonify({"error": "Run not found"}), 404

        conn.execute("DELETE FROM evaluations WHERE result_id = ?", (result_id,))
        cur = conn.execute(
            "DELETE FROM run_results WHERE id = ? AND run_id = ?",
            (result_id, run_id),
        )
        
        if cur.rowcount == 0:
            return jsonify({"error": "Result not found"}), 404
            
    return jsonify({"ok": True})


@bp.delete("/<int:run_id>/results/<int:result_id>/answer")
def clear_generated_answer(project_id: int, run_id: int, result_id: int):
    with get_db() as conn:
        run = conn.execute(
            "SELECT id FROM runs WHERE id = ? AND project_id = ?",
            (run_id, project_id),
        ).fetchone()
        if not run:
            return jsonify({"error": "Run not found"}), 404

        conn.execute("DELETE FROM evaluations WHERE result_id = ?", (result_id,))
        cur = conn.execute(
            """UPDATE run_results 
               SET status = 'pending', 
                   generated_answer = NULL, 
                   raw_response = NULL, 
                   retrieved_contexts = NULL, 
                   retrieval_scores = NULL, 
                   latency_sec = NULL
               WHERE id = ? AND run_id = ?""",
            (result_id, run_id),
        )
        
        if cur.rowcount == 0:
            return jsonify({"error": "Result not found"}), 404

    return jsonify({"ok": True})


@bp.delete("/<int:run_id>/results/<int:result_id>/evaluation")
def clear_evaluation(project_id: int, run_id: int, result_id: int):
    with get_db() as conn:
        run = conn.execute(
            "SELECT id FROM runs WHERE id = ? AND project_id = ?",
            (run_id, project_id),
        ).fetchone()
        if not run:
            return jsonify({"error": "Run not found"}), 404

        cur = conn.execute("DELETE FROM evaluations WHERE result_id = ?", (result_id,))
        
        if cur.rowcount == 0:
            return jsonify({"error": "Evaluation not found or already deleted"}), 404

    return jsonify({"ok": True})


@bp.post("/<int:run_id>/questions/sync")
def sync_run_questions(project_id: int, run_id: int):
    """Sync run questions with current project golden dataset."""
    data = request.json or {}
    remove_orphans = bool(data.get("remove_orphans", False))

    with get_db() as conn:
        run = conn.execute(
            "SELECT id FROM runs WHERE id = ? AND project_id = ?",
            (run_id, project_id),
        ).fetchone()
        if not run:
            return jsonify({"error": "Run not found"}), 404

        add_cur = conn.execute(
            """INSERT INTO run_results (run_id, golden_item_id, is_selected, category, query, expected_answer)
               SELECT ?, gi.id, 1, gi.category, gi.query, gi.expected_answer
               FROM golden_items gi
               WHERE gi.project_id = ?
                 AND gi.id NOT IN (
                   SELECT rr.golden_item_id FROM run_results rr WHERE rr.run_id = ?
                 )""",
            (run_id, project_id, run_id),
        )
        added = add_cur.rowcount

        orphan_count = conn.execute(
            """SELECT COUNT(*) AS c
               FROM run_results rr
               WHERE rr.run_id = ?
                 AND (
                   rr.golden_item_id IS NULL OR
                   NOT EXISTS (
                     SELECT 1 FROM golden_items gi
                     WHERE gi.id = rr.golden_item_id AND gi.project_id = ?
                   )
                 )""",
            (run_id, project_id),
        ).fetchone()["c"]

        removed = 0
        if remove_orphans and orphan_count > 0:
            del_cur = conn.execute(
                """DELETE FROM run_results
                   WHERE run_id = ?
                     AND (
                       golden_item_id IS NULL OR
                       NOT EXISTS (
                         SELECT 1 FROM golden_items gi
                         WHERE gi.id = run_results.golden_item_id AND gi.project_id = ?
                       )
                     )""",
                (run_id, project_id),
            )
            removed = del_cur.rowcount
            orphan_count = max(0, orphan_count - removed)

    return jsonify({
        "ok": True,
        "added": added,
        "removed": removed,
        "orphans_count": orphan_count,
    })


@bp.put("/<int:run_id>/questions")
def set_run_questions(project_id: int, run_id: int):
    """Replace the run questions with the provided golden item IDs."""
    data = request.json or {}
    question_ids = data.get("question_ids")

    if not isinstance(question_ids, list):
        return jsonify({"error": "question_ids must be a list of integer IDs"}), 400

    try:
        normalized_ids = [int(x) for x in question_ids]
    except (TypeError, ValueError):
        return jsonify({"error": "question_ids must be a list of integer IDs"}), 400

    if any(x <= 0 for x in normalized_ids):
        return jsonify({"error": "question_ids must contain only positive IDs"}), 400

    # Deduplicate while preserving order.
    seen = set()
    normalized_ids = [x for x in normalized_ids if not (x in seen or seen.add(x))]

    with get_db() as conn:
        run = conn.execute(
            "SELECT id FROM runs WHERE id = ? AND project_id = ?",
            (run_id, project_id),
        ).fetchone()
        if not run:
            return jsonify({"error": "Run not found"}), 404

        if normalized_ids:
            placeholders = ",".join("?" for _ in normalized_ids)
            valid_rows = conn.execute(
                f"SELECT id FROM golden_items WHERE project_id = ? AND id IN ({placeholders})",
                (project_id, *normalized_ids),
            ).fetchall()
            valid_ids = {row["id"] for row in valid_rows}
            invalid = [qid for qid in normalized_ids if qid not in valid_ids]
            if invalid:
                return jsonify({"error": f"Invalid golden item IDs: {invalid}"}), 400

            to_remove = conn.execute(
                f"""SELECT id FROM run_results
                    WHERE run_id = ? AND golden_item_id NOT IN ({placeholders})""",
                (run_id, *normalized_ids),
            ).fetchall()
        else:
            to_remove = conn.execute(
                "SELECT id FROM run_results WHERE run_id = ?",
                (run_id,),
            ).fetchall()

        if to_remove:
            result_ids = [row["id"] for row in to_remove]
            placeholders = ",".join("?" for _ in result_ids)
            conn.execute(
                f"DELETE FROM evaluations WHERE result_id IN ({placeholders})",
                result_ids,
            )
            conn.execute(
                f"DELETE FROM run_results WHERE id IN ({placeholders})",
                result_ids,
            )

        if normalized_ids:
            placeholders = ",".join("?" for _ in normalized_ids)
            conn.execute(
                f"""INSERT INTO run_results
                    (run_id, golden_item_id, is_selected, category, query, expected_answer)
                    SELECT ?, gi.id, 1, gi.category, gi.query, gi.expected_answer
                    FROM golden_items gi
                    WHERE gi.project_id = ?
                      AND gi.id IN ({placeholders})
                      AND gi.id NOT IN (
                          SELECT rr.golden_item_id FROM run_results rr WHERE rr.run_id = ?
                      )""",
                (run_id, project_id, *normalized_ids, run_id),
            )

        conn.execute(
            "UPDATE run_results SET is_selected = 1 WHERE run_id = ?",
            (run_id,),
        )

    return jsonify({"ok": True})

@bp.get("/<int:run_id>/summary")
def get_run_summary(project_id: int, run_id: int):
    with get_db() as conn:
        stats = conn.execute(
            """SELECT 
                COUNT(*) as total_count,
                SUM(CASE WHEN status='success' THEN 1 ELSE 0 END) as success_count,
                SUM(CASE WHEN status='error' THEN 1 ELSE 0 END) as error_count,
                SUM(CASE WHEN status='pending' THEN 1 ELSE 0 END) as pending_count
               FROM run_results WHERE run_id = ?""",
            (run_id,)
        ).fetchone()
        
        evals = conn.execute(
            """SELECT 
                COUNT(*) as evaluated_count,
                AVG(answer_correctness) as avg_correctness,
                AVG(context_relevance) as avg_relevance,
                AVG(faithfulness) as avg_faithfulness,
                AVG(answer_relevance) as avg_answer_relevance,
                AVG(latency_sec) as avg_latency
               FROM evaluations e
               JOIN run_results rr ON e.result_id = rr.id
               WHERE rr.run_id = ? AND rr.status = 'success'""",
            (run_id,)
        ).fetchone()
        
    res = dict(stats) if stats else {}
    if evals:
        res.update(dict(evals))
    return jsonify(res)


@bp.delete("/<int:run_id>")
def delete_run(project_id: int, run_id: int):
    with get_db() as conn:
        conn.execute("DELETE FROM runs WHERE id = ? AND project_id = ?", (run_id, project_id))
    return jsonify({"ok": True})


@bp.get("/<int:run_id>/export-data")
def export_run(project_id: int, run_id: int):
    with_eval = request.args.get('with_eval', type=int, default=0)
    data = export_run_json(run_id, include_evaluations=bool(with_eval))
    return jsonify(data)

--- END OF FILE: app/routes/runs.py ---
----------------------------------------

--- START OF FILE: app/routes/utils.py ---

from flask import Blueprint, request, jsonify
from app.services.runner import _query_rag
import asyncio

bp = Blueprint('utils', __name__, url_prefix='/api/utils')

@bp.route('/test-rag', methods=['POST'])
def test_rag_endpoint():
    """Testa la connettività a un endpoint RAG generico (senza progetto)."""
    data = request.get_json(silent=True) or {}
    endpoint = (data.get('endpoint') or '').strip()
    if not endpoint:
        return jsonify({"ok": False, "error": "Nessun endpoint fornito"}), 400

    try:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        answer, _, latency, _ = loop.run_until_complete(
            _query_rag(endpoint, "ping", timeout=8)
        )
        loop.close()

        if answer.startswith("ERROR"):
            return jsonify({
                "ok": False,
                "endpoint": endpoint,
                "error": answer
            })

        return jsonify({
            "ok": True,
            "endpoint": endpoint,
            "status": "online",
            "latency_ms": round(latency * 1000, 1)
        })
    except Exception as e:
        return jsonify({
            "ok": False,
            "endpoint": endpoint,
            "error": f"Connessione fallita: {str(e)}"
        })

--- END OF FILE: app/routes/utils.py ---
----------------------------------------

--- START OF FILE: app/static/js/views/compare.js ---

// app/static/js/views/compare.js

async function renderCompareTab(pid) {
  const view = document.getElementById('tab-compare');
  view.innerHTML = `
    <div class="compare-container">
      <div class="compare-sidebar">
        <h3>Seleziona Run da Confrontare</h3>
        <p class="compare-hint">Solo run con valutazione completata. Min. 2.</p>
        <div id="compare-run-list" class="compare-run-list">
          <div class="spinner"></div>
        </div>
        <button class="btn btn-primary" id="compare-generate-btn"
                onclick="generateCompareReport(${pid})" disabled>
          Genera Report
        </button>
        <button class="btn btn-secondary" id="compare-export-btn"
                onclick="exportCompareData(${pid})">
          Export Data
        </button>

        <button class="btn btn-secondary" onclick="exportCompareMetrics(${pid})">
          Export Metrics (JSON/CSV)
        </button>

        <button class="btn btn-secondary" id="compare-pdf-btn"
                onclick="downloadComparePdf()" disabled>
          Scarica PDF
        </button>
        <button class="btn btn-secondary" id="compare-html-btn"
                onclick="downloadCompareHtml()" disabled>
          Scarica HTML
        </button>
      </div>
      <div class="compare-report-area" id="compare-report-area">
        <div class="compare-placeholder">
          <p>Seleziona almeno 2 run e clicca "Genera Report"</p>
        </div>
      </div>
    </div>
  `;
  await refreshComparableRuns(pid);
}

async function refreshComparableRuns(pid) {
  const res = await fetch(`/api/projects/${pid}/compare/runs`);
  const runs = await res.json();
  const list = document.getElementById('compare-run-list');

  if (!runs.length) {
    list.innerHTML = '<p class="empty-state">Nessuna run con valutazione completata.</p>';
    return;
  }

  list.innerHTML = runs.map(r => `
    <label class="compare-run-item">
      <input type="checkbox" class="compare-run-checkbox" value="${r.id}"
             onchange="updateCompareButton()">
      <div class="compare-run-info">
        <span class="compare-run-name">${esc(r.name)}</span>
        <span class="compare-run-meta">${esc(r.rag_model || '—')} · ${r.eval_count} eval</span>
        <span class="compare-run-date">${new Date(r.created_at).toLocaleDateString('it-IT')}</span>
      </div>
    </label>
  `).join('');
}

function updateCompareButton() {
  const checked = document.querySelectorAll('.compare-run-checkbox:checked').length;
  const btn = document.getElementById('compare-generate-btn');
  btn.disabled = checked < 2;
  btn.textContent = checked >= 2 ? `Genera Report (${checked} run)` : 'Genera Report';
}

async function generateCompareReport(pid) {
  const checkedBoxes = document.querySelectorAll('.compare-run-checkbox:checked');
  const run_ids = Array.from(checkedBoxes).map(cb => parseInt(cb.value));

  const area = document.getElementById('compare-report-area');
  area.innerHTML = '<div class="spinner" style="margin:4rem auto"></div>';

  const btn = document.getElementById('compare-generate-btn');
  btn.disabled = true;
  btn.textContent = 'Generazione...';

  const pdfBtn = document.getElementById('compare-pdf-btn');
  if (pdfBtn) pdfBtn.disabled = true;

  const htmlBtn = document.getElementById('compare-html-btn');
  if (htmlBtn) htmlBtn.disabled = true;

  try {
    const res = await fetch(`/api/projects/${pid}/compare/report`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ run_ids })
    });

    if (!res.ok) {
      const err = await res.json();
      toast(err.error || 'Errore nella generazione del report', 'error');
      area.innerHTML = '<div class="compare-placeholder"><p>Errore nella generazione.</p></div>';
      return;
    }

    const html = await res.text();

    // iframe con allow-scripts: obbligatorio per Chart.js CDN. Vedere Nota 4.
    // allow-modals: obbligatorio per usare window.print() all'interno dell'iframe
    const iframe = document.createElement('iframe');
    iframe.id = 'compare-report-iframe';
    iframe.className = 'compare-iframe';
    iframe.sandbox = 'allow-scripts allow-same-origin allow-modals allow-downloads';
    area.innerHTML = '';
    area.appendChild(iframe);

    iframe.contentDocument.open();
    iframe.contentDocument.write(html);
    iframe.contentDocument.close();

    // Chart.js è sincrono ma i canvas vengono disegnati dopo onload.
    // Delay 600ms necessario per auto-resize corretto. Vedere Nota 5.
    iframe.addEventListener('load', () => {
      if (pdfBtn) pdfBtn.disabled = false;
      if (htmlBtn) htmlBtn.disabled = false;
      setTimeout(() => {
        try {
          const h = iframe.contentDocument.body.scrollHeight;
          if (h > 100) iframe.style.height = h + 'px';
        } catch (e) { }
      }, 600);
    });

  } finally {
    updateCompareButton();
  }
}

async function exportCompareData(pid) {
  const checkedBoxes = document.querySelectorAll('.compare-run-checkbox:checked');
  const run_ids = Array.from(checkedBoxes).map(cb => parseInt(cb.value));

  if (run_ids.length === 0) {
    toast('Seleziona almeno una run per esportare i dati', 'warning');
    return;
  }

  const exportBtn = document.getElementById('compare-export-btn');
  const originalText = exportBtn.textContent;
  exportBtn.disabled = true;
  exportBtn.textContent = 'Download...';

  try {
    const res = await fetch(`/api/projects/${pid}/compare/export-data`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ run_ids })
    });

    if (!res.ok) {
      const err = await res.json();
      toast(err.error || 'Errore nell\'esportazione', 'error');
      return;
    }

    const data = await res.json();
    const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `rag_compare_export_${Date.now()}.json`;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
    toast('Dati esportati con successo', 'success');
  } catch (e) {
    toast('Errore di rete durante l\'esportazione', 'error');
  } finally {
    exportBtn.disabled = false;
    exportBtn.textContent = originalText;
  }
}

async function exportCompareMetrics(pid) {
  const checkedBoxes = document.querySelectorAll('.compare-run-checkbox:checked');
  const run_ids = Array.from(checkedBoxes).map(cb => parseInt(cb.value));
  if (run_ids.length === 0) {
    toast('Seleziona almeno una run', 'warning');
    return;
  }

  // Scegli formato: json o csv
  const fmt = confirm("Vuoi esportare in CSV? (OK = CSV, Cancel = JSON)") ? 'csv' : 'json';
  const res = await fetch(`/api/projects/${pid}/compare/export-metrics`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ run_ids, format: fmt })
  });

  if (!res.ok) {
    toast('Errore export', 'error');
    return;
  }

  const blob = await res.blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = fmt === 'csv' ? `compare_metrics_${Date.now()}.csv` : `compare_metrics_${Date.now()}.json`;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  URL.revokeObjectURL(url);
  toast('Export completato', 'success');
}

function downloadComparePdf() {
  const iframe = document.getElementById('compare-report-iframe');
  if (iframe && iframe.contentWindow) {
    iframe.contentWindow.focus();
    iframe.contentWindow.print();
  } else {
    toast('Genera prima il report per scaricare il PDF', 'warning');
  }
}

function downloadCompareHtml() {
  const iframe = document.getElementById('compare-report-iframe');
  if (iframe && iframe.contentDocument) {
    const htmlContent = "<!DOCTYPE html>\n" + iframe.contentDocument.documentElement.outerHTML;
    const blob = new Blob([htmlContent], { type: 'text/html' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `rag_compare_report_${Date.now()}.html`;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
  } else {
    toast("Genera prima il report per scaricare l'HTML", 'warning');
  }
}



--- END OF FILE: app/static/js/views/compare.js ---
----------------------------------------

--- START OF FILE: app/static/js/views/dataset.js ---

/* Dataset tab: documents, question generation, golden items CRUD */

let _currentPid = null;
let _genPollHandle = null;

async function renderDatasetTab(pid) {
  _currentPid = pid;
  const tab = document.getElementById("tab-dataset");

  tab.innerHTML = `
    <div class="section-gap">
      <div class="card">
        <div class="panel-header">
          <span class="panel-title">Knowledge Base Documents</span>
          <label class="btn-secondary btn-sm" style="cursor:pointer">
            ＋ Upload
            <input id="doc-upload-input" type="file" accept=".md,.txt,.pdf" style="display:none" onchange="uploadDocument(${pid})" />
          </label>
        </div>
        <div id="doc-list"><div class="empty-state">No documents uploaded</div></div>
      </div>
    </div>

    <div class="section-gap">
      <div class="card">
        <div class="panel-header">
          <span class="panel-title">Auto-generate Questions</span>
        </div>
        <div class="btn-row" style="margin-bottom:12px">
          <select id="gen-doc-select" class="form-control" style="max-width:200px">
            <option value="">All documents</option>
          </select>
          <select id="gen-category" class="form-control" style="max-width:180px" onchange="updateCatDesc()"></select>
          <button class="btn-secondary" onclick="openManageCategoriesModal()" title="Gestisci Categorie" style="padding: 0 16px; font-size: 13px; height: 32px; display: flex; align-items: center; gap: 6px;">
            ${getIconSettings(15)} Categorie
          </button>
          <input id="gen-n" type="number" class="form-control" style="max-width:65px" value="5" min="1" max="20" />
          <button class="btn-primary" onclick="startGeneration(${pid})" style="padding: 0 18px; font-size: 13px; height: 32px; display: flex; align-items: center;">Generate</button>
        </div>
        <div id="gen-cat-desc" class="text-muted small" style="margin-bottom:8px"></div>
        <div id="gen-status" class="text-muted"></div>
      </div>
    </div>

    <div class="section-gap">
      <div class="card">
        <div class="panel-header">
          <span class="panel-title">Golden Dataset</span>
          <div class="btn-row">
            <span id="dataset-count" class="text-muted"></span>
            <button class="btn-secondary btn-sm" onclick="openAddItemModal(${pid})">＋ Add item</button>
            <label class="btn-secondary btn-sm" style="cursor:pointer; margin-bottom:0">
              Import JSON
              <input id="dataset-import-input" type="file" accept=".json" style="display:none" onchange="importDatasetJson(${pid})" />
            </label>
            <button class="btn-secondary btn-sm" onclick="exportDataset(${pid})">Export JSON</button>
          </div>
        </div>
        <div id="dataset-table-wrap"></div>
      </div>
    </div>
  `;

  await refreshDocList(pid);
  await refreshCategoryList();
  await refreshDatasetTable(pid);
}

let _categories = [];
async function refreshCategoryList() {
  _categories = await API.getCategories();
  const sel = document.getElementById("gen-category");
  if (sel) {
    sel.innerHTML = _categories.map(c => `<option value="${c.name}">${esc(c.name)}</option>`).join("");
    updateCatDesc();
  }
}

function updateCatDesc() {
  const sel = document.getElementById("gen-category");
  const descEl = document.getElementById("gen-cat-desc");
  if (!sel || !descEl) return;
  const cat = _categories.find(c => c.name === sel.value);
  descEl.textContent = cat ? cat.description : "";
}

async function refreshDocList(pid) {
  const docs = await API.listDocs(pid);
  const sel = document.getElementById("gen-doc-select");
  if (sel) {
    sel.innerHTML = '<option value="">All documents</option>' +
      docs.map(d => `<option value="${d.id}">${esc(d.filename)}</option>`).join("");
  }
  const list = document.getElementById("doc-list");
  if (!list) return;
  if (!docs.length) {
    list.innerHTML = '<div class="empty-state">No documents uploaded yet</div>';
    return;
  }
  list.innerHTML = `<table class="data-table">
    <thead><tr><th>Filename</th><th>Uploaded</th><th></th></tr></thead>
    <tbody>
      ${docs.map(d => `
        <tr>
          <td class="text-mono">${esc(d.filename)}</td>
          <td class="text-muted">${d.created_at.slice(0, 10)}</td>
          <td><button class="btn-danger btn-sm" onclick="deleteDocument(${pid}, ${d.id})">Remove</button></td>
        </tr>`).join("")}
    </tbody>
  </table>`;
}

async function uploadDocument(pid) {
  const input = document.getElementById("doc-upload-input");
  if (!input.files.length) return;
  const form = new FormData();
  form.append("file", input.files[0]);
  try {
    await API.uploadDoc(pid, form);
    toast("Document uploaded", "success");
    await refreshDocList(pid);
  } catch (e) { toast(e.message, "error"); }
  input.value = "";
}

async function deleteDocument(pid, did) {
  if (!confirm("Remove this document?")) return;
  await API.deleteDoc(pid, did);
  toast("Removed", "info");
  await refreshDocList(pid);
}

async function startGeneration(pid) {
  if (_genPollHandle) _genPollHandle.stop();
  const docId = document.getElementById("gen-doc-select")?.value || null;
  const n = parseInt(document.getElementById("gen-n")?.value || "5");
  const categoryName = document.getElementById("gen-category")?.value || "standard";
  const statusEl = document.getElementById("gen-status");
  statusEl.innerHTML = '<span class="spinner"></span> Generating…';

  try {
    const res = await API.generateQs(pid, {
      doc_id: docId || undefined,
      n_questions: n,
      category_name: categoryName
    });
    const jobKey = res.job_key;
    if (!jobKey) {
      throw new Error("Missing job key from generation response");
    }

    statusEl.innerHTML = `
      <span class="spinner"></span> Generating… 
      <button class="btn-danger btn-sm" style="margin-left:10px" onclick="cancelGeneration(${pid}, '${jobKey}')">Stop</button>
    `;

    let attempts = 0;
    const maxAttempts = 120; // ~3 minutes at 1.5s interval
    _genPollHandle = poll(async () => {
      attempts += 1;
      try {
        const s = await API.genStatus(pid, jobKey);
        if (s.status === "done") {
          statusEl.textContent = `✓ Added ${s.added} questions`;
          toast(`Generated ${s.added} questions`, "success");
          await refreshDatasetTable(pid);
          return true;
        }
        if (s.status === "error") {
          const msg = s.error || "Generation failed";
          statusEl.textContent = "Error: " + msg;
          toast(msg, "error");
          return true;
        }
        if (s.status === "unknown") {
          statusEl.textContent = "Error: generation job not found";
          toast("Generation job not found - it may have been cleaned up", "error");
          return true;
        }
        if (attempts >= maxAttempts) {
          statusEl.textContent = "Error: generation timeout";
          toast("Generation timeout. Check model connectivity and try again.", "error");
          return true;
        }
        return false;
      } catch (e) {
        const msg = e?.message || "Unable to fetch generation status";
        statusEl.textContent = "Error: " + msg;
        toast(msg, "error");
        return true;
      }
    }, 1500);
  } catch (e) {
    const msg = e?.message || "Failed to start generation";
    statusEl.textContent = "Error: " + msg;
    toast(msg, "error");
  }
}

async function refreshDatasetTable(pid) {
  const items = await API.listItems(pid);
  const wrap = document.getElementById("dataset-table-wrap");
  const countEl = document.getElementById("dataset-count");
  if (countEl) countEl.textContent = `${items.length} items`;
  if (!wrap) return;

  if (!items.length) {
    wrap.innerHTML = '<div class="empty-state">No items yet. Upload documents and generate questions, or add manually.</div>';
    return;
  }

  wrap.innerHTML = `<table class="data-table">
    <thead>
      <tr><th>Query</th><th>Expected answer</th><th>Source</th><th>Cat.</th><th></th></tr>
    </thead>
    <tbody>
      ${items.map(item => `
        <tr id="item-row-${item.id}">
          <td class="col-query"><span class="truncate" style="max-width:280px">${esc(item.query)}</span></td>
          <td class="col-answer"><span class="truncate" style="max-width:220px">${esc(item.expected_answer)}</span></td>
          <td><span class="chip">${esc(item.source_file || "—")}</span></td>
          <td><span class="chip">${esc(item.category)}</span></td>
          <td>
            <div class="btn-row">
              <button class="btn-secondary btn-sm" onclick="openEditItemModal(${pid}, ${item.id})">Edit</button>
              <button class="btn-danger btn-sm" onclick="deleteItem(${pid}, ${item.id})">✕</button>
            </div>
          </td>
        </tr>`).join("")}
    </tbody>
  </table>`;
}

function _itemModalHtml(title, item = {}) {
  // Use current categories for the dropdown
  const catOptions = _categories.map(c =>
    `<option value="${c.name}" ${item.category === c.name ? "selected" : ""}>${c.name}</option>`
  ).join("");

  return `
    <div class="modal-title">${title}</div>
    <div class="form-group">
      <label>QUERY</label>
      <textarea id="mi-query" class="form-control" rows="3">${esc(item.query || "")}</textarea>
    </div>
    <div class="form-group">
      <label>EXPECTED ANSWER</label>
      <textarea id="mi-answer" class="form-control" rows="4">${esc(item.expected_answer || "")}</textarea>
    </div>
    <div class="form-group">
      <label>SOURCE FILE</label>
      <input id="mi-source" class="form-control" value="${esc(item.source_file || "")}" />
    </div>
    <div class="form-group">
      <label>CATEGORY</label>
      <select id="mi-category" class="form-control">
        ${catOptions}
      </select>
    </div>
  `;
}

function openAddItemModal(pid) {
  openModal(_itemModalHtml("Add Item") + `
    <div class="btn-row">
      <button class="btn-primary" onclick="submitAddItem(${pid})">Add</button>
      <button class="btn-secondary" onclick="closeModal()">Cancel</button>
    </div>`);
}

async function submitAddItem(pid) {
  const query = document.getElementById("mi-query").value.trim();
  const expected_answer = document.getElementById("mi-answer").value.trim();
  if (!query || !expected_answer) { toast("Query and answer required", "error"); return; }
  try {
    await API.createItem(pid, {
      query, expected_answer,
      source_file: document.getElementById("mi-source").value.trim(),
      category: document.getElementById("mi-category").value,
    });
    closeModal();
    toast("Item added", "success");
    await refreshDatasetTable(pid);
  } catch (e) { toast(e.message, "error"); }
}

// --- Categories management ---

function openManageCategoriesModal() {
  const listHtml = _categories.map(c => `
    <div style="border-bottom: 1px solid var(--bg-3); padding: 10px 0; display: flex; justify-content: space-between; align-items: center;">
      <div style="flex: 1">
        <div style="font-weight: bold">${esc(c.name)} ${c.is_builtin ? '<span class="chip">Built-in</span>' : ''}</div>
        <div class="text-muted small">${esc(c.description)}</div>
      </div>
      <div class="btn-row">
        ${!c.is_builtin ? `
          <button class="btn-secondary btn-sm" onclick="openEditCategoryModal('${c.name}')">Edit</button>
          <button class="btn-danger btn-sm" onclick="handleDeleteCategory('${c.name}')">Delete</button>
        ` : ''}
      </div>
    </div>
  `).join("");

  openModal(`
    <div class="modal-title">Gestione Categorie</div>
    <div style="max-height: 300px; overflow-y: auto; margin-bottom: 20px;">
      ${listHtml || '<div class="empty-state">Nessuna categoria personalizzata</div>'}
    </div>
    <hr class="divider" />
    <div class="modal-title" style="font-size: 1.1em; margin-top: 10px;">Nuova Categoria</div>
    <div class="form-group">
      <label>NAME (No spaces)</label>
      <input id="cat-name" class="form-control" placeholder="es. deep_analysis" />
    </div>
    <div class="form-group">
      <label>DESCRIPTION</label>
      <input id="cat-desc" class="form-control" placeholder="Breve descrizione..." />
    </div>
    <div class="form-group">
      <label>LLM PROMPT</label>
      <textarea id="cat-prompt" class="form-control" rows="3" placeholder="Istruzioni per l'LLM..."></textarea>
    </div>
    <div class="btn-row">
      <button class="btn-primary" onclick="submitCreateCategory()">Create</button>
      <button class="btn-secondary" onclick="closeModal()">Close</button>
    </div>
  `);
}

async function submitCreateCategory() {
  const name = document.getElementById("cat-name").value.trim();
  const description = document.getElementById("cat-desc").value.trim();
  const prompt_template = document.getElementById("cat-prompt").value.trim();
  if (!name || !prompt_template) { toast("Name and prompt required", "error"); return; }
  try {
    await API.createCategory({ name, description, prompt_template });
    toast("Category created", "success");
    await refreshCategoryList();
    openManageCategoriesModal(); // Reopen to show list
  } catch (e) { toast(e.message, "error"); }
}

function openEditCategoryModal(name) {
  const cat = _categories.find(c => c.name === name);
  if (!cat) return;
  openModal(`
    <div class="modal-title">Modifica Categoria: ${esc(name)}</div>
    <div class="form-group">
      <label>DESCRIPTION</label>
      <input id="cat-edit-desc" class="form-control" value="${esc(cat.description)}" />
    </div>
    <div class="form-group">
      <label>LLM PROMPT</label>
      <textarea id="cat-edit-prompt" class="form-control" rows="5">${esc(cat.prompt_template)}</textarea>
    </div>
    <div class="btn-row">
      <button class="btn-primary" onclick="submitUpdateCategory('${name}')">Update</button>
      <button class="btn-secondary" onclick="openManageCategoriesModal()">Back</button>
    </div>
  `);
}

async function submitUpdateCategory(name) {
  const description = document.getElementById("cat-edit-desc").value.trim();
  const prompt_template = document.getElementById("cat-edit-prompt").value.trim();
  try {
    await API.updateCategory(name, { description, prompt_template });
    toast("Category updated", "success");
    await refreshCategoryList();
    openManageCategoriesModal();
  } catch (e) { toast(e.message, "error"); }
}

async function handleDeleteCategory(name) {
  if (!confirm(`Sei sicuro di voler eliminare la categoria "${name}"?`)) return;
  try {
    await API.deleteCategory(name);
    toast("Category deleted", "info");
    await refreshCategoryList();
    openManageCategoriesModal();
  } catch (e) { toast(e.message, "error"); }
}

async function openEditItemModal(pid, iid) {
  const items = await API.listItems(pid);
  const item = items.find(i => i.id === iid);
  if (!item) return;
  openModal(_itemModalHtml("Edit Item", item) + `
    <div class="btn-row">
      <button class="btn-primary" onclick="submitEditItem(${pid}, ${iid})">Save</button>
      <button class="btn-secondary" onclick="closeModal()">Cancel</button>
    </div>`);
}

async function submitEditItem(pid, iid) {
  try {
    await API.updateItem(pid, iid, {
      query: document.getElementById("mi-query").value.trim(),
      expected_answer: document.getElementById("mi-answer").value.trim(),
      source_file: document.getElementById("mi-source").value.trim(),
      category: document.getElementById("mi-category").value,
    });
    closeModal();
    toast("Saved", "success");
    await refreshDatasetTable(pid);
  } catch (e) { toast(e.message, "error"); }
}

async function deleteItem(pid, iid) {
  if (!confirm("Delete this item?")) return;
  await API.deleteItem(pid, iid);
  toast("Deleted", "info");
  await refreshDatasetTable(pid);
}

async function exportDataset(pid) {
  const data = await API.exportDataset(pid);
  downloadJson(data, `golden_dataset_project_${pid}.json`);
}

// Aggiungi questa funzione alla fine del file:
async function cancelGeneration(pid, jobKey) {
  try {
    await fetch(`/api/projects/${pid}/dataset/generate/cancel/${jobKey}`, { method: 'POST' });
    toast("Cancellation requested. Finishing current document...", "info");
  } catch (e) {
    toast("Failed to cancel", "error");
  }
}

async function importDatasetJson(pid) {
  const input = document.getElementById("dataset-import-input");
  if (!input.files.length) return;
  const file = input.files[0];

  const reader = new FileReader();
  reader.onload = async (e) => {
    try {
      const data = JSON.parse(e.target.result);
      if (!Array.isArray(data)) {
        throw new Error("Invalid format: expected a JSON array of objects.");
      }

      openModal(`
        <div class="modal-title">Import Dataset</div>
        <p>Trovati ${data.length} elementi nel file JSON.</p>
        <p>Come vuoi procedere con l'importazione?</p>
        <div class="form-group">
            <label>
              <input type="radio" name="import-mode" value="append" checked> Aggiungi agli elementi esistenti
            </label>
        </div>
        <div class="form-group" style="margin-top:10px;">
            <label>
              <input type="radio" name="import-mode" value="replace"> Sovrascrivi (eliminerà tutti gli elementi attuali)
            </label>
        </div>
        <div class="btn-row" style="margin-top: 20px;">
          <button class="btn-primary" id="btn-do-import">Importa</button>
          <button class="btn-secondary" onclick="closeModal()">Annulla</button>
        </div>
      `);

      document.getElementById("btn-do-import").onclick = async () => {
        const btn = document.getElementById("btn-do-import");
        btn.disabled = true;
        btn.textContent = "Importazione...";
        const mode = document.querySelector('input[name="import-mode"]:checked').value;

        try {
          const res = await API.importDataset(pid, { items: data, mode });
          toast(`Importati ${res.imported} elementi`, "success");
          closeModal();
          await refreshDatasetTable(pid);
        } catch (err) {
          toast(err.message, "error");
          btn.disabled = false;
          btn.textContent = "Importa";
        }
      };
    } catch (err) {
      toast("Errore validazione JSON: " + err.message, "error");
    } finally {
      input.value = "";
    }
  };
  reader.readAsText(file);
}


--- END OF FILE: app/static/js/views/dataset.js ---
----------------------------------------

--- START OF FILE: app/static/js/views/runs.js ---

/* Runs tab: create/execute/evaluate runs, live progress, results */

function getIcon(status, type) {
  const icons = {
    success: `<span class="status-icon success" title="Success"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"><polyline points="20 6 9 17 4 12"></polyline></svg></span>`,
    pending: `<span class="status-icon pending" title="Pending"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" stroke-dasharray="4 4"><circle cx="12" cy="12" r="10"></circle></svg></span>`,
    error: `<span class="status-icon error" title="Error"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"><line x1="18" y1="6" x2="6" y2="18"></line><line x1="6" y1="6" x2="18" y2="18"></line></svg></span>`,
    running: `<span class="status-icon running" title="Running"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><line x1="12" y1="2" x2="12" y2="6"></line><line x1="12" y1="18" x2="12" y2="22"></line><line x1="4.93" y1="4.93" x2="7.76" y2="7.76"></line><line x1="16.24" y1="16.24" x2="19.07" y2="19.07"></line><line x1="2" y1="12" x2="6" y2="12"></line><line x1="18" y1="12" x2="22" y2="12"></line><line x1="4.93" y1="19.07" x2="7.76" y2="16.24"></line><line x1="16.24" y1="7.76" x2="19.07" y2="4.93"></line></svg></span>`
  };
  return icons[status] || icons.pending;
}

// Poll handles moved to polling section below — declared there to avoid hoisting confusion.
const _runViewState = new Map();

function _getRunViewState(rid) {
  if (!_runViewState.has(rid)) {
    _runViewState.set(rid, {
      filter: "all",
      categoryFilter: "all",
      sort: "default",
      results: [],
      hasEvals: false,
    });
  }
  return _runViewState.get(rid);
}

function _isSelectedResult(r) {
  return Number(r.is_selected || 0) === 1;
}

function _isProcessedResult(r) {
  return r.status !== "pending";
}

function _normalizeCategory(r) {
  const raw = (r.category || "").trim();
  return raw || "Uncategorized";
}

function _getCategoryOptions(results) {
  const cats = new Set(results.map(_normalizeCategory));
  return Array.from(cats).sort((a, b) => a.localeCompare(b));
}

function _getSelectedEvalState(results) {
  const selected = results.filter(_isSelectedResult);
  const selectedAnswered = selected.filter(r => r.status === "success");
  const evaluatedAnswered = selectedAnswered.filter(r => r.answer_correctness != null);
  const unevaluatedAnswered = selectedAnswered.filter(r => r.answer_correctness == null);
  return {
    selected,
    selectedAnswered,
    evaluatedAnswered,
    unevaluatedAnswered,
    hasMixedEvalSelection: evaluatedAnswered.length > 0 && unevaluatedAnswered.length > 0,
  };
}

function _visibleResultsForView(results, filter, sort, categoryFilter) {
  let rows = [...results];

  if (filter === "processed") {
    rows = rows.filter(_isProcessedResult);
  } else if (filter === "unprocessed") {
    rows = rows.filter(r => !_isProcessedResult(r));
  }

  if (categoryFilter && categoryFilter !== "all") {
    rows = rows.filter(r => _normalizeCategory(r) === categoryFilter);
  }

  if (sort === "processed_first") {
    rows.sort((a, b) => {
      const p = Number(_isProcessedResult(b)) - Number(_isProcessedResult(a));
      if (p !== 0) return p;
      return a.id - b.id;
    });
  } else if (sort === "unprocessed_first") {
    rows.sort((a, b) => {
      const p = Number(_isProcessedResult(a)) - Number(_isProcessedResult(b));
      if (p !== 0) return p;
      return a.id - b.id;
    });
  }

  return rows;
}

async function renderRunsTab(pid) {
  const tab = document.getElementById("tab-runs");
  tab.innerHTML = `
    <div class="section-gap">
      <div class="card">
        <div class="panel-header">
          <span class="panel-title">Test Runs</span>
          <button class="btn-primary btn-sm" onclick="openNewRunModal(${pid})">＋ New Run</button>
        </div>
        <div id="runs-list"><div class="empty-state">No runs yet</div></div>
      </div>
    </div>
    <div id="run-detail-wrap"></div>
  `;
  await refreshRunsList(pid);
  // Check for stale jobs from a previous session (crash / forced restart)
  _checkBootHealth(pid);
}

async function _checkBootHealth(pid) {
  try {
    const res = await fetch(`/api/projects/${pid}/runs/health-check`);
    const data = await res.json();
    const stale = data.stale_jobs || [];
    if (!stale.length) return;

    const jobRows = stale.map(j => `
      <tr>
        <td style="padding:4px 8px">${esc(j.run_name || `Run #${j.run_id}`)}</td>
        <td style="padding:4px 8px">${j.job_type === 'run_execution' ? '🔵 Ask' : '🟣 Evaluate'}</td>
        <td style="padding:4px 8px">${j.progress ?? 0}/${j.total ?? '?'}</td>
        <td style="padding:4px 8px" class="text-muted" style="font-size:11px">${(j.created_at || '').slice(0, 16)}</td>
      </tr>
    `).join('');

    openModal(`
      <div class="modal-title">⚠️ Jobs rimasti appesi</div>
      <p style="font-size:14px;margin-bottom:12px">
        Sono stati rilevati ${stale.length} job rimasti in esecuzione dall'ultima sessione
        (probabilmente per un riavvio o crash dell'applicazione).
      </p>
      <table style="width:100%;border-collapse:collapse;font-size:13px;margin-bottom:16px">
        <thead>
          <tr style="text-align:left;border-bottom:1px solid var(--border)">
            <th style="padding:4px 8px">Run</th>
            <th style="padding:4px 8px">Tipo</th>
            <th style="padding:4px 8px">Progresso</th>
            <th style="padding:4px 8px">Avviato</th>
          </tr>
        </thead>
        <tbody>${jobRows}</tbody>
      </table>
      <p style="font-size:13px;color:var(--text-muted);margin-bottom:16px">
        Puoi resettarli ora (li segna come errore e libera le run) oppure lasciarli e gestirli manualmente.
      </p>
      <div class="btn-row">
        <button class="btn-danger" onclick="_resetStaleJobs(${pid})">Reset automatico</button>
        <button class="btn-secondary" onclick="closeModal()">Lascia stare</button>
      </div>
    `);
  } catch (_) { /* non-fatal, health check silenzioso */ }
}

async function _resetStaleJobs(pid) {
  try {
    await fetch(`/api/projects/${pid}/runs/health-check/reset-stale`, { method: 'POST' });
    closeModal();
    toast('Job resettati. Le run coinvolte sono state marcate come errore.', 'info');
    await refreshRunsList(pid);
  } catch (e) {
    toast('Errore durante il reset', 'error');
  }
}

async function refreshRunsList(pid) {
  const runs = await API.listRuns(pid);
  const el = document.getElementById("runs-list");
  if (!el) return;
  if (!runs.length) {
    el.innerHTML = '<div class="empty-state">No runs yet. Create one to start testing.</div>';
    return;
  }

  el.innerHTML = `<table class="data-table">
    <thead>
      <tr>
        <th>Name</th><th>Model</th><th>Items</th><th>Evaluated</th>
        <th>Avg Score</th><th>Status</th><th>Created</th><th></th>
      </tr>
    </thead>
    <tbody>
      ${runs.map(r => {
    const avgScore = r.evaluated_count > 0 && r.avg_correctness != null
      ? Math.round(r.avg_correctness)
      : "—";
    const askBtnText = r.success_count > 0 ? "Re-Ask" : "Ask";
    const evalBtnText = r.evaluated_count > 0 ? "Re-Evaluate" : "Evaluate";
    return `<tr>
          <td><b>${esc(r.name)}</b></td>
          <td class="text-mono" style="font-size:11px">${esc(r.rag_model || "—")}</td>
          <td class="text-mono">${r.success_count || 0}/${r.total_items || 0}</td>
          <td class="text-mono">${r.evaluated_count || 0}/${r.success_count || 0}</td>
          <td class="text-mono">${avgScore}</td>
          <td>${statusBadge(r.status)}</td>
          <td class="text-muted">${r.created_at.slice(0, 10)}</td>
          <td>
            <div class="btn-row">
              <button class="btn-secondary btn-sm" onclick="openRunDetail(${pid}, ${r.id})">View</button>
              ${r.status !== "running" ? `<button class="btn-primary btn-sm" onclick="executeRun(${pid}, ${r.id})">${askBtnText}</button>` : ""}
              ${r.status === "completed" ? `<button class="btn-secondary btn-sm" onclick="startEvaluation(${pid}, ${r.id})">${evalBtnText}</button>` : ""}
              <button class="btn-danger btn-sm" onclick="deleteRun(${pid}, ${r.id})">✕</button>
            </div>
          </td>
        </tr>`;
  }).join("")}
    </tbody>
  </table>`;
}

function openNewRunModal(pid) {
  openModal(`
    <div class="modal-title">New Test Run</div>
    <div class="form-group">
      <label>RUN NAME</label>
      <input id="nr-name" class="form-control" placeholder="e.g. qwen3.5 baseline v1" />
    </div>
    <div class="form-group">
      <label>ENDPOINT OVERRIDE <span class="text-muted">(leave blank to use project endpoint)</span></label>
      <input id="nr-endpoint" class="form-control" placeholder="http://localhost:8080" />
    </div>
    <div class="form-group">
      <label>RAG MODEL</label>
      <input id="nr-rag-model" class="form-control" placeholder="qwen3.5:4b-q4_K_M" />
    </div>
    <div class="form-group">
      <label>EMBEDDING MODEL</label>
      <input id="nr-emb-model" class="form-control" placeholder="nomic-embed-text" />
    </div>
    <div class="form-group">
      <label>TOP-K</label>
      <input id="nr-top-k" type="number" class="form-control" value="8" min="1" max="50" />
    </div>
    <div class="btn-row">
      <button class="btn-primary" onclick="submitNewRun(${pid})">Create</button>
      <button class="btn-secondary" onclick="closeModal()">Cancel</button>
    </div>
  `);
  setTimeout(() => document.getElementById("nr-name")?.focus(), 50);
}

async function showQuestionSelectionModal(pid, options = {}) {
  const {
    title = "Select Questions",
    preSelectedIds = new Set(),
    onConfirm,
    showAutoSync = false,
    onAutoSync = null,
    goldenQuestions = null,
  } = options;

  try {
    const questions = Array.isArray(goldenQuestions)
      ? goldenQuestions
      : await API.listGoldenQuestions(pid);

    const normalizedPreselected = new Set(
      Array.from(preSelectedIds || []).map(id => Number(id)).filter(id => Number.isFinite(id))
    );

    const content = `
      <div class="modal-title">${esc(title)}</div>
      <div class="form-group" style="max-height: 60vh; overflow-y: auto;">
        <input type="text" id="question-filter" class="form-control" placeholder="Filtra domande..." />
        <div style="margin: 8px 0;">
          <button class="btn-secondary btn-sm" id="qs-select-all">Select All</button>
          <button class="btn-secondary btn-sm" id="qs-deselect-all">Deselect All</button>
        </div>
        <div id="question-list" class="question-list">
          ${questions.length ? questions.map(q => `
            <label class="question-item">
              <input type="checkbox" value="${q.id}" ${normalizedPreselected.has(q.id) ? "checked" : ""} />
              <span class="question-text">${esc(q.query)}</span>
            </label>
          `).join("") : "<div class=\"text-muted\" style=\"padding:6px 0\">Nessuna domanda nel golden dataset</div>"}
        </div>
      </div>
      <div class="btn-row">
        <button class="btn-primary" id="confirm-selection-btn">Conferma</button>
        ${showAutoSync ? '<button class="btn-secondary" id="auto-sync-btn">Auto-Sync (importa tutto)</button>' : ""}
        <button class="btn-secondary" id="cancel-selection-btn">Annulla</button>
      </div>
    `;

    openModal(content);

    const listEl = document.getElementById("question-list");
    const filterEl = document.getElementById("question-filter");
    const selectAllBtn = document.getElementById("qs-select-all");
    const deselectAllBtn = document.getElementById("qs-deselect-all");
    const confirmBtn = document.getElementById("confirm-selection-btn");
    const cancelBtn = document.getElementById("cancel-selection-btn");
    const autoSyncBtn = document.getElementById("auto-sync-btn");

    if (selectAllBtn) {
      selectAllBtn.addEventListener("click", () => {
        listEl?.querySelectorAll('input[type="checkbox"]').forEach(cb => { cb.checked = true; });
      });
    }

    if (deselectAllBtn) {
      deselectAllBtn.addEventListener("click", () => {
        listEl?.querySelectorAll('input[type="checkbox"]').forEach(cb => { cb.checked = false; });
      });
    }

    if (filterEl) {
      filterEl.addEventListener("input", () => {
        const filter = filterEl.value.toLowerCase();
        listEl?.querySelectorAll(".question-item").forEach(item => {
          const text = item.querySelector(".question-text")?.textContent?.toLowerCase() || "";
          item.style.display = text.includes(filter) ? "" : "none";
        });
      });
    }

    if (confirmBtn) {
      confirmBtn.addEventListener("click", () => {
        const checkedIds = Array.from(
          listEl?.querySelectorAll('input[type="checkbox"]:checked') || []
        ).map(cb => Number(cb.value)).filter(id => Number.isFinite(id));
        closeModal();
        if (onConfirm) onConfirm(checkedIds);
      });
    }

    if (cancelBtn) {
      cancelBtn.addEventListener("click", () => closeModal());
    }

    if (showAutoSync && autoSyncBtn && onAutoSync) {
      autoSyncBtn.addEventListener("click", () => {
        closeModal();
        onAutoSync();
      });
    }
  } catch (e) {
    toast("Errore nel caricamento delle domande", "error");
  }
}

async function submitNewRun(pid) {
  const name = document.getElementById("nr-name").value.trim();
  if (!name) { toast("Run name is required", "error"); return; }
  try {
    const res = await API.createRun(pid, {
      name,
      endpoint: document.getElementById("nr-endpoint").value.trim() || undefined,
      rag_model: document.getElementById("nr-rag-model").value.trim() || undefined,
      embedding_model: document.getElementById("nr-emb-model").value.trim() || undefined,
      top_k: parseInt(document.getElementById("nr-top-k").value || "8"),
      question_ids: [],
    });
    const newRunId = res.id;
    closeModal();
    toast("Run creata. Scegli le domande da includere.", "info");

    await refreshRunsList(pid);

    const golden = await API.listGoldenQuestions(pid);
    const allIds = golden.map(q => q.id);

    showQuestionSelectionModal(pid, {
      title: "Domande da importare nella run",
      preSelectedIds: new Set(allIds),
      goldenQuestions: golden,
      onConfirm: async (selectedIds) => {
        try {
          await API.setRunQuestions(pid, newRunId, { question_ids: selectedIds });
          toast("Domande importate con successo", "success");
          await refreshRunsList(pid);
          await openRunDetail(pid, newRunId);
        } catch (e) {
          toast(e.message, "error");
        }
      }
    });
  } catch (e) { toast(e.message, "error"); }
}

async function executeRun(pid, rid, overrideMode = null) {
  const runData = await API.getRun(pid, rid);
  const run = runData.run;

  // Test connessione prima di eseguire
  toast('Inizio test di connessione...', 'info');
  if (!(await testEndpoint(run.endpoint))) {
    toast('❌ Connessione al RAG fallita. Verifica l\'endpoint e riprova.', 'error');
    return;
  }

  // Se non specifichiamo il mode, controlliamo lo stato della run prima
  if (!overrideMode) {
    const hasResults = runData.results.some(r => r.status !== "pending" && _isSelectedResult(r));

    if (hasResults && run.status !== 'running') {
      openModal(`
        <div class="modal-title">Ask RAG: Vuoi riprendere, aggiungere o sovrascrivere?</div>
        <p style="font-size: 14px; margin-bottom: 20px;">Questa run contiene già dei risultati. Cosa vuoi fare?</p>
        <div class="btn-row" style="flex-direction: column; gap: 10px;">
          <button class="btn-primary" style="width:100%" onclick="executeRun(${pid}, ${rid}, 'resume'); closeModal();">Resume (esegui solo i pending)</button>
          <button class="btn-secondary" style="width:100%" onclick="processUnprocessedFromAskModal(${pid}, ${rid});">Process Unprocessed (seleziona pending + esegui)</button>
          <button class="btn-danger" style="width:100%" onclick="if(confirm('Vuoi davvero sovrascrivere tutto perdendo i vecchi risultati?')) { executeRun(${pid}, ${rid}, 'overwrite'); closeModal(); }">Overwrite (cancella e rifai tutto)</button>
        </div>
      `);
      return;
    }
    overrideMode = 'resume';
  }

  try {
    const res = await fetch(`/api/projects/${pid}/runs/${rid}/execute`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ mode: overrideMode })
    });
    const data = await res.json();
    if (data.error) {
      toast(data.error, "error");
      return;
    }
    toast("Run started", "info");
    await refreshRunsList(pid);
    await openRunDetail(pid, rid);
    _startRunPolling(pid, rid);
  } catch (e) { toast("Failed to execute run", "error"); }
}

async function startEvaluation(pid, rid, overrideMode = null) {
  if (!overrideMode) {
    toast('Avvio valutazione in corso...', 'info');
    const runData = await API.getRun(pid, rid);
    const evalState = _getSelectedEvalState(runData.results);

    if (!evalState.selectedAnswered.length) {
      toast("Nessuna domanda selezionata e gia processata dal RAG da valutare", "error");
      return;
    }

    if (evalState.hasMixedEvalSelection) {
      openModal(`
        <div class="modal-title">Evaluate: selezione mista</div>
        <p style="font-size: 14px; margin-bottom: 20px;">Hai selezionato domande gia valutate e non valutate. Vuoi rivalutare anche quelle gia valutate?</p>
        <div class="btn-row" style="flex-direction: column; gap: 10px;">
          <button class="btn-primary" style="width:100%" onclick="startEvaluation(${pid}, ${rid}, 'resume'); closeModal();">No, valuta solo le non valutate selezionate</button>
          <button class="btn-danger" style="width:100%" onclick="startEvaluation(${pid}, ${rid}, 'overwrite'); closeModal();">Si, rivaluta anche quelle gia valutate</button>
        </div>
      `);
      return;
    }

    if (evalState.evaluatedAnswered.length > 0) {
      openModal(`
        <div class="modal-title">Re-Evaluate: Vuoi riprendere o sovrascrivere?</div>
        <p style="font-size: 14px; margin-bottom: 20px;">Le domande selezionate risultano gia valutate. Cosa vuoi fare?</p>
        <div class="btn-row" style="flex-direction: column; gap: 10px;">
          <button class="btn-primary" style="width:100%" onclick="startEvaluation(${pid}, ${rid}, 'resume'); closeModal();">Resume (valuta i mancanti)</button>
          <button class="btn-danger" style="width:100%" onclick="if(confirm('Vuoi davvero sovrascrivere le valutazioni delle sole domande selezionate e gia risposte?')) { startEvaluation(${pid}, ${rid}, 'overwrite'); closeModal(); }">Overwrite (solo selezionate gia risposte)</button>
        </div>
      `);
      return;
    }
    overrideMode = 'resume';
  }

  try {
    const res = await fetch(`/api/projects/${pid}/runs/${rid}/evaluate`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ mode: overrideMode })
    });
    const data = await res.json();
    if (data.error) {
      toast(data.error, "error");
      return;
    }
    toast("Evaluation started", "info");
    _startEvalPolling(pid, rid);
  } catch (e) { toast(e.message, "error"); }
}

async function deleteRun(pid, rid) {
  if (!confirm("Delete this run and all its results?")) return;
  await API.deleteRun(pid, rid);
  toast("Deleted", "info");
  document.getElementById("run-detail-wrap").innerHTML = "";
  await refreshRunsList(pid);
}

// ── Progress polling ──────────────────────────────────────────────────────────

// Global handles: one per type so concurrent runs don't leak pollers.
let _runPollHandle = null;
let _evalPollHandle = null;

function _startRunPolling(pid, rid) {
  if (_runPollHandle) _runPollHandle.stop();
  _runPollHandle = poll(async () => {
    let prog;
    try {
      prog = await API.getRunProgress(pid, rid);
    } catch (_) {
      // Network glitch — keep polling, don't crash
      return false;
    }
    const rp = prog.run || {};
    _updateProgressUI(rid, rp, "run");

    // Progressive icon update using results embedded in the progress response
    // (no second API call needed — avoids the race condition with openRunDetail)
    if (Array.isArray(prog.results)) {
      const state = _getRunViewState(rid);
      state.results = prog.results;
      state.hasEvals = prog.results.some(r => r.answer_correctness != null);
      _renderResultsSectionInto(pid, rid);
    }

    if (rp.status === "done" || rp.status === "error" || rp.status === "cancelled") {
      _runPollHandle = null;
      await refreshRunsList(pid);
      await openRunDetail(pid, rid, { skipPollerStart: true });
      return true;
    }
    return false;
  }, 1500);
}

function _startEvalPolling(pid, rid) {
  if (_evalPollHandle) _evalPollHandle.stop();
  _evalPollHandle = poll(async () => {
    let prog;
    try {
      prog = await API.getRunProgress(pid, rid);
    } catch (_) {
      return false;
    }
    const ep = prog.eval || {};
    _updateProgressUI(rid, ep, "eval");

    // Progressive icon update for eval scores
    if (Array.isArray(prog.results)) {
      const state = _getRunViewState(rid);
      state.results = prog.results;
      state.hasEvals = prog.results.some(r => r.answer_correctness != null);
      _renderResultsSectionInto(pid, rid);
      _updateSummaryMetrics(rid);
    }

    if (ep.status === "done" || ep.status === "error" || ep.status === "cancelled") {
      _evalPollHandle = null;
      await refreshRunsList(pid);
      await openRunDetail(pid, rid, { skipPollerStart: true });
      return true;
    }
    return false;
  }, 1800);
}

function _updateProgressUI(rid, prog, type) {
  const el = document.getElementById(`progress-${type}-${rid}`);
  if (!el) return;
  const pct = prog.total > 0 ? Math.round((prog.done / prog.total) * 100) : 0;
  el.innerHTML = `
    <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:4px">
      <span class="text-muted" style="font-size:11px">${prog.current_query ? esc(prog.current_query.slice(0, 60)) + "…" : prog.status}</span>
      <div>
        <span class="text-mono" style="font-size:11px; margin-right: 8px;">${prog.done || 0}/${prog.total || "?"}</span>
        ${(prog.status === 'running' || prog.status === 'starting') ? `<button class="btn-danger btn-sm" onclick="cancelJob(${rid}, '${type}')">Stop</button>` : ''}
      </div>
    </div>
    <div class="progress-wrap"><div class="progress-bar" style="width:${pct}%"></div></div>
  `;
}

async function cancelJob(rid, type) {
  const endpoint = type === 'run'
    ? `/api/projects/${_currentPid}/runs/${rid}/execute/cancel`
    : `/api/projects/${_currentPid}/runs/${rid}/evaluate/cancel`;

  // Immediately stop the poller so we don't keep polling a cancelling job
  if (type === 'run' && _runPollHandle) { _runPollHandle.stop(); _runPollHandle = null; }
  if (type === 'eval' && _evalPollHandle) { _evalPollHandle.stop(); _evalPollHandle = null; }

  // Visually disable the stop button immediately to prevent double-click
  const btn = document.querySelector(`[onclick="cancelJob(${rid}, '${type}')"]`);
  if (btn) { btn.disabled = true; btn.textContent = 'Stopping…'; }

  try {
    const res = await fetch(endpoint, { method: 'POST' });
    const data = await res.json();
    if (data.status === 'no_active_job') {
      toast('Nessun job attivo da fermare', 'info');
    } else {
      toast('Stop inviato — attendi completamento operazione corrente…', 'info');
    }
    // Refresh after a short delay to pick up the cancelled state
    setTimeout(async () => {
      await refreshRunsList(_currentPid);
      await openRunDetail(_currentPid, rid);
    }, 1500);
  } catch (e) {
    toast('Errore durante lo stop', 'error');
  }
}

// ── Run detail ────────────────────────────────────────────────────────────────

async function openRunDetail(pid, rid, options = {}) {
  const [runData, summary] = await Promise.all([
    API.getRun(pid, rid),
    API.getRunSummary(pid, rid).catch(() => ({})),
  ]);
  const { run, results } = runData;
  const wrap = document.getElementById("run-detail-wrap");

  const selectedResults = results.filter(_isSelectedResult);
  const evalState = _getSelectedEvalState(results);
  const hasEvals = results.some(r => r.answer_correctness != null);
  const isRunning = run.status === "running";
  const isComplete = run.status === "completed";

  const askBtnText = selectedResults.some(r => r.status !== "pending") ? "Re-Ask" : "Ask";
  const evalBtnText = evalState.evaluatedAnswered.length > 0 ? "Re-Evaluate" : "Evaluate";

  const state = _getRunViewState(rid);
  state.results = results;
  state.hasEvals = hasEvals;

  wrap.innerHTML = `
    <div class="card">
      <div class="panel-header">
        <div>
          <span class="panel-title">${esc(run.name)}</span>
          <span style="margin-left:10px">${statusBadge(run.status)}</span>
        </div>
        <div class="btn-row">
          ${!isRunning ? `<button class="btn-primary btn-sm" onclick="executeRun(${pid}, ${rid})">▶ ${askBtnText}</button>` : ""}
          ${isComplete ? `<button class="btn-secondary btn-sm" onclick="startEvaluation(${pid}, ${rid})">▶ ${evalBtnText}</button>` : ""}
          <button class="btn-danger btn-sm" onclick="emergencyResetJobs(${pid}, ${rid})">Emergency Reset Jobs</button>
          <button class="btn-secondary btn-sm" onclick="refreshRunQuestions(${pid}, ${rid})">Refresh Questions</button>
          <button class="btn-secondary btn-sm" id="export-btn-${rid}" onclick="exportRunData(${pid}, ${rid}, false)">Export Q&A</button>
          ${hasEvals ? `<button class="btn-secondary btn-sm" id="export-eval-btn-${rid}" onclick="exportRunData(${pid}, ${rid}, true)">Export evaluation</button>` : ""}
        </div>
      </div>

      <!-- Run metadata chips -->
      <div class="btn-row" style="margin-bottom:16px;flex-wrap:wrap">
        <span class="chip">model: ${esc(run.rag_model || "—")}</span>
        <span class="chip">embed: ${esc(run.embedding_model || "—")}</span>
        <span class="chip">top_k: ${run.top_k || "—"}</span>
        <span class="chip">endpoint: ${esc(run.endpoint || "—")}</span>
      </div>

      <!-- Progress area -->
      <div id="progress-run-${rid}"></div>
      <div id="progress-eval-${rid}"></div>

      <!-- Summary metrics -->
      <div id="summary-metrics-${rid}">${_renderSummaryMetrics(summary)}</div>

      <!-- Results table -->
      <div id="results-section-${rid}"></div>
    </div>
  `;

  _renderResultsSectionInto(pid, rid);

  // Only auto-start the poller if explicitly requested (not when called from
  // within an already-running poller tick, which passes skipPollerStart=true)
  if (isRunning && !options.skipPollerStart) _startRunPolling(pid, rid);
}

function _renderResultsSectionInto(pid, rid) {
  const state = _getRunViewState(rid);
  const target = document.getElementById(`results-section-${rid}`);
  if (!target) return;
  target.innerHTML = _renderResultsSection(pid, rid, state.results, state.hasEvals, state.filter, state.sort, state.categoryFilter);
  _updateSummaryMetrics(rid);
}

function _renderResultsSection(pid, rid, results, hasEvals, filter, sort, categoryFilter) {
  const visible = _visibleResultsForView(results, filter, sort, categoryFilter);
  const selectedCount = visible.filter(_isSelectedResult).length;
  const allSelected = visible.length > 0 && selectedCount === visible.length;
  const categories = _getCategoryOptions(results);

  return `
    <div class="panel-header" style="margin-bottom:12px;gap:12px;align-items:flex-end;flex-wrap:wrap">
      <div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap">
        <button class="btn-secondary btn-sm" onclick="setRunSelection(${pid}, ${rid}, true)">Select All</button>
        <button class="btn-secondary btn-sm" onclick="setRunSelection(${pid}, ${rid}, false)">Deselect All</button>
        <button class="btn-secondary btn-sm" onclick="selectRunUnprocessed(${pid}, ${rid})">Select Unprocessed</button>
        <span class="text-muted" style="font-size:12px">Selected ${selectedCount}/${visible.length}</span>
      </div>
      <div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap">
        <label class="text-muted" style="font-size:11px">Filter</label>
        <select class="form-control" style="width:auto" onchange="setRunProcessFilter(${pid}, ${rid}, this.value)">
          <option value="all" ${filter === "all" ? "selected" : ""}>All</option>
          <option value="processed" ${filter === "processed" ? "selected" : ""}>Processed</option>
          <option value="unprocessed" ${filter === "unprocessed" ? "selected" : ""}>Unprocessed</option>
        </select>
        <label class="text-muted" style="font-size:11px">Category</label>
        <select class="form-control" style="width:auto" onchange="setRunCategoryFilter(${pid}, ${rid}, this.value)">
          <option value="all" ${categoryFilter === "all" ? "selected" : ""}>All</option>
          ${categories.map(cat => `
            <option value="${esc(cat)}" ${categoryFilter === cat ? "selected" : ""}>${esc(cat)}</option>
          `).join("")}
        </select>
        <label class="text-muted" style="font-size:11px">Sort</label>
        <select class="form-control" style="width:auto" onchange="setRunProcessSort(${pid}, ${rid}, this.value)">
          <option value="default" ${sort === "default" ? "selected" : ""}>Default</option>
          <option value="processed_first" ${sort === "processed_first" ? "selected" : ""}>Processed first</option>
          <option value="unprocessed_first" ${sort === "unprocessed_first" ? "selected" : ""}>Unprocessed first</option>
        </select>
      </div>
    </div>
    ${_renderResultsTable(pid, rid, visible, hasEvals, allSelected)}
  `;
}

function _renderSummaryMetrics(s) {
  const fmt = v => v != null ? Math.round(v) : "—";
  return `
    <div class="metrics-grid" style="margin-bottom:20px">
      <div class="metric-card">
        <div class="metric-label">Correctness</div>
        <div class="metric-value">${fmt(s.avg_correctness)}<span class="metric-unit">/100</span></div>
      </div>
      <div class="metric-card">
        <div class="metric-label">Ctx Relevance</div>
        <div class="metric-value">${fmt(s.avg_relevance)}<span class="metric-unit">/100</span></div>
      </div>
      <div class="metric-card">
        <div class="metric-label">Faithfulness</div>
        <div class="metric-value">${fmt(s.avg_faithfulness)}<span class="metric-unit">/100</span></div>
      </div>
      <div class="metric-card">
        <div class="metric-label">Ans Relevance</div>
        <div class="metric-value">${fmt(s.avg_answer_relevance)}<span class="metric-unit">/100</span></div>
      </div>
      <div class="metric-card">
        <div class="metric-label">Avg Latency</div>
        <div class="metric-value">${s.avg_latency != null ? s.avg_latency.toFixed(1) : "—"}<span class="metric-unit">s</span></div>
      </div>
      <div class="metric-card">
        <div class="metric-label">Evaluated</div>
        <div class="metric-value">${s.evaluated_count || 0}<span class="metric-unit">/${s.total_count || 0}</span></div>
      </div>
    </div>`;
}

function _mean(values) {
  const clean = values.filter(v => v != null && !Number.isNaN(v));
  if (!clean.length) return null;
  const sum = clean.reduce((a, b) => a + b, 0);
  return sum / clean.length;
}

function _computeSummaryFromResults(results) {
  if (!results.length) {
    return {
      avg_correctness: null,
      avg_relevance: null,
      avg_faithfulness: null,
      avg_answer_relevance: null,
      avg_latency: null,
      evaluated_count: 0,
      total_count: 0,
    };
  }

  const evaluated = results.filter(r => r.answer_correctness != null);
  const correctnessVals = results.map(r => r.answer_correctness).filter(v => v != null);
  const relevanceVals = results.map(r => r.context_relevance).filter(v => v != null);
  const faithfulnessVals = results.map(r => r.faithfulness).filter(v => v != null);
  const answerRelVals = results.map(r => r.answer_relevance).filter(v => v != null);
  const latencyVals = results.map(r => r.latency_sec).filter(v => v != null);

  return {
    avg_correctness: _mean(correctnessVals),
    avg_relevance: _mean(relevanceVals),
    avg_faithfulness: _mean(faithfulnessVals),
    avg_answer_relevance: _mean(answerRelVals),
    avg_latency: _mean(latencyVals),
    evaluated_count: evaluated.length,
    total_count: results.length,
  };
}

function _updateSummaryMetrics(rid) {
  const state = _getRunViewState(rid);
  const visible = _visibleResultsForView(state.results, state.filter, state.sort, state.categoryFilter);
  const selected = visible.filter(_isSelectedResult);
  const summary = _computeSummaryFromResults(selected);
  const wrap = document.getElementById(`summary-metrics-${rid}`);
  if (wrap) {
    wrap.innerHTML = _renderSummaryMetrics(summary);
  }
}

// ── Results table ─────────────────────────────────────────────────────────────

function _renderResultsTable(pid, rid, results, hasEvals, allSelected) {
  if (!results.length) return '<div class="empty-state">No results yet</div>';

  // Responsive: on small screens collapse some columns
  return `
    <div class="results-table-wrap">
      <table class="data-table results-table">
        <thead>
          <tr>
            <th><input type="checkbox" ${allSelected ? "checked" : ""} onchange="setRunSelection(${pid}, ${rid}, this.checked)" title="Select/Deselect all" /></th>
            <th>#</th>
            <th>Query</th>
            <th>Category</th>
            <th class="col-hide-sm">Ask</th>
            <th class="col-hide-sm">Eval</th>
            <th class="col-hide-sm">Latency</th>
            <th>Actions</th>
          </tr>
        </thead>
        <tbody>
          ${results.map((r, i) => `
            <tr class="${r.status === 'error' ? 'row-error' : ''}">
              <td><input type="checkbox" ${_isSelectedResult(r) ? "checked" : ""} onchange="toggleResultSelection(${pid}, ${rid}, ${r.id}, this.checked)" /></td>
              <td class="text-mono text-muted">${i + 1}</td>
              <td class="col-query">
                <span class="truncate query-truncate" title="${esc(r.query)}">${esc(r.query)}</span>
              </td>
              <td>${esc(_normalizeCategory(r))}</td>
              <td class="col-hide-sm">${getIcon(r.status, 'ask')}</td>
              <td class="col-hide-sm">${getIcon(r.answer_correctness != null ? 'success' : 'pending', 'eval')}</td>
              <td class="col-hide-sm text-mono">${r.latency_sec != null ? r.latency_sec.toFixed(2) + "s" : "—"}</td>
              <td>
                <button class="btn-secondary btn-sm" onclick="toggleResultDetail(${r.id})">Detail</button>
              </td>
            </tr>
            <tr id="detail-${r.id}" style="display:none">
              <td colspan="8" style="padding:0">
                ${_renderResultDetail(pid, rid, r, hasEvals)}
              </td>
            </tr>
          `).join("")}
        </tbody>
      </table>
    </div>
  `;
}

// ── Result detail (expanded row) ──────────────────────────────────────────────

/* ── Per-field format override state: Map<fieldId, formatKey> ── */
const _fieldFormatOverride = new Map();

/* ── Copy to clipboard helper ── */
function copyToClipboard(text, btnEl) {
  navigator.clipboard.writeText(text).then(() => {
    const orig = btnEl.innerHTML;
    btnEl.innerHTML = `<svg width="10" height="10" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3"><polyline points="20 6 9 17 4 12"/></svg>`;
    btnEl.classList.add('copy-btn-success');
    setTimeout(() => { btnEl.innerHTML = orig; btnEl.classList.remove('copy-btn-success'); }, 1600);
  }).catch(() => toast('Copia non riuscita', 'error'));
}

/* ── Main copy button (header-level, shows icon + label) ── */
function _copyBtn(rawText) {
  const encoded = btoa(unescape(encodeURIComponent(rawText)));
  return `<button class="copy-btn" title="Copia testo raw"
    onclick="copyToClipboard(decodeURIComponent(escape(atob('${encoded}'))), this)">
    <svg width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5">
      <rect x="9" y="9" width="13" height="13" rx="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/>
    </svg> Copia
  </button>`;
}

/* ── Inline micro copy button (for individual JSON values) ── */
function _microCopyBtn(rawText) {
  const encoded = btoa(unescape(encodeURIComponent(rawText)));
  return `<button class="copy-btn-micro" title="Copia"
    onclick="event.stopPropagation();copyToClipboard(decodeURIComponent(escape(atob('${encoded}'))), this)">
    <svg width="9" height="9" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5">
      <rect x="9" y="9" width="13" height="13" rx="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/>
    </svg>
  </button>`;
}

/* ── Format detection ── */
function _detectFormat(str) {
  if (!str) return 'raw';
  const t = str.trim();

  // Strict JSON
  if (t.startsWith('{') || t.startsWith('[')) {
    try { JSON.parse(t); return 'json'; } catch (_) { }
  }

  // Python-style dict/list (single quotes)
  if (t.startsWith("{'") || t.startsWith("['")) {
    const j = t.replace(/'/g, '"').replace(/\bTrue\b/g, 'true').replace(/\bFalse\b/g, 'false').replace(/\bNone\b/g, 'null');
    try { JSON.parse(j); return 'json'; } catch (_) { }
  }

  // XML / HTML
  if (t.startsWith('<') && t.includes('>') && t.includes('</')) return 'xml';

  // CSV: at least 2 lines with consistent comma count (>=2 cols)
  const lines = t.split('\n').filter(l => l.trim());
  if (lines.length >= 2) {
    const cols = lines[0].split(',').length;
    if (cols >= 2 && lines.slice(0, 5).every(l => l.split(',').length === cols)) return 'csv';
  }

  // Markdown-lite
  if (/^#{1,3} /m.test(t) || /\*\*.+\*\*/m.test(t)) return 'markdown';

  return 'raw';
}

function _pyDictToJson(str) {
  const j = str.trim()
    .replace(/'/g, '"')
    .replace(/\bTrue\b/g, 'true')
    .replace(/\bFalse\b/g, 'false')
    .replace(/\bNone\b/g, 'null');
  try { return JSON.parse(j); } catch (_) { return null; }
}

/* ── All available view modes ── */
const _VIEW_MODES = [
  { key: 'raw', label: 'Raw' },
  { key: 'json', label: 'JSON' },
  { key: 'xml', label: 'XML' },
  { key: 'csv', label: 'CSV' },
  { key: 'markdown', label: 'MD' },
];

/* ── Format switcher tabs ── */
function _formatSwitcher(fieldId, activeFmt) {
  return `<div class="fmt-switcher" id="fmt-switcher-${fieldId}">
    ${_VIEW_MODES.map(m => `
      <button
        class="fmt-tab ${activeFmt === m.key ? 'fmt-tab-active' : ''}"
        onclick="_switchFieldFormat('${fieldId}', '${m.key}')"
        title="Visualizza come ${m.label}"
      >${m.label}</button>
    `).join('')}
  </div>`;
}

/* ── Switch handler: updates override map and re-renders the field body ── */
function _switchFieldFormat(fieldId, newFmt) {
  _fieldFormatOverride.set(fieldId, newFmt);

  // Update tab active states
  const switcher = document.getElementById(`fmt-switcher-${fieldId}`);
  if (switcher) {
    switcher.querySelectorAll('.fmt-tab').forEach(btn => {
      btn.classList.toggle('fmt-tab-active', btn.textContent.trim().toLowerCase() === newFmt || btn.textContent.trim() === newFmt);
    });
    // Re-match by onclick attribute to be safe
    switcher.querySelectorAll('.fmt-tab').forEach(btn => {
      const match = btn.getAttribute('onclick').includes(`'${newFmt}'`);
      btn.classList.toggle('fmt-tab-active', match);
    });
  }

  // Re-render just the body div
  const bodyEl = document.getElementById(`fmt-body-${fieldId}`);
  if (bodyEl) {
    const raw = decodeURIComponent(escape(atob(bodyEl.dataset.raw || '')));
    bodyEl.innerHTML = _renderBodyForFormat(raw, newFmt);
  }
}

/* ── Renders the content area for a given format ── */
function _renderBodyForFormat(raw, fmt) {
  if (!raw) return `<span class="text-muted">—</span>`;
  raw = raw.trim(); // ← rimuove leading/trailing whitespace e newline nascosti

  if (fmt === 'json') {
    // Try strict JSON first, then python dict
    let parsed = null;
    try { parsed = JSON.parse(raw); } catch (_) { }
    if (parsed === null) parsed = _pyDictToJson(raw);
    if (parsed !== null) {
      return `<div class="json-viewer">${_renderJsonValue(parsed, 0)}</div>`;
    }
    return `<div class="fmt-error">⚠ Non è JSON valido</div><pre class="answer-pre">${esc(raw)}</pre>`;
  }

  if (fmt === 'xml') {
    return _renderXml(raw);
  }

  if (fmt === 'csv') {
    const result = _renderCsv(raw);
    return result || `<div class="fmt-error">⚠ Non sembra CSV valido</div><pre class="answer-pre">${esc(raw)}</pre>`;
  }

  if (fmt === 'markdown') {
    return _renderMarkdownLite(raw);
  }

  // 'raw' or fallback
  return `<pre class="answer-pre">${esc(raw)}</pre>`;
}

/* ── Master answer field renderer — now with switcher ── */
function _renderAnswerField(raw, fieldId, showFormatSwitcher = true) {
  if (!raw) return `<span class="text-muted">—</span>`;
  raw = raw.trim(); // ← pulisce il testo prima di qualsiasi elaborazione

  const autoFmt = _detectFormat(raw);
  const activeFmt = showFormatSwitcher ? (_fieldFormatOverride.get(fieldId) || autoFmt) : 'raw';
  const encoded = btoa(unescape(encodeURIComponent(raw)));

  return `
    ${showFormatSwitcher ? _formatSwitcher(fieldId, activeFmt) : ''}
    <div class="fmt-body" id="fmt-body-${fieldId}" data-raw="${encoded}">
      ${_renderBodyForFormat(raw, activeFmt)}
    </div>
  `;
}

/* ── JSON renderer (with inline micro-copy on string values) ── */
function _renderJsonValue(val, depth) {
  depth = depth || 0;
  if (val === null) return `<span class="json-null">null</span>`;
  if (typeof val === 'boolean') return `<span class="json-bool">${val}</span>`;
  if (typeof val === 'number') return `<span class="json-num">${val}</span>`;
  if (typeof val === 'string') {
    const copyIcon = val.length > 0 ? _microCopyBtn(val) : '';
    if (val.length > 60) {
      return `<span class="json-str-wrap">${copyIcon}<span class="json-str json-str-block">${esc(val)}</span></span>`;
    }
    return `<span class="json-str-wrap">${copyIcon}<span class="json-str">"${esc(val)}"</span></span>`;
  }
  if (Array.isArray(val)) {
    if (val.length === 0) return `<span class="json-empty">[]</span>`;
    // Array of objects → mini-cards (e.g. sources list)
    if (typeof val[0] === 'object' && val[0] !== null) {
      return `<div class="json-card-list">
        ${val.map((item, idx) => `
          <div class="json-card">
            <div class="json-card-idx">#${idx + 1}</div>
            ${_renderJsonValue(item, depth + 1)}
          </div>
        `).join('')}
      </div>`;
    }
    return `<div class="json-array">
      ${val.map((item, idx) => `
        <div class="json-array-item">
          <span class="json-idx">[${idx}]</span>
          <div class="json-array-val">${_renderJsonValue(item, depth + 1)}</div>
        </div>
      `).join('')}
    </div>`;
  }
  if (typeof val === 'object') {
    const keys = Object.keys(val);
    if (keys.length === 0) return `<span class="json-empty">{}</span>`;
    return `<div class="json-obj${depth > 0 ? ' json-obj-nested' : ''}">
      ${keys.map(k => `
        <div class="json-field">
          <span class="json-key">${esc(k)}</span>
          <div class="json-field-val">${_renderJsonValue(val[k], depth + 1)}</div>
        </div>
      `).join('')}
    </div>`;
  }
  return `<span>${esc(String(val))}</span>`;
}

/* ── XML renderer ── */
function _syntaxHighlightXml(xmlStr) {
  return esc(xmlStr)
    .replace(/(&lt;\/?)([\w:.-]+)/g, '$1<span class="xml-tag">$2</span>')
    .replace(/([\w:.-]+)(=&quot;)/g, '<span class="xml-attr">$1</span>$2')
    .replace(/(&quot;[^&]*&quot;)/g, '<span class="xml-val">$1</span>');
}

function _renderXml(str) {
  try {
    const parser = new DOMParser();
    const doc = parser.parseFromString(str.trim(), 'application/xml');
    if (doc.querySelector('parsererror')) throw new Error();
    return `<div class="xml-viewer"><pre class="xml-pre">${_syntaxHighlightXml(str.trim())}</pre></div>`;
  } catch (_) {
    return `<div class="fmt-error">⚠ Non è XML valido</div><pre class="answer-pre">${esc(str)}</pre>`;
  }
}

/* ── CSV renderer ── */
function _renderCsv(str) {
  const lines = str.trim().split('\n').filter(l => l.trim());
  if (lines.length < 2) return null;
  const headers = lines[0].split(',').map(h => h.trim().replace(/^"|"$/g, ''));
  const rows = lines.slice(1).map(l => l.split(',').map(c => c.trim().replace(/^"|"$/g, '')));
  return `<div class="csv-viewer">
    <table class="csv-table">
      <thead><tr>${headers.map(h => `<th>${esc(h)}</th>`).join('')}</tr></thead>
      <tbody>${rows.map(r => `<tr>${r.map(c => `<td>${esc(c)}</td>`).join('')}</tr>`).join('')}</tbody>
    </table>
  </div>`;
}

/* ── Markdown-lite renderer ── */
function _renderMarkdownLite(str) {
  const html = esc(str)
    .replace(/^### (.+)$/gm, '<h4 class="md-h4">$1</h4>')
    .replace(/^## (.+)$/gm, '<h3 class="md-h3">$1</h3>')
    .replace(/^# (.+)$/gm, '<h2 class="md-h2">$1</h2>')
    .replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>')
    .replace(/\*(.+?)\*/g, '<em>$1</em>')
    .replace(/`(.+?)`/g, '<code class="md-code">$1</code>')
    .replace(/\n/g, '<br>');
  return `<div class="md-viewer">${html}</div>`;
}



function _renderResultDetail(pid, rid, r, hasEvals) {
  const contexts = Array.isArray(r.retrieved_contexts) ? r.retrieved_contexts : [];

  const getBarColor = (val) => {
    if (val === 0) return 'var(--red)';
    if (val <= 40) return 'var(--red)';
    if (val <= 75) return 'var(--yellow)';
    return 'var(--green)';
  };

  const renderBar = (label, val) => {
    if (val == null) return "";
    const pct = Math.max(0, Math.min(100, val));
    const color = getBarColor(pct);
    const fillStyle = pct === 0
      ? `width:3px; background:${color}`
      : `width:${pct}%; background:${color}`;
    const isZero = pct === 0;
    return `
      <div class="bar-row ${isZero ? 'bar-row-zero' : ''}">
        <div class="bar-label">${label}</div>
        <div class="bar-track"><div class="bar-fill" style="${fillStyle}"></div></div>
        <div class="bar-val ${isZero ? 'bar-val-zero' : ''}">${Math.round(pct)}</div>
      </div>
    `;
  };

  return `
    <div class="result-row-expanded">

      <!-- Full query -->
      <div class="detail-section">
        <div class="detail-field-header">
          <div class="detail-section-label">
            <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5"><circle cx="11" cy="11" r="8"/><path d="m21 21-4.35-4.35"/></svg>
            Query
          </div>
          ${r.query ? _copyBtn(r.query) : ''}
        </div>
        <div class="detail-query-text">${esc(r.query || '')}</div>
      </div>

      <!-- Expected vs Generated -->
      <div class="detail-answers-grid">
        <div class="detail-answer-col">
          <div class="detail-field-header">
            <div class="detail-section-label detail-label-expected">
              <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5"><path d="M9 11l3 3L22 4"/><path d="M21 12v7a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11"/></svg>
              Expected Answer
              <span class="detail-label-hint">(golden dataset)</span>
            </div>
            ${r.expected_answer ? _copyBtn(r.expected_answer) : ''}
          </div>
          <div class="detail-answer-box detail-answer-expected">
            ${_renderAnswerField(r.expected_answer, 'exp-' + r.id, false)}
          </div>
        </div>
        <div class="detail-answer-col">
          <div class="detail-field-header" style="justify-content: space-between; display: flex; width: 100%;">
            <div style="display:flex; align-items:center; gap: 8px;">
              <div class="detail-section-label detail-label-generated" style="margin-bottom:0;">
                <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5"><polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2"/></svg>
                Generated Answer
                <span class="detail-label-hint">(RAG output)</span>
              </div>
            </div>
            <div style="display:flex; gap: 8px; align-items:center;">
                ${r.raw_response ? `<button class="copy-btn" onclick="const el = document.getElementById('raw-res-${r.id}'); el.style.display = el.style.display === 'none' ? 'block' : 'none';">RAW Response</button>` : ''}
                ${r.generated_answer ? _copyBtn(r.generated_answer) : ''}
            </div>
          </div>
          <div class="detail-answer-box detail-answer-generated">
            ${_renderAnswerField(r.generated_answer, 'gen-' + r.id)}
          </div>
          ${r.raw_response ? `
          <div id="raw-res-${r.id}" style="display: none; margin-top: 12px; border-radius: 8px; overflow: hidden;">
            <div class="detail-answer-box" style="background: color-mix(in srgb, var(--purple, #8b5cf6) 8%, var(--bg-1, #fff)); border-color: color-mix(in srgb, var(--purple, #8b5cf6) 25%, var(--border)); padding: 0;">
              <div style="padding: 10px 12px; border-bottom: 1px solid var(--border); text-align: right;">
                ${_copyBtn(typeof r.raw_response === 'object' ? JSON.stringify(r.raw_response, null, 2) : String(r.raw_response))}
              </div>
              <pre class="answer-pre" style="margin: 0; padding: 10px 12px; white-space: pre-wrap; font-family: monospace; background: transparent;">${esc(typeof r.raw_response === 'object' ? JSON.stringify(r.raw_response, null, 2) : String(r.raw_response))}</pre>
            </div>
          </div>
          ` : ''}
        </div>
      </div>

      <!-- Retrieved contexts count & list -->
      <div class="detail-section">
        <div class="detail-field-header" style="cursor: pointer; user-select: none;" onclick="const content = this.nextElementSibling; const icon = this.querySelector('.toggle-icon'); if(content.style.display === 'none') { content.style.display = 'block'; icon.style.transform = 'rotate(180deg)'; } else { content.style.display = 'none'; icon.style.transform = 'rotate(0deg)'; }">
          <div class="detail-section-label" style="display: flex; align-items: center; width: 100%;">
            <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" style="margin-right: 6px;"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/></svg>
            Retrieved Contexts (${contexts.length})
            <div style="flex-grow: 1;"></div>
            <svg class="toggle-icon" width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" style="transition: transform 0.2s;"><polyline points="6 9 12 15 18 9"/></svg>
          </div>
        </div>
        <div style="display: none; margin-top: 8px;">
          ${contexts.length ? _renderJsonValue(contexts, 0) : '<div class="text-muted" style="padding:6px 0">No contexts retrieved</div>'}
        </div>
      </div>

      <!-- Eval bars -->
      ${hasEvals && r.answer_correctness != null ? `
        <div class="detail-section">
          <div class="detail-section-label">
            <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5"><polyline points="22 12 18 12 15 21 9 3 6 12 2 12"/></svg>
            Evaluation Scores
          </div>
          <div class="eval-bars-grid">
            ${renderBar("Correctness", r.answer_correctness)}
            ${renderBar("Ctx Relevance", r.context_relevance)}
            ${renderBar("Faithfulness", r.faithfulness)}
            ${renderBar("Ans Relevance", r.answer_relevance)}
          </div>
          <div style="margin-top:8px; font-size:10px; color:var(--text-3); font-family:var(--mono);">
            Evaluated by: ${esc(r.evaluator_model || "—")}
          </div>
        </div>
      ` : ""}

      <!-- Action buttons -->
      <div class="detail-section btn-row" style="margin-top: 16px; border-top: 1px solid var(--border-2); padding-top: 12px; display: flex; gap: 8px;">
        <button class="btn-danger btn-sm" onclick="clearResultEvaluation(${pid}, ${rid}, ${r.id})">Rimuovi Valutazione</button>
        <button class="btn-danger btn-sm" onclick="clearResultGeneratedAnswer(${pid}, ${rid}, ${r.id})">Cancella Risposta (+ Valutazione)</button>
        <button class="btn-danger btn-sm" onclick="removeResultFromRun(${pid}, ${rid}, ${r.id})">Rimuovi Domanda dalla Run</button>
      </div>

    </div>
  `;
}

function toggleResultDetail(resultId) {
  const row = document.getElementById(`detail-${resultId}`);
  if (!row) return;
  row.style.display = row.style.display === "none" ? "table-row" : "none";
}

async function emergencyResetJobs(pid, rid) {
  const ok = confirm(
    "Questa operazione forza lo stop di tutti i job della run (running/pending) e li marca come errore. Continuare?"
  );
  if (!ok) return;

  try {
    const res = await API.resetRunJobs(pid, rid);
    await refreshRunsList(pid);
    await openRunDetail(pid, rid);
    toast(`Jobs resettati: ${res.updated || 0}`, "success");
  } catch (e) {
    toast("Reset jobs fallito", "error");
  }
}

// ── Export ────────────────────────────────────────────────────────────────────

async function exportRunData(pid, rid, withEval) {
  const btnId = withEval ? `export-eval-btn-${rid}` : `export-btn-${rid}`;
  const btn = document.getElementById(btnId);
  const originalText = btn ? btn.textContent : null;

  if (btn) {
    btn.disabled = true;
    btn.textContent = 'Download...';
  }

  try {
    const res = await fetch(`/api/projects/${pid}/runs/${rid}/export-data?with_eval=${withEval ? 1 : 0}`, {
      method: 'GET',
      headers: { 'Content-Type': 'application/json' },
    });

    if (!res.ok) {
      let errMsg = 'Errore nell\'esportazione';
      try {
        const err = await res.json();
        errMsg = err.error || errMsg;
      } catch (_) { }
      toast(errMsg, 'error');
      return;
    }

    const data = await res.json();
    const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `run_${rid}${withEval ? '_evaluated' : ''}_${Date.now()}.json`;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
    toast('Dati esportati con successo', 'success');
  } catch (e) {
    toast('Errore di rete durante l\'esportazione', 'error');
  } finally {
    if (btn) {
      btn.disabled = false;
      btn.textContent = originalText;
    }
  }
}

function setRunProcessFilter(pid, rid, value) {
  const state = _getRunViewState(rid);
  state.filter = value;
  _renderResultsSectionInto(pid, rid);
}

async function setRunCategoryFilter(pid, rid, value) {
  const state = _getRunViewState(rid);
  state.categoryFilter = value;
  _renderResultsSectionInto(pid, rid);

  try {
    await API.updateRunSelection(pid, rid, { selected: false });
    const visible = _visibleResultsForView(state.results, state.filter, state.sort, state.categoryFilter);
    const ids = visible.map(r => r.id);
    if (ids.length) {
      await API.updateRunSelection(pid, rid, { selected: true, result_ids: ids });
    }
    await refreshRunsList(pid);
    await openRunDetail(pid, rid);
  } catch (e) {
    toast(e.message, "error");
  }
}

function setRunProcessSort(pid, rid, value) {
  const state = _getRunViewState(rid);
  state.sort = value;
  _renderResultsSectionInto(pid, rid);
}

async function setRunSelection(pid, rid, selected) {
  try {
    const state = _getRunViewState(rid);
    const categoryFilter = state.categoryFilter || "all";
    if (categoryFilter !== "all") {
      const visible = _visibleResultsForView(state.results, state.filter, state.sort, categoryFilter);
      const ids = visible.map(r => r.id);
      if (!ids.length) return;
      await API.updateRunSelection(pid, rid, { selected, result_ids: ids });
    } else {
      await API.updateRunSelection(pid, rid, { selected });
    }
    await refreshRunsList(pid);
    await openRunDetail(pid, rid);
  } catch (e) {
    toast(e.message, "error");
  }
}

async function toggleResultSelection(pid, rid, resultId, selected) {
  try {
    await API.updateRunSelection(pid, rid, { selected, result_ids: [resultId] });
    const state = _getRunViewState(rid);
    state.results = state.results.map(r => r.id === resultId ? { ...r, is_selected: selected ? 1 : 0 } : r);
    _renderResultsSectionInto(pid, rid);
    await refreshRunsList(pid);
    _updateSummaryMetrics(rid);
  } catch (e) {
    toast(e.message, "error");
  }
}

async function selectRunUnprocessed(pid, rid) {
  try {
    const res = await API.selectRunUnprocessed(pid, rid);
    toast(`Selected ${res.updated || 0} unprocessed questions`, "info");
    await refreshRunsList(pid);
    await openRunDetail(pid, rid);
  } catch (e) {
    toast(e.message, "error");
  }
}

async function processUnprocessedFromAskModal(pid, rid) {
  try {
    const res = await API.selectRunUnprocessed(pid, rid);
    closeModal();
    toast(`Selected ${res.updated || 0} unprocessed questions`, "info");
    await executeRun(pid, rid, "resume");
  } catch (e) {
    toast(e.message, "error");
  }
}

async function refreshRunQuestions(pid, rid) {
  try {
    const [runData, golden] = await Promise.all([
      API.getRun(pid, rid),
      API.listGoldenQuestions(pid)
    ]);

    const allGoldenIds = golden.map(q => q.id);
    const goldenIdSet = new Set(allGoldenIds);
    const runGoldenIds = new Set(
      runData.results
        .map(r => r.golden_item_id)
        .filter(id => id != null)
        .map(id => Number(id))
        .filter(id => Number.isFinite(id))
    );

    const orphanCount = runData.results.filter(r => {
      const gid = r.golden_item_id;
      return gid == null || !goldenIdSet.has(gid);
    }).length;

    showQuestionSelectionModal(pid, {
      title: "Aggiorna domande della run",
      preSelectedIds: new Set(allGoldenIds),
      showAutoSync: true,
      goldenQuestions: golden,
      onConfirm: async (selectedIds) => {
        const selectedSet = new Set(selectedIds);
        const toAdd = selectedIds.filter(id => !runGoldenIds.has(id));
        const toRemove = Array.from(runGoldenIds).filter(id => !selectedSet.has(id));
        const removedCount = toRemove.length + orphanCount;

        if (removedCount > 0) {
          const orphanMsg = orphanCount > 0
            ? `, oltre a ${orphanCount} domande non piu presenti nel golden`
            : "";
          if (!confirm(`Stai per rimuovere ${toRemove.length} domande dalla run${orphanMsg}. Continuare?`)) {
            return;
          }
        }

        try {
          await API.setRunQuestions(pid, rid, { question_ids: selectedIds });
          toast(`Run aggiornata: +${toAdd.length} aggiunte, -${removedCount} rimosse.`, "success");
          await refreshRunsList(pid);
          await openRunDetail(pid, rid);
        } catch (e) {
          toast(e.message, "error");
        }
      },
      onAutoSync: async () => {
        const res = await API.syncRunQuestions(pid, rid, { remove_orphans: false });

        if ((res.orphans_count || 0) > 0) {
          openModal(`
            <div class="modal-title">Sync Questions: domande non piu nel golden</div>
            <p style="font-size: 14px; margin-bottom: 16px;">Aggiunte nuove domande: <b>${res.added || 0}</b>.</p>
            <p style="font-size: 14px; margin-bottom: 20px;">Sono presenti <b>${res.orphans_count}</b> domande nella run che non esistono piu nel golden dataset. Vuoi eliminarle dalla run o mantenerle solo qui?</p>
            <div class="btn-row" style="flex-direction: column; gap: 10px;">
              <button class="btn-danger" style="width:100%" onclick="confirmRemoveOrphanRunQuestions(${pid}, ${rid});">Elimina dalla run</button>
              <button class="btn-secondary" style="width:100%" onclick="keepOrphanRunQuestions(${pid}, ${rid}, ${res.added || 0}, ${res.orphans_count || 0});">Mantieni solo nella run</button>
            </div>
          `);
          return;
        }

        toast(`Sync completata: +${res.added || 0} nuove domande`, "success");
        await refreshRunsList(pid);
        await openRunDetail(pid, rid);
      }
    });
  } catch (e) {
    toast(e.message, "error");
  }
}

async function confirmRemoveOrphanRunQuestions(pid, rid) {
  try {
    const res = await API.syncRunQuestions(pid, rid, { remove_orphans: true });
    closeModal();
    toast(`Sync completata: +${res.added || 0}, rimosse ${res.removed || 0} domande`, "success");
    await refreshRunsList(pid);
    await openRunDetail(pid, rid);
  } catch (e) {
    toast(e.message, "error");
  }
}

async function keepOrphanRunQuestions(pid, rid, added, orphanCount) {
  closeModal();
  toast(`Sync completata: +${added || 0}; mantenute ${orphanCount || 0} domande solo nella run`, "info");
  await refreshRunsList(pid);
  await openRunDetail(pid, rid);
}

// ── Clear / Delete Actions ──────────────────────────────────────────────────

async function clearResultEvaluation(pid, rid, resultId) {
  if (!confirm("Sei sicuro di voler rimuovere la valutazione per questa domanda?")) return;
  try {
    const res = await fetch(`/api/projects/${pid}/runs/${rid}/results/${resultId}/evaluation`, {
      method: "DELETE",
      headers: { "Content-Type": "application/json" }
    });
    if (!res.ok) {
      const data = await res.json();
      toast(data.error || "Errore nella rimozione della valutazione", "error");
      return;
    }
    toast("Valutazione rimossa", "success");
    await openRunDetail(pid, rid);
  } catch (e) {
    toast("Errore di rete", "error");
  }
}

async function clearResultGeneratedAnswer(pid, rid, resultId) {
  if (!confirm("Sei sicuro di voler rimuovere la risposta generata? ATTENZIONE: Questo eliminerà anche la relativa valutazione per questa domanda.")) return;
  try {
    const res = await fetch(`/api/projects/${pid}/runs/${rid}/results/${resultId}/answer`, {
      method: "DELETE",
      headers: { "Content-Type": "application/json" }
    });
    if (!res.ok) {
      const data = await res.json();
      toast(data.error || "Errore nella rimozione della risposta generata", "error");
      return;
    }
    toast("Risposta e valutazione rimosse", "success");
    await openRunDetail(pid, rid);
  } catch (e) {
    toast("Errore di rete", "error");
  }
}

async function removeResultFromRun(pid, rid, resultId) {
  if (!confirm("Sei sicuro di voler rimuovere questa domanda dalla list della run? (Verrà eliminata per sempre da questa esecuzione).")) return;
  try {
    const res = await fetch(`/api/projects/${pid}/runs/${rid}/results/${resultId}`, {
      method: "DELETE",
      headers: { "Content-Type": "application/json" }
    });
    if (!res.ok) {
      const data = await res.json();
      toast(data.error || "Errore nella rimozione della query", "error");
      return;
    }
    toast("Domanda rimossa dalla run", "success");
    await refreshRunsList(pid);
    await openRunDetail(pid, rid);
  } catch (e) {
    toast("Errore di rete", "error");
  }
}

--- END OF FILE: app/static/js/views/runs.js ---
----------------------------------------

--- START OF FILE: test/test_patch_step1.py ---



--- END OF FILE: test/test_patch_step1.py ---
----------------------------------------

