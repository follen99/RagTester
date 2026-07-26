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
        # Il sentinella -1 (valutazione fallita) è un valore mancante, non un punteggio:
        # lo azzeriamo a None in place così aggregati, dati per-domanda e ri-aggregazione
        # lato JS lo escludono in modo coerente con gli altri export.
        for k in quality_keys:
            if ev.get(k) is not None and ev[k] < 0:
                ev[k] = None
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