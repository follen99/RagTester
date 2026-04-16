# Project Context: RagTester

================================================================================
### PROJECT STRUCTURE ###
================================================================================

> Total Size: 164.03 KB | Est. Tokens: ~41,992
📁 RagTester/
└── 📁 app/ (100.0% | ~42.0k t)
    ├── 📄 database.py (3.5% | ~1.5k t)
    ├── 📁 routes/ (12.9% | ~5.4k t)
    │   ├── 📄 compare.py (1.4% | ~582t)
    │   ├── 📄 dataset.py (5.4% | ~2.3k t)
    │   └── 📄 runs.py (6.1% | ~2.6k t)
    ├── 📁 services/ (60.4% | ~25.4k t)
    │   ├── 📄 benchmark_report.py (25.8% | ~10.8k t)
    │   ├── 📄 evaluator.py (3.2% | ~1.3k t)
    │   ├── 📄 question_gen.py (2.4% | ~990t)
    │   ├── 📄 rag_benchmark_report.py (25.8% | ~10.8k t)
    │   └── 📄 runner.py (3.3% | ~1.4k t)
    └── 📁 static/ (23.2% | ~9.7k t)
        └── 📁 js/ (23.2% | ~9.7k t)
            └── 📁 views/ (23.2% | ~9.7k t)
                ├── 📄 compare.js (2.3% | ~965t)
                ├── 📄 dataset.js (9.6% | ~4.0k t)
                └── 📄 runs.js (11.3% | ~4.7k t)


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
    started_at       TEXT,
    completed_at     TEXT,
    created_at       TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now'))
);

CREATE TABLE IF NOT EXISTS run_results (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id              INTEGER NOT NULL REFERENCES runs(id) ON DELETE CASCADE,
    golden_item_id      INTEGER REFERENCES golden_items(id) ON DELETE SET NULL,
    category            TEXT NOT NULL DEFAULT 'standard',
    query               TEXT NOT NULL,
    expected_answer     TEXT NOT NULL,
    generated_answer    TEXT,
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

import argparse
import json
import math
import os
import sys
from pathlib import Path
from datetime import datetime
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
    results = [r for r in run.get("results", []) if r.get("status") == "success"]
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
.card-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(260px, 1fr)); gap: 16px; }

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

    now_str = datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC")
    n_runs = len(runs)

    # ── Per-question merged table data ──
    # Build question list (union, by query text)
    all_questions = []
    seen_q = set()
    for run in runs:
        for r in run.get("results", []):
            q = r.get("query", "")
            if q not in seen_q:
                seen_q.add(q)
                all_questions.append(q)

    # Map: query -> run_index -> result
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
            <span class="k">CPU</span><span class="v">{hw.get('cpu_model','—')}</span>
            <span class="k">GPU</span><span class="v">{hw.get('gpu_model','—')}</span>
            <span class="k">RAM</span><span class="v">{hw.get('ram_total','—')}</span>
            <span class="k">Timestamp</span><span class="v">{ts}</span>
          </div>
          <div class="chip-row">{chips}</div>
        </div>"""

    # 2. Summary table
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

    # 3. Per-question table
    q_rows = ""
    for qi, q in enumerate(all_questions):
        results_for_q = q_map[q]
        q_short = q if len(q) <= 80 else q[:77] + "…"

        # collect quality scores across runs for this question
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

    # ── Chart data as JS ──
    labels_js = json.dumps(short_labels)
    ev_labels_js = json.dumps(ev_labels)

    def agg_array(key):
        return json.dumps([a.get(key) for a in aggs])

    # Per-question quality per run (for line chart)
    q_labels_js = json.dumps([f"Q{i+1}" for i in range(len(all_questions))])
    q_quality_datasets = []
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
        q_quality_datasets.append({
            "label": short_labels[ri],
            "data": per_q,
            "borderColor": f"PALETTE[{ri % 8}]",
            "backgroundColor": f"PALETTE_ALPHA_({ri % 8}_,_0.12)",
            "tension": 0.35,
            "pointRadius": 4,
            "pointHoverRadius": 6,
            "fill": False,
            "spanGaps": True,
        })

    # Serialize datasets carefully
    def make_line_dataset(ri, data):
        return (f'{{"label":{json.dumps(short_labels[ri])},'
                f'"data":{json.dumps(data)},'
                f'"borderColor":PALETTE[{ri%8}],'
                f'"backgroundColor":PALETTE_ALPHA({ri%8},0.12),'
                f'"tension":0.35,"pointRadius":4,"pointHoverRadius":6,"fill":false,"spanGaps":true}}')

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
        q_datasets_js_parts.append(make_line_dataset(ri, per_q))
    q_datasets_js = "[" + ",".join(q_datasets_js_parts) + "]"

    # Radar data (per run, 4 metrics)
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

    # Latency vs quality scatter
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

    # Token/s per question
    tps_datasets_parts = []
    for ri, run in enumerate(runs):
        per_q = []
        for q in all_questions:
            r = q_map[q][ri]
            per_q.append(r.get("tokens_per_sec") if r else None)
        tps_datasets_parts.append(make_line_dataset(ri, per_q))
    tps_datasets_js = "[" + ",".join(tps_datasets_parts) + "]"

    # Per-category (if category field present)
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

    # Per-question table header for runs
    pq_run_headers = "".join(f'<th>{short_labels[i]} <small style="font-size:.65rem">(quality · lat · tps)</small></th>' for i in range(n_runs))

    # Pre-compute conditional chart JavaScript code
    cat_bar_chart_js = ""
    cat_tab_button = ""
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
    else:
        cat_tab_panel = ""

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
    <span class="subtitle">Generated {now_str} &nbsp;·&nbsp; {n_runs} run{'s' if n_runs!=1 else ''} compared</span>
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
  RAG Benchmark Report · {now_str} · {n_runs} model{'s' if n_runs!=1 else ''} evaluated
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

// ── Bar Quality — placeholder canvas, filled by IIFE below ──
// (see re-render block at bottom)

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

{"// ── Bar by Category ──" if len(categories) > 1 else ""}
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

// Fix barQuality — re-render with correct data
(function() {{
  const existing = Chart.getChart('barQuality');
  if (existing) existing.destroy();
  const rawByRun = [{",".join(f"[{','.join(str(a.get(f'avg_{k}') or 0) for k in ev_keys)}]" for a in aggs)}];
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
from .llm_client import get_llm_client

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

Return ONLY this JSON object, no text before or after:
{{"answer_correctness": 0, "context_relevance": 0, "faithfulness": 0, "answer_relevance": 0}}
"""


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


def _evaluate_single(item: dict, settings: dict[str, str]) -> dict | None:
    contexts = item.get("retrieved_contexts") or []
    if isinstance(contexts, str):
        try:
            contexts = json.loads(contexts)
        except Exception:
            contexts = [contexts]
    contexts_text = "\n".join(str(c) for c in contexts) if contexts else "No contexts retrieved"

    prompt = _EVAL_PROMPT.format(
        query=item.get("query", ""),
        expected_answer=item.get("expected_answer", ""),
        generated_answer=item.get("generated_answer", ""),
        contexts=contexts_text,
    )

    temperature = float(settings.get("eval_temperature", "0.2"))
    client = get_llm_client(settings, role="evaluator")

    try:
        raw = client.generate(prompt, temperature=temperature)
        parsed = _extract_json(raw)
        if not parsed:
            logger.warning("Could not parse evaluation JSON: %s", raw[:200])
            return None

        result = {
            "answer_correctness": max(0, min(100, int(parsed.get("answer_correctness", 0)))),
            "context_relevance":  max(0, min(100, int(parsed.get("context_relevance", 0)))),
            "faithfulness":       max(0, min(100, int(parsed.get("faithfulness", 0)))),
            "answer_relevance":   max(0, min(100, int(parsed.get("answer_relevance", 0)))),
        }
        return result
    except Exception as exc:
        logger.error("Evaluation error: %s", exc)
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
               WHERE rr.run_id = ? AND rr.status = 'success' AND e.id IS NULL""",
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

--- START OF FILE: app/services/question_gen.py ---

"""
Generates question/answer pairs from document content using an LLM.
Returns a list of dicts: {query, expected_answer, source_file, category}.
"""
from __future__ import annotations

import json
import logging
import re

from .llm_client import get_llm_client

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
        raw = client.generate(prompt, temperature=0.7)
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

--- START OF FILE: app/services/rag_benchmark_report.py ---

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

import argparse
import json
import math
import os
import sys
from pathlib import Path
from datetime import datetime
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
    results = [r for r in run.get("results", []) if r.get("status") == "success"]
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
.card-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(260px, 1fr)); gap: 16px; }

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

    now_str = datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC")
    n_runs = len(runs)

    # ── Per-question merged table data ──
    # Build question list (union, by query text)
    all_questions = []
    seen_q = set()
    for run in runs:
        for r in run.get("results", []):
            q = r.get("query", "")
            if q not in seen_q:
                seen_q.add(q)
                all_questions.append(q)

    # Map: query -> run_index -> result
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
            <span class="k">CPU</span><span class="v">{hw.get('cpu_model','—')}</span>
            <span class="k">GPU</span><span class="v">{hw.get('gpu_model','—')}</span>
            <span class="k">RAM</span><span class="v">{hw.get('ram_total','—')}</span>
            <span class="k">Timestamp</span><span class="v">{ts}</span>
          </div>
          <div class="chip-row">{chips}</div>
        </div>"""

    # 2. Summary table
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

    # 3. Per-question table
    q_rows = ""
    for qi, q in enumerate(all_questions):
        results_for_q = q_map[q]
        q_short = q if len(q) <= 80 else q[:77] + "…"

        # collect quality scores across runs for this question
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

    # ── Chart data as JS ──
    labels_js = json.dumps(short_labels)
    ev_labels_js = json.dumps(ev_labels)

    def agg_array(key):
        return json.dumps([a.get(key) for a in aggs])

    # Per-question quality per run (for line chart)
    q_labels_js = json.dumps([f"Q{i+1}" for i in range(len(all_questions))])
    q_quality_datasets = []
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
        q_quality_datasets.append({
            "label": short_labels[ri],
            "data": per_q,
            "borderColor": f"PALETTE[{ri % 8}]",
            "backgroundColor": f"PALETTE_ALPHA_({ri % 8}_,_0.12)",
            "tension": 0.35,
            "pointRadius": 4,
            "pointHoverRadius": 6,
            "fill": False,
            "spanGaps": True,
        })

    # Serialize datasets carefully
    def make_line_dataset(ri, data):
        return (f'{{"label":{json.dumps(short_labels[ri])},'
                f'"data":{json.dumps(data)},'
                f'"borderColor":PALETTE[{ri%8}],'
                f'"backgroundColor":PALETTE_ALPHA({ri%8},0.12),'
                f'"tension":0.35,"pointRadius":4,"pointHoverRadius":6,"fill":false,"spanGaps":true}}')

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
        q_datasets_js_parts.append(make_line_dataset(ri, per_q))
    q_datasets_js = "[" + ",".join(q_datasets_js_parts) + "]"

    # Radar data (per run, 4 metrics)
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

    # Latency vs quality scatter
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

    # Token/s per question
    tps_datasets_parts = []
    for ri, run in enumerate(runs):
        per_q = []
        for q in all_questions:
            r = q_map[q][ri]
            per_q.append(r.get("tokens_per_sec") if r else None)
        tps_datasets_parts.append(make_line_dataset(ri, per_q))
    tps_datasets_js = "[" + ",".join(tps_datasets_parts) + "]"

    # Per-category (if category field present)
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

    # Per-question table header for runs
    pq_run_headers = "".join(f'<th>{short_labels[i]} <small style="font-size:.65rem">(quality · lat · tps)</small></th>' for i in range(n_runs))

    # Pre-compute conditional chart JavaScript code
    cat_bar_chart_js = ""
    cat_tab_button = ""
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
    else:
        cat_tab_panel = ""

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
    <span class="subtitle">Generated {now_str} &nbsp;·&nbsp; {n_runs} run{'s' if n_runs!=1 else ''} compared</span>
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
  RAG Benchmark Report · {now_str} · {n_runs} model{'s' if n_runs!=1 else ''} evaluated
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

// ── Bar Quality — placeholder canvas, filled by IIFE below ──
// (see re-render block at bottom)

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

{"// ── Bar by Category ──" if len(categories) > 1 else ""}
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

// Fix barQuality — re-render with correct data
(function() {{
  const existing = Chart.getChart('barQuality');
  if (existing) existing.destroy();
  const rawByRun = [{",".join(f"[{','.join(str(a.get(f'avg_{k}') or 0) for k in ev_keys)}]" for a in aggs)}];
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


--- END OF FILE: app/services/rag_benchmark_report.py ---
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

import httpx

from ..database import get_db

logger = logging.getLogger(__name__)

_OPENAI_CHAT_PATH = "/v1/chat/completions"
_CUSTOM_CHAT_PATH = "/api/chat"


async def _query_rag(endpoint: str, query: str, timeout: int = 60) -> tuple[str, list[str], float]:
    """
    Query RAG endpoint. Tries OpenAI-compatible format first, then custom.
    Returns (answer, contexts, latency_sec).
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
                return answer, contexts, time.monotonic() - start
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
            return answer, contexts, time.monotonic() - start
        except Exception as exc:
            return f"ERROR: {exc}", [], time.monotonic() - start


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
            "SELECT * FROM run_results WHERE run_id = ? AND status = 'pending'",
            (run_id,),
        ).fetchall()

    if not pending:
        logger.info("No pending items for run %d", run_id)
        _mark_run_complete(run_id)
        return

    logger.info("Run %d: %d pending items against %s", run_id, len(pending), endpoint)
    _set_run_status(run_id, "running")

    total = len(pending)
    for i, row in enumerate(pending):
        answer, contexts, latency = await _query_rag(endpoint, row["query"])
        scores = _parse_retrieval_scores(contexts)
        token_count = len(answer.split())
        status = "error" if answer.startswith("ERROR") else "success"

        with get_db() as conn:
            conn.execute(
                """UPDATE run_results SET
                    generated_answer = ?, retrieved_contexts = ?, latency_sec = ?,
                    status = ?, n_retrieved = ?, retrieval_scores = ?, output_token_count = ?
                WHERE id = ?""",
                (answer, json.dumps(contexts, ensure_ascii=False), latency, status,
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
    from datetime import datetime, timezone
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
        # export_run_json deve ritornare un dict puro (non una Response Flask).
        # Vedere Nota 1 in fondo al documento.
        run_dict = export_run_json(rid, include_evaluations=True)
        if run_dict:
            # _source_file è obbligatorio: run_label() lo usa come fallback
            # se run_metadata.rag_model è assente. Accesso diretto (non .get()),
            # genera KeyError se mancante. Vedere Nota 2.
            run_dict['_source_file'] = f"run_{rid}.json"
            runs_data.append(run_dict)

    if len(runs_data) < 2:
        return jsonify({'error': 'Dati insufficienti per il confronto'}), 400

    # build_html chiama internamente enrich_run e aggregate_run.
    # Passare i dict raw con _source_file aggiunto è sufficiente. Vedere Nota 3.
    html_content = build_html(runs_data)

    return Response(html_content, mimetype='text/html')


--- END OF FILE: app/routes/compare.py ---
----------------------------------------

--- START OF FILE: app/routes/dataset.py ---

from __future__ import annotations

import threading
from uuid import uuid4

from flask import Blueprint, jsonify, request, current_app

from ..database import get_db
from ..services.doc_parser import parse_document, SUPPORTED_EXTENSIONS
from ..services.question_gen import generate_questions_from_document
from ..services.exporter import export_golden_dataset_json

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

# Simple in-memory job tracker (per process)
_gen_jobs: dict[str, dict] = {}


@bp.post("/generate")
def generate_questions(project_id: int):
    data = request.json or {}
    doc_id = data.get("doc_id")
    n_questions = int(data.get("n_questions", 5))
    category_name = data.get("category_name", "standard")
    doc_scope = doc_id if doc_id is not None else "all"
    job_key = f"{project_id}_{doc_scope}_{uuid4().hex[:8]}"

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
    _gen_jobs[job_key] = {"status": "running", "added": 0, "error": None}

    def _run():
        total_added = 0
        try:
            for doc in docs:
                # Controlla se è stata richiesta la cancellazione prima del prossimo doc
                if _gen_jobs.get(job_key, {}).get("cancel_requested"):
                    _gen_jobs[job_key]["status"] = "cancelled"
                    return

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
            _gen_jobs[job_key] = {"status": "done", "added": total_added, "error": None}
        except Exception as exc:
            _gen_jobs[job_key] = {"status": "error", "added": total_added, "error": str(exc)}

    threading.Thread(target=_run, daemon=True).start()
    return jsonify({"job_key": job_key, "status": "running"}), 202

@bp.post("/generate/cancel/<path:job_key>")
def cancel_generation(project_id: int, job_key: str):
    if job_key in _gen_jobs:
        _gen_jobs[job_key]["cancel_requested"] = True
        return jsonify({"status": "cancelling"})
    return jsonify({"error": "Job not found"}), 404

@bp.get("/generate/status/<path:job_key>")
def generation_status(project_id: int, job_key: str):
    job = _gen_jobs.get(job_key)
    if not job:
        return jsonify({"status": "unknown", "error": "Job not found or expired"}), 404
    return jsonify(job)


# ── Export ────────────────────────────────────────────────────────────────────

@bp.get("/export")
def export_dataset(project_id: int):
    data = export_golden_dataset_json(project_id)
    return jsonify(data)


--- END OF FILE: app/routes/dataset.py ---
----------------------------------------

--- START OF FILE: app/routes/runs.py ---

from __future__ import annotations

import asyncio
import json
import threading

from flask import Blueprint, jsonify, request

from ..database import get_db
from ..services.runner import run_tests_for_run
from ..services.evaluator import evaluate_run
from ..services.exporter import export_run_json

bp = Blueprint("runs", __name__, url_prefix="/api/projects/<int:project_id>/runs")

# Progress tracker: run_id -> {total, done, current_query, status}
_run_progress: dict[int, dict] = {}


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

        # Load golden items
        golden_items = conn.execute(
            "SELECT * FROM golden_items WHERE project_id = ? ORDER BY id",
            (project_id,),
        ).fetchall()

        if not golden_items:
            return jsonify({"error": "No golden items in dataset"}), 400

        cur = conn.execute(
            """INSERT INTO runs (project_id, version_id, name, status, rag_model,
               embedding_model, top_k, endpoint)
               VALUES (?, ?, ?, 'pending', ?, ?, ?, ?)""",
            (project_id, version_id, name, rag_model, embedding_model, top_k, endpoint),
        )
        run_id = cur.lastrowid

        # Pre-populate run_results as pending
        for item in golden_items:
            conn.execute(
                """INSERT INTO run_results
                   (run_id, golden_item_id, category, query, expected_answer)
                   VALUES (?, ?, ?, ?, ?)""",
                (run_id, item["id"], item["category"], item["query"], item["expected_answer"]),
            )

    return jsonify({"id": run_id}), 201


@bp.post("/<int:run_id>/execute")
def execute_run(project_id: int, run_id: int):
    if _run_progress.get(run_id, {}).get("status") == "running":
        return jsonify({"error": "Run already in progress"}), 409

    data = request.json or {}
    mode = data.get("mode", "resume") # 'resume', 'append', o 'overwrite'

    with get_db() as conn:
        if mode == "overwrite":
            # Elimina le valutazioni esistenti e resetta lo stato dei risultati
            conn.execute("DELETE FROM evaluations WHERE result_id IN (SELECT id FROM run_results WHERE run_id = ?)", (run_id,))
            conn.execute("""UPDATE run_results SET status = 'pending', generated_answer = NULL, 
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

    _run_progress[run_id] = {"total": 0, "done": 0, "current_query": "", "status": "starting", "cancel_requested": False}

    def _progress(done, total, query, status):
        _run_progress[run_id].update({"total": total, "done": done, "current_query": query, "status": "running"})
        return not _run_progress[run_id].get("cancel_requested", False)

    def _run():
        try:
            asyncio.run(run_tests_for_run(run_id, progress_callback=_progress))
            if not _run_progress[run_id].get("cancel_requested"):
                _run_progress[run_id]["status"] = "done"
            else:
                _run_progress[run_id]["status"] = "cancelled"
        except Exception as exc:
            _run_progress[run_id] = {"status": "error", "error": str(exc)}

    threading.Thread(target=_run, daemon=True).start()
    return jsonify({"status": "started"}), 202

@bp.post("/<int:run_id>/execute/cancel")
def cancel_run(project_id: int, run_id: int):
    if run_id in _run_progress:
        _run_progress[run_id]["cancel_requested"] = True
    return jsonify({"status": "cancelling"})

@bp.post("/<int:run_id>/evaluate")
def evaluate(project_id: int, run_id: int):
    eval_key = f"eval_{run_id}"
    if _run_progress.get(eval_key, {}).get("status") == "running":
        return jsonify({"error": "Evaluation already in progress"}), 409

    data = request.json or {}
    mode = data.get("mode", "resume")

    with get_db() as conn:
        if mode == "overwrite":
            conn.execute("DELETE FROM evaluations WHERE result_id IN (SELECT id FROM run_results WHERE run_id = ?)", (run_id,))

    settings = _get_settings()
    _run_progress[eval_key] = {"total": 0, "done": 0, "status": "starting", "cancel_requested": False}

    def _progress(done, total, query):
        _run_progress[eval_key].update({"total": total, "done": done, "status": "running"})
        return not _run_progress[eval_key].get("cancel_requested", False)

    def _run():
        try:
            evaluate_run(run_id, settings, progress_callback=_progress)
            if not _run_progress[eval_key].get("cancel_requested"):
                _run_progress[eval_key]["status"] = "done"
            else:
                _run_progress[eval_key]["status"] = "cancelled"
        except Exception as exc:
            _run_progress[eval_key] = {"status": "error", "error": str(exc)}

    threading.Thread(target=_run, daemon=True).start()
    return jsonify({"status": "started"}), 202

@bp.post("/<int:run_id>/evaluate/cancel")
def cancel_evaluate(project_id: int, run_id: int):
    eval_key = f"eval_{run_id}"
    if eval_key in _run_progress:
        _run_progress[eval_key]["cancel_requested"] = True
    return jsonify({"status": "cancelling"})


@bp.get("/<int:run_id>/progress")
def run_progress(project_id: int, run_id: int):
    run_p = _run_progress.get(run_id, {})
    eval_p = _run_progress.get(f"eval_{run_id}", {})
    return jsonify({"run": run_p, "eval": eval_p})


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

    items = []
    for r in results:
        d = dict(r)
        d["retrieved_contexts"] = _parse_json_field(d.get("retrieved_contexts"))
        d["retrieval_scores"] = _parse_json_field(d.get("retrieval_scores"))
        items.append(d)

    return jsonify({"run": dict(run), "results": items})


@bp.get("/<int:run_id>/summary")
def run_summary(project_id: int, run_id: int):
    with get_db() as conn:
        stats = conn.execute(
            """SELECT
                AVG(e.answer_correctness) as avg_correctness,
                AVG(e.context_relevance) as avg_relevance,
                AVG(e.faithfulness) as avg_faithfulness,
                AVG(e.answer_relevance) as avg_answer_relevance,
                AVG(rr.latency_sec) as avg_latency,
                COUNT(e.id) as evaluated_count,
                COUNT(rr.id) as total_count
               FROM run_results rr
               LEFT JOIN evaluations e ON e.result_id = rr.id
               WHERE rr.run_id = ?""",
            (run_id,),
        ).fetchone()
    return jsonify(dict(stats))


@bp.get("/<int:run_id>/export")
def export_run(project_id: int, run_id: int):
    include_eval = request.args.get("evaluated", "false").lower() == "true"
    data = export_run_json(run_id, include_evaluations=include_eval)
    return jsonify(data)


@bp.delete("/<int:run_id>")
def delete_run(project_id: int, run_id: int):
    with get_db() as conn:
        conn.execute("DELETE FROM runs WHERE id = ? AND project_id = ?", (run_id, project_id))
    return jsonify({"ok": True})


--- END OF FILE: app/routes/runs.py ---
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
    const iframe = document.createElement('iframe');
    iframe.className = 'compare-iframe';
    iframe.sandbox = 'allow-scripts allow-same-origin';
    area.innerHTML = '';
    area.appendChild(iframe);

    iframe.contentDocument.open();
    iframe.contentDocument.write(html);
    iframe.contentDocument.close();

    // Chart.js è sincrono ma i canvas vengono disegnati dopo onload.
    // Delay 600ms necessario per auto-resize corretto. Vedere Nota 5.
    iframe.addEventListener('load', () => {
      setTimeout(() => {
        try {
          const h = iframe.contentDocument.body.scrollHeight;
          if (h > 100) iframe.style.height = h + 'px';
        } catch (e) {}
      }, 600);
    });

  } finally {
    updateCompareButton();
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
          statusEl.textContent = "Error: generation job not found or expired";
          toast("Generation job not found or expired", "error");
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

let _runPollHandle = null;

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
        const avgScore = r.evaluated_count > 0 ? "—" : "—";
        const askBtnText = r.success_count > 0 ? "Re-Ask" : "Ask";
        const evalBtnText = r.evaluated_count > 0 ? "Re-Evaluate" : "Evaluate";
        return `<tr>
          <td><b>${esc(r.name)}</b></td>
          <td class="text-mono" style="font-size:11px">${esc(r.rag_model || "—")}</td>
          <td class="text-mono">${r.success_count || 0}/${r.total_items || 0}</td>
          <td class="text-mono">${r.evaluated_count || 0}/${r.success_count || 0}</td>
          <td>—</td>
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
    });
    closeModal();
    toast("Run created", "success");
    await refreshRunsList(pid);
    // Auto-open detail
    await openRunDetail(pid, res.id);
  } catch (e) { toast(e.message, "error"); }
}

async function executeRun(pid, rid, overrideMode = null) {
  // Se non specifichiamo il mode, controlliamo lo stato della run prima
  if (!overrideMode) {
    const runData = await API.getRun(pid, rid);
    const run = runData.run;
    const hasResults = runData.results.some(r => r.status !== 'pending');
    
    if (hasResults && run.status !== 'running') {
      openModal(`
        <div class="modal-title">Ask RAG: Vuoi riprendere, aggiungere o sovrascrivere?</div>
        <p style="font-size: 14px; margin-bottom: 20px;">Questa run contiene già dei risultati. Cosa vuoi fare?</p>
        <div class="btn-row" style="flex-direction: column; gap: 10px;">
          <button class="btn-primary" style="width:100%" onclick="executeRun(${pid}, ${rid}, 'resume'); closeModal();">Resume (esegui solo i pending)</button>
          <button class="btn-secondary" style="width:100%" onclick="executeRun(${pid}, ${rid}, 'append'); closeModal();">Append (aggiungi nuovi dal dataset)</button>
          <button class="btn-danger" style="width:100%" onclick="if(confirm('Vuoi davvero sovrascrivere tutto perdendo i vecchi risultati?')) { executeRun(${pid}, ${rid}, 'overwrite'); closeModal(); }">Overwrite (cancella e rifai tutto)</button>
        </div>
      `);
      return;
    }
    overrideMode = 'resume';
  }

  try {
    await fetch(`/api/projects/${pid}/runs/${rid}/execute`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ mode: overrideMode })
    });
    toast("Run started", "info");
    await refreshRunsList(pid);
    await openRunDetail(pid, rid);
    _startRunPolling(pid, rid);
  } catch (e) { toast("Failed to execute run", "error"); }
}

async function startEvaluation(pid, rid, overrideMode = null) {
  if (!overrideMode) {
    const runData = await API.getRun(pid, rid);
    const hasEvals = runData.results.some(r => r.answer_correctness != null);
    
    if (hasEvals) {
      openModal(`
        <div class="modal-title">Re-Evaluate: Vuoi riprendere o sovrascrivere?</div>
        <p style="font-size: 14px; margin-bottom: 20px;">Questa run ha già delle valutazioni. Cosa vuoi fare?</p>
        <div class="btn-row" style="flex-direction: column; gap: 10px;">
          <button class="btn-primary" style="width:100%" onclick="startEvaluation(${pid}, ${rid}, 'resume'); closeModal();">Resume (valuta i mancanti)</button>
          <button class="btn-danger" style="width:100%" onclick="if(confirm('Vuoi davvero sovrascrivere tutte le valutazioni?')) { startEvaluation(${pid}, ${rid}, 'overwrite'); closeModal(); }">Overwrite (cancella e rivaluta tutto)</button>
        </div>
      `);
      return;
    }
    overrideMode = 'resume';
  }

  try {
    await fetch(`/api/projects/${pid}/runs/${rid}/evaluate`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ mode: overrideMode })
    });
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

function _startRunPolling(pid, rid) {
  if (_runPollHandle) _runPollHandle.stop();
  _runPollHandle = poll(async () => {
    const prog = await API.getRunProgress(pid, rid);
    const rp = prog.run || {};
    _updateProgressUI(rid, rp, "run");
    if (rp.status === "done" || rp.status === "error") {
      await refreshRunsList(pid);
      await openRunDetail(pid, rid);
      return true;
    }
    return false;
  }, 1200);
}

function _startEvalPolling(pid, rid) {
  const key = `eval_${rid}`;
  const poller = poll(async () => {
    const prog = await API.getRunProgress(pid, rid);
    const ep = prog.eval || {};
    _updateProgressUI(rid, ep, "eval");
    if (ep.status === "done" || ep.status === "error") {
      await refreshRunsList(pid);
      await openRunDetail(pid, rid);
      poller.stop();
      return true;
    }
    return false;
  }, 1500);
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
  const endpoint = type === 'run' ? `/api/projects/${_currentPid}/runs/${rid}/execute/cancel` : `/api/projects/${_currentPid}/runs/${rid}/evaluate/cancel`;
  try {
    await fetch(endpoint, { method: 'POST' });
    toast("Stopping...", "info");
  } catch(e) {}
}

// ── Run detail ────────────────────────────────────────────────────────────────

async function openRunDetail(pid, rid) {
  const [runData, summary] = await Promise.all([
    API.getRun(pid, rid),
    API.getRunSummary(pid, rid),
  ]);
  const { run, results } = runData;
  const wrap = document.getElementById("run-detail-wrap");

  const hasEvals = results.some(r => r.answer_correctness != null);
  const isRunning = run.status === "running";
  const isComplete = run.status === "completed";
  
  const askBtnText = results.some(r => r.status !== 'pending') ? "Re-Ask" : "Ask";
  const evalBtnText = hasEvals ? "Re-Evaluate" : "Evaluate";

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
          <button class="btn-secondary btn-sm" onclick="exportRunData(${pid}, ${rid}, false)">Export</button>
          ${hasEvals ? `<button class="btn-secondary btn-sm" onclick="exportRunData(${pid}, ${rid}, true)">Export+Eval</button>` : ""}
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

      <!-- Summary metrics (shown when evaluated) -->
      ${hasEvals ? _renderSummaryMetrics(summary) : ""}

      <!-- Results table -->
      <div id="results-table-${rid}">
        ${_renderResultsTable(results, hasEvals)}
      </div>
    </div>
  `;

  if (isRunning) _startRunPolling(pid, rid);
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

function _renderResultsTable(results, hasEvals) {
  if (!results.length) return '<div class="empty-state">No results yet</div>';
  return `<table class="data-table">
    <thead>
      <tr>
        <th>#</th><th>Query</th><th>Ask</th><th>Eval</th><th>Latency</th><th>Actions</th>
      </tr>
    </thead>
    <tbody>
      ${results.map((r, i) => `
        <tr>
          <td class="text-mono text-muted">${i + 1}</td>
          <td class="col-query"><span class="truncate" style="max-width:260px" title="${esc(r.query)}">${esc(r.query)}</span></td>
          <td>${getIcon(r.status, 'ask')}</td>
          <td>${getIcon(r.answer_correctness != null ? 'success' : 'pending', 'eval')}</td>
          <td class="text-mono">${r.latency_sec != null ? r.latency_sec.toFixed(2) + "s" : "—"}</td>
          <td><button class="btn-secondary btn-sm" onclick="toggleResultDetail(${r.id})">Detail</button></td>
        </tr>
        <tr id="detail-${r.id}" style="display:none">
          <td colspan="6" style="padding:0">
            ${_renderResultDetail(r, hasEvals)}
          </td>
        </tr>
      `).join("")}
    </tbody>
  </table>`;
}

function _renderResultDetail(r, hasEvals) {
  const contexts = Array.isArray(r.retrieved_contexts) ? r.retrieved_contexts : [];
  
  const getBarColor = (val) => {
    if (val <= 40) return 'var(--red)';
    if (val <= 75) return 'var(--yellow)';
    return 'var(--green)';
  };

  const renderBar = (label, val) => {
    if (val == null) return "";
    const color = getBarColor(val);
    return `
      <div class="bar-row">
        <div class="bar-label">${label}</div>
        <div class="bar-track"><div class="bar-fill" style="width:${val}%; background:${color}"></div></div>
        <div class="bar-val">${Math.round(val)}</div>
      </div>
    `;
  };

  return `<div class="result-row-expanded">
    <div style="display:grid;grid-template-columns:1fr 1fr;gap:24px;margin-bottom:16px">
      <div>
        <div class="label">Expected Answer</div>
        <div class="value" style="font-size:13px; line-height:1.5">${esc(r.expected_answer)}</div>
      </div>
      <div>
        <div class="label">Generated Answer</div>
        <div class="value" style="font-size:13px; line-height:1.5">${esc(r.generated_answer || "—")}</div>
      </div>
    </div>
    
    <div style="margin-top:16px; border-top: 1px solid var(--border); padding-top:12px">
      <div class="label" style="margin-bottom:2px">Retrieved Contexts: ${contexts.length}</div>
      <div class="text-muted" style="font-style:italic; font-size:11px">Per i dettagli dei contesti e raw data, usa l'Export JSON</div>
    </div>

    ${hasEvals && r.answer_correctness != null ? `
      <div class="eval-bars-grid">
        ${renderBar("Correctness", r.answer_correctness)}
        ${renderBar("Ctx Relevance", r.context_relevance)}
        ${renderBar("Faithfulness", r.faithfulness)}
        ${renderBar("Ans Relevance", r.answer_relevance)}
      </div>
      <div style="margin-top:8px; font-size:10px; color:var(--text-3); font-family:var(--mono);">
        Evaluated by: ${esc(r.evaluator_model || "—")}
      </div>` : ""}
  </div>`;
}

function toggleResultDetail(resultId) {
  const row = document.getElementById(`detail-${resultId}`);
  if (!row) return;
  row.style.display = row.style.display === "none" ? "table-row" : "none";
}

async function exportRunData(pid, rid, withEval) {
  const data = await API.exportRun(pid, rid, withEval);
  downloadJson(data, `run_${rid}${withEval ? "_evaluated" : ""}.json`);
}


--- END OF FILE: app/static/js/views/runs.js ---
----------------------------------------

