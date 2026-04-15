# Project Context: RagTester

> **[LIGHT MODE]** Questo file è stato generato in modalità risparmio token: vengono incluse solo le firme dei metodi/funzioni e i commenti iniziali dei file. Il corpo del codice è omesso. Se hai bisogno di approfondire un file, una classe o un metodo specifico, chiedi all'utente di fornire la porzione di codice completa.

### PROJECT STRUCTURE

> Total Size (raw): 76.56 KB | Est. Tokens (light): ~19,600
📁 RagTester/
├── 📄 .gitignore (0.3% | ~50t)
├── 📄 README.md (0.5% | ~89t)
├── 📁 app/ (147.2% | ~28.8k t)
│   ├── 📄 __init__.py (2.5% | ~483t)
│   ├── 📄 database.py (6.2% | ~1.2k t)
│   ├── 📁 routes/ (26.5% | ~5.2k t)
│   │   ├── 📄 dataset.py (9.6% | ~1.9k t)
│   │   ├── 📄 projects.py (3.9% | ~771t)
│   │   ├── 📄 runs.py (10.0% | ~2.0k t)
│   │   └── 📄 settings.py (3.0% | ~580t)
│   ├── 📁 services/ (28.9% | ~5.7k t)
│   │   ├── 📄 doc_parser.py (2.1% | ~403t)
│   │   ├── 📄 evaluator.py (6.6% | ~1.3k t)
│   │   ├── 📄 exporter.py (4.9% | ~956t)
│   │   ├── 📄 llm_client.py (4.1% | ~799t)
│   │   ├── 📄 question_gen.py (4.2% | ~814t)
│   │   └── 📄 runner.py (7.2% | ~1.4k t)
│   ├── 📁 static/ (80.3% | ~15.7k t)
│   │   ├── 📁 css/ (22.3% | ~4.4k t)
│   │   │   └── 📄 main.css (22.3% | ~4.4k t)
│   │   └── 📁 js/ (58.0% | ~11.4k t)
│   │       ├── 📄 api.js (4.0% | ~791t)
│   │       ├── 📄 app.js (7.0% | ~1.4k t)
│   │       ├── 📄 ui.js (4.4% | ~872t)
│   │       └── 📁 views/ (42.5% | ~8.3k t)
│   │           ├── 📄 dataset.js (13.0% | ~2.5k t)
│   │           ├── 📄 projects.js (2.7% | ~523t)
│   │           ├── 📄 runs.js (17.4% | ~3.4k t)
│   │           └── 📄 settings.js (9.5% | ~1.9k t)
│   └── 📁 templates/ (2.8% | ~544t)
│       └── 📄 index.html (2.8% | ~544t)
├── 📁 data/ (83.6% | ~16.4k t)
│   └── 🗄️ rag_tester.db (83.6% | ~16.4k t)
├── 📁 doc/ (170.3% | ~33.4k t)
│   ├── 📄 RagTester-full.md (165.2% | ~32.4k t)
│   └── 📄 where2find.md (5.1% | ~994t)
├── 📄 requirements.txt (0.1% | ~18t)
└── 📄 run.py (0.1% | ~17t)


### FILE CONTENTS (LIGHT — signatures only)

> FILE: .gitignore
.venv/
venv/
ENV/
env/
.env
__pycache__/
*.py[cod]
*$py.class
*.so
.Python
build/
develop-eggs/
dist/
downloads/
eggs/
.eggs/
lib/
lib64/
parts/
sdist/
... (19 more lines hidden - Light Mode Fallback)
> FILE: README.md
# RAG Tester
## Setup
# 1. Installa dipendenze
# 2. Configura l'ambiente
# Edita .env con i tuoi valori
# 3. Avvia
# → http://localhost:5000
## Struttura
## Flusso di lavoro
### 1. Crea un progetto
### 2. Carica documenti e genera il Golden Dataset
### 3. Crea ed esegui una Run
### 4. Valuta
## Provider LLM
## Aggiungere supporto PDF
## Estendibilità
> FILE: requirements.txt
flask>=3.0
python-dotenv>=1.0
httpx>=0.27
tqdm>=4.66
google-genai>=1.0
> FILE: run.py
#!/usr/bin/env python3
"""Entry point — run with: python run.py"""
> FILE: app/__init__.py
def create_app() -> Flask: ...
def _seed_settings_from_env() -> None: ...
    """Write .env values into settings table (only if the DB value is empty)."""
> FILE: app/database.py
"""
SQLite database layer — zero-ORM, just sqlite3 + a thin context manager.
All schema migrations live in SCHEMA_SQL at the bottom of this file.
"""

def get_db(): ...
def init_db() -> None: ...
> FILE: app/services/doc_parser.py
"""
Document parser.
Currently supports Markdown and plain text.
Easy to extend: add a new entry to PARSERS dict.
"""

def parse_document(filename: str, raw_bytes: bytes) -> str: ...
    """Extract plain text from uploaded document bytes."""
def _parse_text(raw: bytes) -> str: ...
def _parse_markdown(raw: bytes) -> str: ...
def _parse_pdf(raw: bytes) -> str: ...
    """PDF support via pypdf (optional dependency)."""
> FILE: app/services/evaluator.py
"""
Evaluator service.
Uses an LLM-as-judge to score run results on 4 metrics (0-100 each).
Works with both Ollama and Google Gemini.
"""

def _extract_json(text: str) -> dict | None: ...
def _evaluate_single(item: dict, settings: dict[str, str]) -> dict | None: ...
def evaluate_run(run_id: int, settings: dict[str, str], progress_callback = None) -> None: ...
    """Evaluate all un-evaluated successful results for a run."""
> FILE: app/services/exporter.py
"""
Export service.
Converts DB records to the original JSON format used by run_tests.py / evaluate_tests.py.
"""

def export_run_json(run_id: int, include_evaluations: bool = False) -> dict: ...
    """Build the full run JSON matching the legacy format."""
def export_golden_dataset_json(project_id: int) -> list[dict]: ...
> FILE: app/services/llm_client.py
"""
LLM client abstraction.
Supports: Ollama (local) and Google Gemini (cloud).
Provider and model are resolved at call time from settings.
"""

class OllamaClient:
    def __init__(self, base_url: str, model: str): ...
    def generate(self, prompt: str, temperature: float = 0.7) -> str: ...
    def list_models(self) -> list[str]: ...
class GeminiClient:
    def __init__(self, api_key: str, model: str): ...
    def generate(self, prompt: str, temperature: float = 0.2) -> str: ...
    def list_models(self) -> list[str]: ...
def get_llm_client(settings: dict[str, str], role: str = 'default') -> OllamaClient | GeminiClient: ...
    """Build the right client based on settings."""
> FILE: app/services/question_gen.py
"""
Generates question/answer pairs from document content using an LLM.
Returns a list of dicts: {query, expected_answer, source_file, category}.
"""

def _extract_json_array(text: str) -> list[dict]: ...
    """Extract first JSON array from LLM output."""
def generate_questions_from_document(content: str, source_file: str, settings: dict[str, str], n_questions: int = 5) -> list[dict]: ...
    """Generate n_questions QA pairs from document content."""
> FILE: app/services/runner.py
"""
RAG runner service.
Queries a RAG endpoint (OpenAI-compatible /v1/chat/completions or custom /api/chat)
for each golden item and stores results in the DB.
"""

async def _query_rag(endpoint: str, query: str, timeout: int = 60) -> tuple[str, list[str], float]: ...
    """Query RAG endpoint. Tries OpenAI-compatible format first, then custom."""
def _extract_contexts_openai(data: dict) -> list[str]: ...
    """Extract context strings from an OpenAI-compatible response."""
def _parse_retrieval_scores(contexts: list[str]) -> list[float]: ...
async def run_tests_for_run(run_id: int, progress_callback = None) -> None: ...
    """Execute all pending golden items for a run."""
def _set_run_status(run_id: int, status: str) -> None: ...
def _mark_run_complete(run_id: int) -> None: ...
> FILE: app/templates/index.html
<!DOCTYPE html>
<html lang="it">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>RAG Tester</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;500&family=IBM+Plex+Sans:wght@300;400;500;600&display=swap" rel="stylesheet">
<link rel="stylesheet" href="/static/css/main.css" />
</head>
<body>
<div id="app">
<!-- Sidebar -->
<aside id="sidebar">
<div class="sidebar-header">
<div class="logo">
<span class="logo-icon">◈</span>
<span class="logo-text">RAG<b>tester</b></span>
</div>
<button id="btn-new-project" class="btn-icon" title="New project">+</button>
... (39 more lines hidden - Light Mode Fallback)
> FILE: app/routes/dataset.py
def _get_settings() -> dict[str, str]: ...
def list_items(project_id: int): ...
def create_item(project_id: int): ...
def update_item(project_id: int, item_id: int): ...
def delete_item(project_id: int, item_id: int): ...
def list_documents(project_id: int): ...
def upload_document(project_id: int): ...
def delete_document(project_id: int, doc_id: int): ...
def generate_questions(project_id: int): ...
def generation_status(project_id: int, job_key: str): ...
def export_dataset(project_id: int): ...
> FILE: app/routes/projects.py
def list_projects(): ...
def create_project(): ...
def get_project(project_id: int): ...
def update_project(project_id: int): ...
def delete_project(project_id: int): ...
def add_version(project_id: int): ...
> FILE: app/routes/runs.py
def _get_settings() -> dict[str, str]: ...
def list_runs(project_id: int): ...
def create_run(project_id: int): ...
def execute_run(project_id: int, run_id: int): ...
def evaluate(project_id: int, run_id: int): ...
def run_progress(project_id: int, run_id: int): ...
def get_run(project_id: int, run_id: int): ...
def run_summary(project_id: int, run_id: int): ...
def export_run(project_id: int, run_id: int): ...
def delete_run(project_id: int, run_id: int): ...
> FILE: app/routes/settings.py
def get_settings(): ...
def update_settings(): ...
def ollama_models(): ...
def ollama_status(): ...
> FILE: app/static/js/api.js
(No exported functions, classes or components found in ./app/static/js/api.js)
> FILE: app/static/js/app.js
async function openProject(pid) { ... }
async function switchTab(tabName, pid) { ... }
function openEditProjectModal(pid) { ... }
async function submitEditProject(pid) { ... }
async function submitAddVersion(pid) { ... }
async function confirmDeleteProject(pid) { ... }
> FILE: app/static/js/ui.js
function toast(msg, type = "info", duration = 3500) { ... }
function openModal(html) { ... }
function closeModal() { ... }
function showView(id) { ... }
function scorePill(val) { ... }
function statusBadge(status) { ... }
function downloadJson(data, filename) { ... }
function esc(str) { ... }
function poll(fn, intervalMs = 1500) { ... }
const tick = async () => { ... }
> FILE: app/static/js/views/dataset.js
async function renderDatasetTab(pid) { ... }
async function refreshDocList(pid) { ... }
async function uploadDocument(pid) { ... }
async function deleteDocument(pid, did) { ... }
async function startGeneration(pid) { ... }
async function refreshDatasetTable(pid) { ... }
function _itemModalHtml(title, item = {}) { ... }
function openAddItemModal(pid) { ... }
async function submitAddItem(pid) { ... }
async function openEditItemModal(pid, iid) { ... }
const item = items.find(i => i.id === iid); { ... }
async function submitEditItem(pid, iid) { ... }
async function deleteItem(pid, iid) { ... }
async function exportDataset(pid) { ... }
> FILE: app/static/js/views/projects.js
async function loadProjects() { ... }
function renderProjectList(projects) { ... }
function openNewProjectModal() { ... }
async function submitNewProject() { ... }
> FILE: app/static/js/views/runs.js
async function renderRunsTab(pid) { ... }
async function refreshRunsList(pid) { ... }
function openNewRunModal(pid) { ... }
async function submitNewRun(pid) { ... }
async function executeRun(pid, rid) { ... }
async function startEvaluation(pid, rid) { ... }
async function deleteRun(pid, rid) { ... }
function _startRunPolling(pid, rid) { ... }
function _startEvalPolling(pid, rid) { ... }
const poller = poll(async () => { ... }
function _updateProgressUI(rid, prog, type) { ... }
async function openRunDetail(pid, rid) { ... }
const hasEvals = results.some(r => r.answer_correctness != null); { ... }
function _renderSummaryMetrics(s) { ... }
const fmt = v => v != null ? Math.round(v) : "—"; { ... }
function _renderResultsTable(results, hasEvals) { ... }
function _renderResultDetail(r, hasEvals) { ... }
function toggleResultDetail(resultId) { ... }
async function exportRunData(pid, rid, withEval) { ... }
> FILE: app/static/js/views/settings.js
async function renderSettingsView() { ... }
function onProviderChange() { ... }
async function checkOllamaStatus() { ... }
async function refreshOllamaModels() { ... }
async function saveSettings() { ... }
> FILE: app/static/css/main.css
/* ── Variables ──────────────────────────────────────────────────────────────── */
:root {
--bg: #0e0f11;
--bg-1: #141518;
--bg-2: #1c1d22;
--bg-3: #24262d;
--border: #2e3038;
--border-light: #3a3d47;
--text: #e2e4ea;
--text-2: #9198a8;
--text-3: #5e6373;
--accent: #5b9cf6;
--accent-dim: #1d3558;
--accent-hover: #7ab3ff;
--green: #4ade80;
--green-dim: #0f3320;
--red: #f87171;
--red-dim: #3b1212;
--yellow: #fbbf24;
--yellow-dim: #3b2800;
... (502 more lines hidden - Light Mode Fallback)
> FILE: doc/RagTester-full.md
# Project Context: RagTester
### PROJECT STRUCTURE ###
### FILE CONTENTS ###
# RAG Tester
## Setup
# 1. Installa dipendenze
# 2. Configura l'ambiente
# Edita .env con i tuoi valori
# 3. Avvia
# → http://localhost:5000
## Struttura
## Flusso di lavoro
### 1. Crea un progetto
### 2. Carica documenti e genera il Golden Dataset
### 3. Crea ed esegui una Run
### 4. Valuta
## Provider LLM
## Aggiungere supporto PDF
## Estendibilità
# Cloud evaluation
# PDF support (optional — install if you need .pdf uploads)
# pypdf>=4.0
#!/usr/bin/env python3
# Load .env from project root
# Initialize DB
# Seed settings from .env if not already set
# Register blueprints
# ---------------------------------------------------------------------------
# Schema
# ---------------------------------------------------------------------------
# Markdown is plain text — strip any HTML tags if present
# Extension → parser function
# Small delay to avoid rate-limiting on cloud providers
# Evaluations indexed by result_id
# Deserialize JSON strings
# Strip markdown code fences if present
# Chunk if document is very long (keep first ~3000 words for context)
# Try OpenAI-compatible endpoint
# Extract contexts from metadata if present
# Try custom /api/chat
# Common patterns: usage.contexts, choices[0].message.context, etc.
# Some implementations embed contexts in the message itself
# Load pending results
# ── Golden items ────────────────────────────────────────────────────────────
# ── Documents ────────────────────────────────────────────────────────────────
# ── Question generation ───────────────────────────────────────────────────────
# Simple in-memory job tracker (per process)
# ── Export ────────────────────────────────────────────────────────────────────
# Progress tracker: run_id -> {total, done, current_query, status}
# Resolve endpoint: use project endpoint or override from request
# Load golden items
# Pre-populate run_results as pending
# Never expose the full API key value to the frontend
# Don't overwrite API key with masked value
#app { display: flex; height: 100vh; overflow: hidden; }
#sidebar {
#main {
#project-list {
#modal-overlay {
#modal-overlay.hidden { display: none; }
#modal-box {
#modal-close {
#modal-close:hover { color: var(--text); background: var(--bg-3); }
#toast-container {
# Database: rag_tester.db
## Overview
## Schema Details
### Table: `projects`
#### Columns:
### Table: `project_versions`
#### Columns:
#### Foreign Keys:
#### Indexes:
### Table: `documents`
#### Columns:
#### Foreign Keys:
### Table: `golden_items`
#### Columns:
#### Foreign Keys:
### Table: `runs`
#### Columns:
#### Foreign Keys:
### Table: `run_results`
#### Columns:
#### Foreign Keys:
### Table: `evaluations`
#### Columns:
#### Foreign Keys:
#### Indexes:
### Table: `settings`
#### Columns:
#### Indexes:
> FILE: doc/where2find.md
### 🗺️ Mappa del Codice di RagTester
### 🔍 Esempi di Casistiche comuni
> FILE: 🗄️ data/rag_tester.db
DB: rag_tester.db
Tables: 8 | Rows: 35

T: projects(id:INTEGER[PK], name:TEXT[NN], description:TEXT, endpoint:TEXT[NN], created_at:TEXT[NN], updated_at:TEXT[NN])
T: project_versions(id:INTEGER[PK], project_id:INTEGER[NN], version:TEXT[NN], notes:TEXT, created_at:TEXT[NN]) | FK: project_id→projects.id
T: documents(id:INTEGER[PK], project_id:INTEGER[NN], filename:TEXT[NN], content:TEXT[NN], created_at:TEXT[NN]) | FK: project_id→projects.id
T: golden_items(id:INTEGER[PK], project_id:INTEGER[NN], query:TEXT[NN], expected_answer:TEXT[NN], source_file:TEXT, category:TEXT[NN], created_at:TEXT[NN], updated_at:TEXT[NN]) | FK: project_id→projects.id
T: runs(id:INTEGER[PK], project_id:INTEGER[NN], version_id:INTEGER, name:TEXT[NN], status:TEXT[NN], rag_model:TEXT, embedding_model:TEXT, top_k:INTEGER, endpoint:TEXT[NN], started_at:TEXT, completed_at:TEXT, created_at:TEXT[NN]) | FK: version_id→project_versions.id, project_id→projects.id
T: run_results(id:INTEGER[PK], run_id:INTEGER[NN], golden_item_id:INTEGER, category:TEXT[NN], query:TEXT[NN], expected_answer:TEXT[NN], generated_answer:TEXT, retrieved_contexts:TEXT, latency_sec:REAL, status:TEXT[NN], n_retrieved:INTEGER, retrieval_scores:TEXT, output_token_count:INTEGER) | FK: golden_item_id→golden_items.id, run_id→runs.id
T: evaluations(id:INTEGER[PK], result_id:INTEGER[NN], evaluator_model:TEXT[NN], answer_correctness:INTEGER, context_relevance:INTEGER, faithfulness:INTEGER, answer_relevance:INTEGER, evaluated_at:TEXT[NN]) | FK: result_id→run_results.id
T: settings(key:TEXT[PK], value:TEXT[NN], updated_at:TEXT[NN])
