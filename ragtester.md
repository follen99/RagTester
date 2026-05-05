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

