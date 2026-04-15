# Project Context: RagTester

================================================================================
### PROJECT STRUCTURE ###
================================================================================

> Total Size: 398.73 KB | Est. Tokens: ~102,076
📁 RagTester/
├── 📄 .gitignore (0.1% | ~91t)
├── 📄 README.md (0.8% | ~799t)
├── 📁 app/ (34.2% | ~34.9k t)
│   ├── 📄 __init__.py (0.5% | ~483t)
│   ├── 📄 database.py (1.4% | ~1.5k t)
│   ├── 📁 routes/ (6.6% | ~6.8k t)
│   │   ├── 📄 dataset.py (2.2% | ~2.3k t)
│   │   ├── 📄 projects.py (0.8% | ~771t)
│   │   ├── 📄 runs.py (2.5% | ~2.6k t)
│   │   └── 📄 settings.py (1.1% | ~1.1k t)
│   ├── 📁 services/ (6.2% | ~6.4k t)
│   │   ├── 📄 doc_parser.py (0.4% | ~403t)
│   │   ├── 📄 evaluator.py (1.3% | ~1.3k t)
│   │   ├── 📄 exporter.py (1.4% | ~1.4k t)
│   │   ├── 📄 llm_client.py (0.8% | ~799t)
│   │   ├── 📄 question_gen.py (1.0% | ~990t)
│   │   └── 📄 runner.py (1.4% | ~1.4k t)
│   ├── 📁 static/ (18.9% | ~19.3k t)
│   │   ├── 📁 css/ (4.6% | ~4.7k t)
│   │   │   └── 📄 main.css (4.6% | ~4.7k t)
│   │   └── 📁 js/ (14.2% | ~14.5k t)
│   │       ├── 📄 api.js (0.9% | ~869t)
│   │       ├── 📄 app.js (1.3% | ~1.4k t)
│   │       ├── 📄 ui.js (1.1% | ~1.2k t)
│   │       └── 📁 views/ (10.9% | ~11.1k t)
│   │           ├── 📄 dataset.js (3.9% | ~4.0k t)
│   │           ├── 📄 projects.js (0.5% | ~523t)
│   │           ├── 📄 runs.js (4.6% | ~4.7k t)
│   │           └── 📄 settings.js (1.8% | ~1.9k t)
│   └── 📁 templates/ (0.5% | ~544t)
│       └── 📄 index.html (0.5% | ~544t)
├── 📁 data/ (22.1% | ~22.5k t)
│   └── 🗄️ rag_tester.db (22.1% | ~22.5k t)
├── 📁 doc/ (42.8% | ~43.6k t)
│   ├── 📄 RagTester-full.md (31.7% | ~32.4k t)
│   ├── 📄 RagTester-light.md (4.4% | ~4.5k t)
│   ├── 📄 guidelines.md (1.0% | ~990t)
│   ├── 📄 patch.md (0.7% | ~695t)
│   ├── 📄 todos.md (0.6% | ~587t)
│   ├── 📄 tree_structure.md (3.5% | ~3.5k t)
│   └── 📄 where2find.md (1.0% | ~994t)
├── 📄 requirements.txt (0.0% | ~42t)
└── 📄 run.py (0.1% | ~93t)


================================================================================
### FILE CONTENTS ###
================================================================================

--- START OF FILE: .gitignore ---

# Virtual Environments
.venv/
venv/
ENV/
env/
.env

# Python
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
var/
wheels/
*.egg-info/
.installed.cfg
*.egg
MANIFEST

# Database
*.db
*.sqlite
*.sqlite3
data/

# IDE
.vscode/
.idea/
*.swp
*.swo
*~
.DS_Store

# OS
Thumbs.db
.DS_Store
*.log


--- END OF FILE: .gitignore ---
----------------------------------------

--- START OF FILE: README.md ---

# RAG Tester

Framework web per testare sistemi RAG in modo metodologico e riproducibile.
![architettura](/doc/architettura.png)

## Setup

```bash
# 1. Installa dipendenze
pip install -r requirements.txt

# 2. Configura l'ambiente
cp .env.example .env
# Edita .env con i tuoi valori

# 3. Avvia
python run.py
# → http://localhost:5000
```

## Struttura

```
rag_tester/
├── app/
│   ├── __init__.py          # Flask app factory
│   ├── database.py          # SQLite schema + context manager
│   ├── routes/
│   │   ├── projects.py      # CRUD progetti e versioni
│   │   ├── dataset.py       # Golden dataset, upload docs, gen domande
│   │   ├── runs.py          # Test run: crea, esegui, valuta
│   │   └── settings.py      # Config globale (provider, modelli)
│   └── services/
│       ├── llm_client.py    # Abstraction Ollama / Google Gemini
│       ├── question_gen.py  # Generazione domande da documenti
│       ├── runner.py        # Query RAG endpoint, salva risultati
│       ├── evaluator.py     # LLM-as-judge scoring (4 metriche)
│       ├── exporter.py      # Export JSON nel formato legacy
│       └── doc_parser.py    # Parser documenti (md, txt, pdf)
├── data/
│   └── rag_tester.db        # SQLite (auto-creato)
├── run.py                   # Entry point
├── requirements.txt
└── .env.example
```

## Flusso di lavoro

### 1. Crea un progetto
- Nome, endpoint RAG, descrizione opzionale
- Puoi aggiungere versioni (v1, v2, ...) per tracciare evoluzioni del RAG

### 2. Carica documenti e genera il Golden Dataset
- Carica file `.md` o `.txt` (`.pdf` con `pypdf` installato)
- Genera domande automaticamente con l'LLM configurato
- Aggiungi / modifica domande manualmente
- Esporta il dataset in JSON compatibile con il formato legacy

### 3. Crea ed esegui una Run
- Ogni run registra: modello RAG, embedding, top_k, endpoint
- Progresso in tempo reale durante l'esecuzione
- Riprendibile: i risultati pending vengono completati senza ripartire da zero

### 4. Valuta
- Usa il pulsante "Evaluate" su una run completata
- LLM-as-judge calcola 4 metriche per ogni risposta (0-100)
- Dashboard con medie aggregate
- Esporta risultati in JSON (con o senza valutazioni)

## Provider LLM

Le impostazioni si configurano dall'interfaccia (⚙ Settings) o dal `.env`.

| Fase             | Setting key          |
|------------------|----------------------|
| Generazione QA   | `question_gen_model` |
| Evaluazione      | `evaluator_model`    |

Se i model override sono vuoti, si usa il modello di default del provider scelto.

## Aggiungere supporto PDF

```bash
pip install pypdf
```

Il parser è già implementato in `app/services/doc_parser.py`.

## Estendibilità

- **Nuovi formati documento**: aggiungi una funzione in `doc_parser.py` e registrala in `PARSERS`
- **Nuovi provider LLM**: estendi `llm_client.py` con una nuova classe e aggiornala in `get_llm_client()`
- **Script di confronto run**: file di confronto già implementato ma non integrato: l'integrazione avviene in `services/` senza toccare il resto


--- END OF FILE: README.md ---
----------------------------------------

--- START OF FILE: requirements.txt ---

flask>=3.0
python-dotenv>=1.0
httpx>=0.27
tqdm>=4.66
# Cloud evaluation
google-genai>=1.0
# PDF support (optional — install if you need .pdf uploads)
# pypdf>=4.0


--- END OF FILE: requirements.txt ---
----------------------------------------

--- START OF FILE: run.py ---

#!/usr/bin/env python3
"""Entry point — run with: python run.py"""
import os
from app import create_app

app = create_app()

if __name__ == "__main__":
    port = int(os.getenv("PORT", 5000))
    debug = os.getenv("FLASK_DEBUG", "false").lower() == "true"
    print(f"\n  RAG Tester  →  http://localhost:{port}\n")
    app.run(host="0.0.0.0", port=port, debug=debug)


--- END OF FILE: run.py ---
----------------------------------------

--- START OF FILE: app/__init__.py ---

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv
from flask import Flask, render_template

# Load .env from project root
load_dotenv(Path(__file__).parent.parent / ".env", override=False)


def create_app() -> Flask:
    app = Flask(__name__, template_folder="templates", static_folder="static")
    app.secret_key = os.getenv("FLASK_SECRET", "dev-secret-change-me")

    # Initialize DB
    from .database import init_db
    init_db()

    # Seed settings from .env if not already set
    _seed_settings_from_env()

    # Register blueprints
    from .routes.projects import bp as projects_bp
    from .routes.dataset import bp as dataset_bp
    from .routes.runs import bp as runs_bp
    from .routes.settings import bp as settings_bp

    app.register_blueprint(projects_bp)
    app.register_blueprint(dataset_bp)
    app.register_blueprint(runs_bp)
    app.register_blueprint(settings_bp)

    @app.get("/")
    def index():
        return render_template("index.html")

    return app


def _seed_settings_from_env() -> None:
    """Write .env values into settings table (only if the DB value is empty)."""
    from .database import get_db

    env_map = {
        "OLLAMA_BASE_URL": "ollama_base_url",
        "OLLAMA_MODEL": "ollama_model",
        "EMBEDDING_MODEL": "ollama_embed_model",
        "GOOGLE_API_KEY": "google_api_key",
        "GOOGLE_MODEL": "google_model",
        "LLM_PROVIDER": "llm_provider",
    }
    with get_db() as conn:
        for env_key, db_key in env_map.items():
            val = os.getenv(env_key, "").strip()
            if val:
                conn.execute(
                    """INSERT INTO settings (key, value)
                       VALUES (?, ?)
                       ON CONFLICT(key) DO UPDATE SET value = excluded.value
                       WHERE settings.value = ''""",
                    (db_key, val),
                )


--- END OF FILE: app/__init__.py ---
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

--- START OF FILE: app/services/doc_parser.py ---

"""
Document parser.
Currently supports Markdown and plain text.
Easy to extend: add a new entry to PARSERS dict.
"""
from __future__ import annotations

import logging
from pathlib import Path

logger = logging.getLogger(__name__)


def parse_document(filename: str, raw_bytes: bytes) -> str:
    """
    Extract plain text from uploaded document bytes.
    Dispatches by file extension.
    """
    ext = Path(filename).suffix.lower()
    parser = PARSERS.get(ext, _parse_text)
    try:
        return parser(raw_bytes)
    except Exception as exc:
        logger.warning("Failed to parse %s with %s: %s", filename, parser.__name__, exc)
        return raw_bytes.decode("utf-8", errors="replace")


def _parse_text(raw: bytes) -> str:
    return raw.decode("utf-8", errors="replace")


def _parse_markdown(raw: bytes) -> str:
    # Markdown is plain text — strip any HTML tags if present
    import re
    text = raw.decode("utf-8", errors="replace")
    text = re.sub(r"<[^>]+>", "", text)
    return text


def _parse_pdf(raw: bytes) -> str:
    """PDF support via pypdf (optional dependency)."""
    import io
    try:
        from pypdf import PdfReader
        reader = PdfReader(io.BytesIO(raw))
        pages = [page.extract_text() or "" for page in reader.pages]
        return "\n\n".join(pages)
    except ImportError:
        raise RuntimeError("Install pypdf to support PDF files: pip install pypdf")


# Extension → parser function
PARSERS: dict[str, callable] = {
    ".md":   _parse_markdown,
    ".txt":  _parse_text,
    ".pdf":  _parse_pdf,
}

SUPPORTED_EXTENSIONS = list(PARSERS.keys())


--- END OF FILE: app/services/doc_parser.py ---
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

--- START OF FILE: app/services/exporter.py ---

"""
Export service.
Converts DB records to the original JSON format used by run_tests.py / evaluate_tests.py.
"""
from __future__ import annotations


import json
import os
import platform
import subprocess
import re
from datetime import datetime, timezone
def _get_hardware_info() -> dict:
    info = {
        "os": platform.system(),
        "kernel": platform.release(),
        "cpu_model": platform.processor() or "Unknown",
        "cpu_cores": os.cpu_count() or "Unknown",
        "ram_total": "Unknown",
        "gpu_model": "Unknown",
        "gpu_driver": "Unknown",
        "gpu_vram": "Unknown",
        "cuda_version": "Unknown"
    }

    if platform.system() == "Linux":
        try:
            with open("/etc/os-release") as f:
                lines = dict(l.strip().split("=", 1) for l in f if "=" in l)
                if "PRETTY_NAME" in lines:
                    info["os"] = lines["PRETTY_NAME"].strip('"')
            with open("/proc/meminfo") as f:
                for line in f:
                    if line.startswith("MemTotal:"):
                        kb = int(line.split()[1])
                        info["ram_total"] = f"{kb // 1024 // 1024}Gi"
                        break
            with open("/proc/cpuinfo") as f:
                for line in f:
                    if line.startswith("model name"):
                        info["cpu_model"] = line.split(":", 1)[1].strip()
                        break
        except Exception:
            pass

    # Try to fetch NVIDIA GPU data
    try:
        smi = subprocess.check_output(
            ["nvidia-smi", "--query-gpu=name,driver_version,memory.total", "--format=csv,noheader"],
            text=True, timeout=2
        ).strip().split(', ')
        info["gpu_model"], info["gpu_driver"], info["gpu_vram"] = smi[0], smi[1], smi[2]
        
        smi_full = subprocess.check_output(["nvidia-smi"], text=True, timeout=2)
        match = re.search(r"CUDA Version:\s*([\d\.]+)", smi_full)
        if match:
            info["cuda_version"] = match.group(1)
    except Exception:
        pass

    return info

from ..database import get_db


def export_run_json(run_id: int, include_evaluations: bool = False) -> dict:
    """Build the full run JSON matching the legacy format."""
    with get_db() as conn:
        run = conn.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
        if not run:
            raise ValueError(f"Run {run_id} not found")

        results = conn.execute(
            "SELECT * FROM run_results WHERE run_id = ? ORDER BY id",
            (run_id,),
        ).fetchall()

        # Evaluations indexed by result_id
        evals = {}
        if include_evaluations:
            rows = conn.execute(
                """SELECT e.*, rr.id as rr_id
                   FROM evaluations e
                   JOIN run_results rr ON rr.id = e.result_id
                   WHERE rr.run_id = ?""",
                (run_id,),
            ).fetchall()
            for row in rows:
                evals[row["result_id"]] = dict(row)

    run_dict = dict(run)
    metadata = {
        "timestamp": run_dict.get("started_at") or run_dict.get("created_at"),
        "rag_model": run_dict.get("rag_model", ""),
        "embedding_model": run_dict.get("embedding_model", ""),
        "retriever_config": {"top_k": run_dict.get("top_k", 8)},
        "evaluator_model": None,
        "hardware_info": _get_hardware_info(),
    }

    items = []
    for i, row in enumerate(results, 1):
        r = dict(row)

        # Deserialize JSON strings
        retrieved_contexts = r.get("retrieved_contexts")
        if isinstance(retrieved_contexts, str):
            try:
                retrieved_contexts = json.loads(retrieved_contexts)
            except Exception:
                retrieved_contexts = []

        retrieval_scores = r.get("retrieval_scores")
        if isinstance(retrieval_scores, str):
            try:
                retrieval_scores = json.loads(retrieval_scores)
            except Exception:
                retrieval_scores = []

        item = {
            "id": i,
            "category": r.get("category", "standard"),
            "query": r.get("query", ""),
            "expected_answer": r.get("expected_answer", ""),
            "generated_answer": r.get("generated_answer", ""),
            "retrieved_contexts": retrieved_contexts or [],
            "latency_sec": r.get("latency_sec", 0.0),
            "status": r.get("status", "pending"),
            "n_retrieved": r.get("n_retrieved", 0),
            "retrieval_scores": retrieval_scores or [],
            "output_token_count": r.get("output_token_count", 0),
        }

        if include_evaluations and r["id"] in evals:
            ev = evals[r["id"]]
            item["evaluation"] = {
                "model": ev["evaluator_model"],
                "answer_correctness": ev["answer_correctness"],
                "context_relevance": ev["context_relevance"],
                "faithfulness": ev["faithfulness"],
                "answer_relevance": ev["answer_relevance"],
            }
            metadata["evaluator_model"] = ev["evaluator_model"]

        items.append(item)

    return {"run_metadata": metadata, "results": items}


def export_golden_dataset_json(project_id: int) -> list[dict]:
    with get_db() as conn:
        items = conn.execute(
            "SELECT * FROM golden_items WHERE project_id = ? ORDER BY id",
            (project_id,),
        ).fetchall()
    return [
        {
            "query": row["query"],
            "expected_answer": row["expected_answer"],
            "source_file": row["source_file"] or "",
            "category": row["category"],
        }
        for row in items
    ]


--- END OF FILE: app/services/exporter.py ---
----------------------------------------

--- START OF FILE: app/services/llm_client.py ---

"""
LLM client abstraction.
Supports: Ollama (local) and Google Gemini (cloud).
Provider and model are resolved at call time from settings.
"""
from __future__ import annotations

import json
import logging
from typing import Any

import httpx

logger = logging.getLogger(__name__)


class OllamaClient:
    def __init__(self, base_url: str, model: str):
        self.base_url = base_url.rstrip("/")
        self.model = model

    def generate(self, prompt: str, temperature: float = 0.7) -> str:
        url = f"{self.base_url}/api/generate"
        payload = {
            "model": self.model,
            "prompt": prompt,
            "stream": False,
            "options": {"temperature": temperature},
        }
        with httpx.Client(timeout=120) as client:
            resp = client.post(url, json=payload)
            resp.raise_for_status()
            return resp.json().get("response", "").strip()

    def list_models(self) -> list[str]:
        try:
            with httpx.Client(timeout=10) as client:
                resp = client.get(f"{self.base_url}/api/tags")
                resp.raise_for_status()
                return [m["name"] for m in resp.json().get("models", [])]
        except Exception as exc:
            logger.warning("Cannot list Ollama models: %s", exc)
            return []


class GeminiClient:
    def __init__(self, api_key: str, model: str):
        self.api_key = api_key
        self.model = model

    def generate(self, prompt: str, temperature: float = 0.2) -> str:
        from google import genai
        from google.genai import types as genai_types
        import os
        os.environ["GOOGLE_API_KEY"] = self.api_key
        client = genai.Client()
        resp = client.models.generate_content(
            model=self.model,
            contents=prompt,
            config=genai_types.GenerateContentConfig(
                temperature=temperature,
                max_output_tokens=2048,
            ),
        )
        return (resp.text or "").strip()

    def list_models(self) -> list[str]:
        return [
            "gemini-2.0-flash",
            "gemini-2.0-flash-lite",
            "gemini-1.5-pro",
            "gemini-1.5-flash",
        ]


def get_llm_client(settings: dict[str, str], role: str = "default") -> OllamaClient | GeminiClient:
    """
    Build the right client based on settings.
    role: 'question_gen' | 'evaluator' | 'default'
    If role-specific model is set, it overrides the global model.
    """
    provider = settings.get("llm_provider", "ollama")

    if provider == "google":
        base_model = settings.get("google_model", "gemini-2.0-flash")
        role_model = settings.get(f"{role}_model", "").strip()
        model = role_model or base_model
        return GeminiClient(
            api_key=settings.get("google_api_key", ""),
            model=model,
        )
    else:
        base_model = settings.get("ollama_model", "llama3.2")
        role_model = settings.get(f"{role}_model", "").strip()
        model = role_model or base_model
        return OllamaClient(
            base_url=settings.get("ollama_base_url", "http://localhost:11434"),
            model=model,
        )


--- END OF FILE: app/services/llm_client.py ---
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

--- START OF FILE: app/templates/index.html ---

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
      </div>

      <nav id="project-list">
        <div class="nav-empty">No projects yet</div>
      </nav>

      <div class="sidebar-footer">
        <button id="btn-settings" class="btn-text">⚙ Settings</button>
      </div>
    </aside>

    <!-- Main content area -->
    <main id="main">
      <div id="view-welcome" class="view active">
        <div class="welcome-content">
          <span class="welcome-icon">◈</span>
          <h1>RAG Tester</h1>
          <p>Select a project or create a new one to begin.</p>
          <button class="btn-primary" onclick="openNewProjectModal()">New Project</button>
        </div>
      </div>

      <div id="view-project" class="view"></div>
      <div id="view-settings" class="view"></div>
    </main>
  </div>

  <!-- Modals container -->
  <div id="modal-overlay" class="hidden">
    <div id="modal-box">
      <button id="modal-close" onclick="closeModal()">✕</button>
      <div id="modal-content"></div>
    </div>
  </div>

  <div id="toast-container"></div>

  <script src="/static/js/api.js"></script>
  <script src="/static/js/ui.js"></script>
  <script src="/static/js/views/projects.js"></script>
  <script src="/static/js/views/dataset.js"></script>
  <script src="/static/js/views/runs.js"></script>
  <script src="/static/js/views/settings.js"></script>
  <script src="/static/js/app.js"></script>
</body>
</html>


--- END OF FILE: app/templates/index.html ---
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

--- START OF FILE: app/routes/projects.py ---

from __future__ import annotations

from flask import Blueprint, jsonify, request

from ..database import get_db

bp = Blueprint("projects", __name__, url_prefix="/api/projects")


@bp.get("/")
def list_projects():
    with get_db() as conn:
        rows = conn.execute(
            """SELECT p.*, COUNT(DISTINCT gi.id) as dataset_size,
                      COUNT(DISTINCT r.id) as run_count
               FROM projects p
               LEFT JOIN golden_items gi ON gi.project_id = p.id
               LEFT JOIN runs r ON r.project_id = p.id
               GROUP BY p.id ORDER BY p.updated_at DESC"""
        ).fetchall()
    return jsonify([dict(r) for r in rows])


@bp.post("/")
def create_project():
    data = request.json
    name = (data.get("name") or "").strip()
    endpoint = (data.get("endpoint") or "").strip()
    if not name or not endpoint:
        return jsonify({"error": "name and endpoint are required"}), 400

    with get_db() as conn:
        cur = conn.execute(
            "INSERT INTO projects (name, description, endpoint) VALUES (?, ?, ?)",
            (name, data.get("description", ""), endpoint),
        )
        project_id = cur.lastrowid
        conn.execute(
            "INSERT INTO project_versions (project_id, version, notes) VALUES (?, 'v1', 'Initial version')",
            (project_id,),
        )
    return jsonify({"id": project_id}), 201


@bp.get("/<int:project_id>")
def get_project(project_id: int):
    with get_db() as conn:
        row = conn.execute(
            "SELECT * FROM projects WHERE id = ?", (project_id,)
        ).fetchone()
        if not row:
            return jsonify({"error": "Not found"}), 404
        versions = conn.execute(
            "SELECT * FROM project_versions WHERE project_id = ? ORDER BY created_at",
            (project_id,),
        ).fetchall()
    result = dict(row)
    result["versions"] = [dict(v) for v in versions]
    return jsonify(result)


@bp.put("/<int:project_id>")
def update_project(project_id: int):
    data = request.json
    with get_db() as conn:
        conn.execute(
            """UPDATE projects SET name = ?, description = ?, endpoint = ?,
               updated_at = strftime('%Y-%m-%dT%H:%M:%SZ','now')
               WHERE id = ?""",
            (data.get("name"), data.get("description"), data.get("endpoint"), project_id),
        )
    return jsonify({"ok": True})


@bp.delete("/<int:project_id>")
def delete_project(project_id: int):
    with get_db() as conn:
        conn.execute("DELETE FROM projects WHERE id = ?", (project_id,))
    return jsonify({"ok": True})


@bp.post("/<int:project_id>/versions")
def add_version(project_id: int):
    data = request.json
    version = (data.get("version") or "").strip()
    if not version:
        return jsonify({"error": "version is required"}), 400
    with get_db() as conn:
        cur = conn.execute(
            "INSERT INTO project_versions (project_id, version, notes) VALUES (?, ?, ?)",
            (project_id, version, data.get("notes", "")),
        )
    return jsonify({"id": cur.lastrowid}), 201


--- END OF FILE: app/routes/projects.py ---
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

--- START OF FILE: app/routes/settings.py ---

from __future__ import annotations

from flask import Blueprint, jsonify, request

from ..database import get_db
from ..services.llm_client import OllamaClient

bp = Blueprint("settings", __name__, url_prefix="/api/settings")


@bp.get("/")
def get_settings():
    with get_db() as conn:
        rows = conn.execute("SELECT key, value FROM settings").fetchall()
    # Never expose the full API key value to the frontend
    result = {}
    for row in rows:
        if row["key"] == "google_api_key":
            val = row["value"]
            result[row["key"]] = ("*" * 8 + val[-4:]) if len(val) > 4 else ("set" if val else "")
        else:
            result[row["key"]] = row["value"]
    return jsonify(result)


@bp.put("/")
def update_settings():
    data = request.json or {}
    with get_db() as conn:
        for key, value in data.items():
            # Don't overwrite API key with masked value
            if key == "google_api_key" and value and set(value) <= {"*"}:
                continue
            conn.execute(
                """INSERT INTO settings (key, value, updated_at)
                   VALUES (?, ?, strftime('%Y-%m-%dT%H:%M:%SZ','now'))
                   ON CONFLICT(key) DO UPDATE SET value = excluded.value,
                   updated_at = excluded.updated_at""",
                (key, str(value)),
            )
    return jsonify({"ok": True})


@bp.get("/ollama/models")
def ollama_models():
    with get_db() as conn:
        rows = conn.execute("SELECT key, value FROM settings").fetchall()
    settings = {r["key"]: r["value"] for r in rows}
    client = OllamaClient(
        base_url=settings.get("ollama_base_url", "http://localhost:11434"),
        model="",
    )
    models = client.list_models()
    return jsonify({"models": models})


@bp.get("/ollama/status")
def ollama_status():
    with get_db() as conn:
        rows = conn.execute("SELECT key, value FROM settings").fetchall()
    settings = {r["key"]: r["value"] for r in rows}
    import httpx
    base_url = settings.get("ollama_base_url", "http://localhost:11434")
    try:
        with httpx.Client(timeout=5) as client:
            resp = client.get(f"{base_url}/api/tags")
            ok = resp.status_code == 200
    except Exception:
        ok = False
    return jsonify({"online": ok, "url": base_url})


# ---------------------------------------------------------------------------
# Question Categories API
# ---------------------------------------------------------------------------

@bp.get("/categories")
def get_categories():
    with get_db() as conn:
        rows = conn.execute("SELECT * FROM question_categories").fetchall()
    return jsonify([dict(r) for r in rows])


@bp.post("/categories")
def create_category():
    data = request.json or {}
    name = data.get("name", "").strip()
    description = data.get("description", "").strip()
    prompt_template = data.get("prompt_template", "").strip()

    if not name or not prompt_template:
        return jsonify({"error": "Name and prompt template are required"}), 400

    with get_db() as conn:
        conn.execute(
            "INSERT INTO question_categories (name, description, prompt_template, is_builtin) VALUES (?, ?, ?, 0)",
            (name, description, prompt_template),
        )
    return jsonify({"ok": True}), 201


@bp.put("/categories/<name>")
def update_category(name: str):
    data = request.json or {}
    description = data.get("description", "").strip()
    prompt_template = data.get("prompt_template", "").strip()

    with get_db() as conn:
        row = conn.execute("SELECT is_builtin FROM question_categories WHERE name = ?", (name,)).fetchone()
        if not row:
            return jsonify({"error": "Category not found"}), 404
        if row["is_builtin"]:
            return jsonify({"error": "Cannot modify builtin categories"}), 403

        conn.execute(
            "UPDATE question_categories SET description = ?, prompt_template = ? WHERE name = ?",
            (description, prompt_template, name),
        )
    return jsonify({"ok": True})


@bp.delete("/categories/<name>")
def delete_category(name: str):
    with get_db() as conn:
        row = conn.execute("SELECT is_builtin FROM question_categories WHERE name = ?", (name,)).fetchone()
        if not row:
            return jsonify({"error": "Category not found"}), 404
        if row["is_builtin"]:
            return jsonify({"error": "Cannot delete builtin categories"}), 403

        conn.execute("DELETE FROM question_categories WHERE name = ?", (name,))
    return jsonify({"ok": True})


--- END OF FILE: app/routes/settings.py ---
----------------------------------------

--- START OF FILE: app/static/js/api.js ---

/* Thin API wrapper over fetch */
const API = {
  async _req(method, url, body, isForm) {
    const opts = { method, headers: {} };
    if (body && !isForm) {
      opts.headers["Content-Type"] = "application/json";
      opts.body = JSON.stringify(body);
    } else if (body && isForm) {
      opts.body = body;
    }
    const res = await fetch(url, opts);
    if (!res.ok) {
      let msg = `HTTP ${res.status}`;
      try { const j = await res.json(); msg = j.error || msg; } catch {}
      throw new Error(msg);
    }
    return res.json();
  },

  get:    (url)        => API._req("GET",    url),
  post:   (url, body)  => API._req("POST",   url, body),
  put:    (url, body)  => API._req("PUT",    url, body),
  delete: (url)        => API._req("DELETE", url),
  upload: (url, form)  => API._req("POST",   url, form, true),

  // Projects
  listProjects:   ()     => API.get("/api/projects/"),
  getProject:     (id)   => API.get(`/api/projects/${id}`),
  createProject:  (data) => API.post("/api/projects/", data),
  updateProject:  (id, data) => API.put(`/api/projects/${id}`, data),
  deleteProject:  (id)   => API.delete(`/api/projects/${id}`),
  addVersion:     (id, data) => API.post(`/api/projects/${id}/versions`, data),

  // Dataset
  listItems:      (pid) => API.get(`/api/projects/${pid}/dataset/`),
  createItem:     (pid, data) => API.post(`/api/projects/${pid}/dataset/`, data),
  updateItem:     (pid, iid, data) => API.put(`/api/projects/${pid}/dataset/items/${iid}`, data),
  deleteItem:     (pid, iid) => API.delete(`/api/projects/${pid}/dataset/items/${iid}`),
  exportDataset:  (pid) => API.get(`/api/projects/${pid}/dataset/export`),

  // Documents
  listDocs:       (pid) => API.get(`/api/projects/${pid}/dataset/documents`),
  uploadDoc:      (pid, form) => API.upload(`/api/projects/${pid}/dataset/documents`, form),
  deleteDoc:      (pid, did) => API.delete(`/api/projects/${pid}/dataset/documents/${did}`),
  generateQs:     (pid, data) => API.post(`/api/projects/${pid}/dataset/generate`, data),
  genStatus:      (pid, key) => API.get(`/api/projects/${pid}/dataset/generate/status/${key}`),

  // Runs
  listRuns:       (pid) => API.get(`/api/projects/${pid}/runs/`),
  createRun:      (pid, data) => API.post(`/api/projects/${pid}/runs/`, data),
  executeRun:     (pid, rid) => API.post(`/api/projects/${pid}/runs/${rid}/execute`),
  evaluateRun:    (pid, rid) => API.post(`/api/projects/${pid}/runs/${rid}/evaluate`),
  getRun:         (pid, rid) => API.get(`/api/projects/${pid}/runs/${rid}`),
  getRunSummary:  (pid, rid) => API.get(`/api/projects/${pid}/runs/${rid}/summary`),
  getRunProgress: (pid, rid) => API.get(`/api/projects/${pid}/runs/${rid}/progress`),
  exportRun:      (pid, rid, ev) => API.get(`/api/projects/${pid}/runs/${rid}/export${ev ? "?evaluated=true" : ""}`),
  deleteRun:      (pid, rid) => API.delete(`/api/projects/${pid}/runs/${rid}`),

  // Settings
  getSettings:    () => API.get("/api/settings/"),
  saveSettings:   (data) => API.put("/api/settings/", data),
  ollamaModels:   () => API.get("/api/settings/ollama/models"),
  ollamaStatus:   () => API.get("/api/settings/ollama/status"),

  // Categories
  getCategories:  () => API.get("/api/settings/categories"),
  createCategory: (data) => API.post("/api/settings/categories", data),
  updateCategory: (name, data) => API.put(`/api/settings/categories/${name}`, data),
  deleteCategory: (name) => API.delete(`/api/settings/categories/${name}`),
};


--- END OF FILE: app/static/js/api.js ---
----------------------------------------

--- START OF FILE: app/static/js/app.js ---

/* App entry point */

let _currentProjectId = null;
const TABS = ["dataset", "runs"];

// ── Boot ──────────────────────────────────────────────────────────────────────
document.addEventListener("DOMContentLoaded", async () => {
  await loadProjects();

  document.getElementById("btn-new-project").addEventListener("click", openNewProjectModal);
  document.getElementById("btn-settings").addEventListener("click", renderSettingsView);
});

// ── Project navigation ────────────────────────────────────────────────────────
async function openProject(pid) {
  _currentProjectId = pid;

  // Highlight sidebar
  document.querySelectorAll(".nav-project").forEach(el => {
    el.classList.toggle("active", parseInt(el.dataset.pid) === pid);
  });

  showView("view-project");

  const project = await API.getProject(pid);
  const view = document.getElementById("view-project");

  const versionsHtml = project.versions?.length
    ? project.versions.map(v =>
        `<span class="chip" style="cursor:pointer" title="${esc(v.notes || "")}">${esc(v.version)}</span>`
      ).join(" ")
    : "";

  view.innerHTML = `
    <div class="project-header">
      <div class="project-title-row">
        <span class="project-title">${esc(project.name)}</span>
        <span class="project-endpoint">${esc(project.endpoint)}</span>
        ${versionsHtml}
        <button class="btn-icon" style="margin-left:auto;font-size:13px" onclick="openEditProjectModal(${pid})" title="Edit project">✎</button>
      </div>
      ${project.description ? `<p class="text-muted" style="margin-bottom:8px">${esc(project.description)}</p>` : ""}
      <div class="tab-bar">
        <button class="tab-btn active" data-tab="dataset" onclick="switchTab('dataset', ${pid})">Dataset</button>
        <button class="tab-btn" data-tab="runs" onclick="switchTab('runs', ${pid})">Runs</button>
      </div>
    </div>
    <div id="tab-dataset" class="tab-content active"></div>
    <div id="tab-runs" class="tab-content"></div>
  `;

  await renderDatasetTab(pid);
}

async function switchTab(tabName, pid) {
  document.querySelectorAll(".tab-btn").forEach(b => b.classList.toggle("active", b.dataset.tab === tabName));
  document.querySelectorAll(".tab-content").forEach(c => c.classList.remove("active"));
  document.getElementById(`tab-${tabName}`).classList.add("active");

  if (tabName === "dataset") await renderDatasetTab(pid);
  if (tabName === "runs") await renderRunsTab(pid);
}

// ── Edit project modal ────────────────────────────────────────────────────────
function openEditProjectModal(pid) {
  API.getProject(pid).then(p => {
    openModal(`
      <div class="modal-title">Edit Project</div>
      <div class="form-group">
        <label>PROJECT NAME</label>
        <input id="ep-name" class="form-control" value="${esc(p.name)}" />
      </div>
      <div class="form-group">
        <label>RAG ENDPOINT</label>
        <input id="ep-endpoint" class="form-control" value="${esc(p.endpoint)}" />
      </div>
      <div class="form-group">
        <label>DESCRIPTION</label>
        <textarea id="ep-desc" class="form-control">${esc(p.description || "")}</textarea>
      </div>
      <hr class="divider">
      <div class="form-group">
        <label>ADD VERSION</label>
        <div class="inline-edit-row">
          <input id="ep-version" class="form-control" placeholder="v2" />
          <input id="ep-vnotes" class="form-control" placeholder="Notes (optional)" />
          <button class="btn-secondary btn-sm" onclick="submitAddVersion(${pid})">Add</button>
        </div>
      </div>
      <div class="btn-row" style="margin-top:8px">
        <button class="btn-primary" onclick="submitEditProject(${pid})">Save</button>
        <button class="btn-danger" onclick="confirmDeleteProject(${pid})">Delete Project</button>
        <button class="btn-secondary" onclick="closeModal()">Cancel</button>
      </div>
    `);
  });
}

async function submitEditProject(pid) {
  try {
    await API.updateProject(pid, {
      name: document.getElementById("ep-name").value.trim(),
      endpoint: document.getElementById("ep-endpoint").value.trim(),
      description: document.getElementById("ep-desc").value.trim(),
    });
    closeModal();
    toast("Project updated", "success");
    await loadProjects();
    await openProject(pid);
  } catch (e) { toast(e.message, "error"); }
}

async function submitAddVersion(pid) {
  const version = document.getElementById("ep-version").value.trim();
  if (!version) { toast("Version string required", "error"); return; }
  try {
    await API.addVersion(pid, {
      version,
      notes: document.getElementById("ep-vnotes").value.trim(),
    });
    toast(`Version ${version} added`, "success");
    closeModal();
    await openProject(pid);
  } catch (e) { toast(e.message, "error"); }
}

async function confirmDeleteProject(pid) {
  if (!confirm("Delete this project and ALL its data? This cannot be undone.")) return;
  await API.deleteProject(pid);
  closeModal();
  toast("Project deleted", "info");
  _currentProjectId = null;
  showView("view-welcome");
  await loadProjects();
}


--- END OF FILE: app/static/js/app.js ---
----------------------------------------

--- START OF FILE: app/static/js/ui.js ---

/* UI utilities: toasts, modals, generic helpers */

// ── Icons ─────────────────────────────────────────────────────────────────────
function getIconSettings(size = 14) {
  return `<svg xmlns="http://www.w3.org/2000/svg" width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" class="lucide lucide-settings"><path d="M12.22 2h-.44a2 2 0 0 0-2 2v.18a2 2 0 0 1-1 1.73l-.43.25a2 2 0 0 1-2 0l-.15-.08a2 2 0 0 0-2.73.73l-.22.38a2 2 0 0 0 .73 2.73l.15.1a2 2 0 0 1 1 1.72v.51a2 2 0 0 1-1 1.74l-.15.09a2 2 0 0 0-.73 2.73l.22.38a2 2 0 0 0 2.73.73l.15-.08a2 2 0 0 1 2 0l.43.25a2 2 0 0 1 1 1.73V20a2 2 0 0 0 2 2h.44a2 2 0 0 0 2-2v-.18a2 2 0 0 1 1-1.73l.43-.25a2 2 0 0 1 2 0l.15.08a2 2 0 0 0 2.73-.73l.22-.39a2 2 0 0 0-.73-2.73l-.15-.08a2 2 0 0 1-1-1.74v-.5a2 2 0 0 1 1-1.74l.15-.09a2 2 0 0 0 .73-2.73l-.22-.38a2 2 0 0 0-2.73-.73l-.15.08a2 2 0 0 1-2 0l-.43-.25a2 2 0 0 1-1-1.73V4a2 2 0 0 0-2-2z"/><circle cx="12" cy="12" r="3"/></svg>`;
}

// ── Toast ────────────────────────────────────────────────────────────────────
function toast(msg, type = "info", duration = 3500) {
  const el = document.createElement("div");
  el.className = `toast ${type}`;
  el.textContent = msg;
  document.getElementById("toast-container").appendChild(el);
  setTimeout(() => el.remove(), duration);
}

// ── Modal ─────────────────────────────────────────────────────────────────────
function openModal(html) {
  document.getElementById("modal-content").innerHTML = html;
  document.getElementById("modal-overlay").classList.remove("hidden");
}

function closeModal() {
  document.getElementById("modal-overlay").classList.add("hidden");
  document.getElementById("modal-content").innerHTML = "";
}

document.getElementById("modal-overlay").addEventListener("click", (e) => {
  if (e.target === document.getElementById("modal-overlay")) closeModal();
});

// ── View switching ────────────────────────────────────────────────────────────
function showView(id) {
  document.querySelectorAll(".view").forEach((v) => v.classList.remove("active"));
  document.getElementById(id).classList.add("active");
}

// ── Score formatting ──────────────────────────────────────────────────────────
function scorePill(val) {
  if (val == null) return '<span class="text-muted">—</span>';
  const n = Number(val);
  const cls = n >= 80 ? "score-high" : n >= 50 ? "score-mid" : "score-low";
  return `<span class="score-pill ${cls}">${n}</span>`;
}

function statusBadge(status) {
  return `<span class="status-badge status-${status}">${status}</span>`;
}

// ── Download JSON ─────────────────────────────────────────────────────────────
function downloadJson(data, filename) {
  const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url; a.download = filename; a.click();
  URL.revokeObjectURL(url);
}

// ── Escape HTML ───────────────────────────────────────────────────────────────
function esc(str) {
  return String(str ?? "")
    .replace(/&/g, "&amp;").replace(/</g, "&lt;")
    .replace(/>/g, "&gt;").replace(/"/g, "&quot;");
}

// ── Polling helper ────────────────────────────────────────────────────────────
function poll(fn, intervalMs = 1500) {
  let stopped = false;
  const tick = async () => {
    if (stopped) return;
    const done = await fn();
    if (!done) setTimeout(tick, intervalMs);
  };
  tick();
  return { stop: () => { stopped = true; } };
}


--- END OF FILE: app/static/js/ui.js ---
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

--- START OF FILE: app/static/js/views/projects.js ---

/* Projects: sidebar list + new project modal */

async function loadProjects() {
  const projects = await API.listProjects();
  renderProjectList(projects);
}

function renderProjectList(projects) {
  const nav = document.getElementById("project-list");
  if (!projects.length) {
    nav.innerHTML = '<div class="nav-empty">No projects yet</div>';
    return;
  }
  nav.innerHTML = projects.map(p => `
    <div class="nav-project" data-pid="${p.id}" onclick="openProject(${p.id})">
      <div class="nav-project-dot"></div>
      <span class="nav-project-name">${esc(p.name)}</span>
      <span class="nav-project-meta">${p.dataset_size || 0}</span>
    </div>
  `).join("");
}

function openNewProjectModal() {
  openModal(`
    <div class="modal-title">New Project</div>
    <div class="form-group">
      <label>PROJECT NAME</label>
      <input id="np-name" class="form-control" placeholder="e.g. Cagliari FAQ RAG" />
    </div>
    <div class="form-group">
      <label>RAG ENDPOINT</label>
      <input id="np-endpoint" class="form-control" placeholder="http://localhost:8080" />
    </div>
    <div class="form-group">
      <label>DESCRIPTION (optional)</label>
      <textarea id="np-desc" class="form-control" rows="2"></textarea>
    </div>
    <div class="btn-row">
      <button class="btn-primary" onclick="submitNewProject()">Create</button>
      <button class="btn-secondary" onclick="closeModal()">Cancel</button>
    </div>
  `);
  setTimeout(() => document.getElementById("np-name")?.focus(), 50);
}

async function submitNewProject() {
  const name = document.getElementById("np-name").value.trim();
  const endpoint = document.getElementById("np-endpoint").value.trim();
  const description = document.getElementById("np-desc").value.trim();
  if (!name || !endpoint) { toast("Name and endpoint are required", "error"); return; }
  try {
    const res = await API.createProject({ name, endpoint, description });
    closeModal();
    toast("Project created", "success");
    await loadProjects();
    openProject(res.id);
  } catch (e) { toast(e.message, "error"); }
}


--- END OF FILE: app/static/js/views/projects.js ---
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

--- START OF FILE: app/static/js/views/settings.js ---

/* Settings view */

async function renderSettingsView() {
  showView("view-settings");
  document.querySelectorAll(".nav-project").forEach(el => el.classList.remove("active"));

  const settings = await API.getSettings();
  const view = document.getElementById("view-settings");

  view.innerHTML = `
    <div class="settings-layout">
      <div class="settings-section">
        <div class="settings-section-title">LLM Provider</div>
        <div class="settings-row">
          <label>PROVIDER</label>
          <select id="s-provider" class="form-control" onchange="onProviderChange()">
            <option value="ollama" ${settings.llm_provider === "ollama" ? "selected" : ""}>Ollama (local)</option>
            <option value="google" ${settings.llm_provider === "google" ? "selected" : ""}>Google Gemini (cloud)</option>
          </select>
        </div>
      </div>

      <!-- Ollama section -->
      <div class="settings-section" id="s-ollama-section" style="${settings.llm_provider !== "ollama" ? "opacity:0.4;pointer-events:none" : ""}">
        <div class="settings-section-title">
          Ollama
          <span id="ollama-status-dot" class="status-dot" style="margin-left:8px;vertical-align:middle"></span>
          <span id="ollama-status-text" class="text-muted" style="font-size:11px;margin-left:6px"></span>
        </div>
        <div class="settings-row">
          <label>BASE URL</label>
          <input id="s-ollama-url" class="form-control" value="${esc(settings.ollama_base_url || "")}" />
          <button class="btn-secondary btn-sm" onclick="checkOllamaStatus()">Test</button>
        </div>
        <div class="settings-row">
          <label>DEFAULT MODEL</label>
          <select id="s-ollama-model" class="form-control">
            <option value="${esc(settings.ollama_model || "")}">${esc(settings.ollama_model || "loading…")}</option>
          </select>
          <button class="btn-secondary btn-sm" onclick="refreshOllamaModels()">↻</button>
        </div>
        <div class="settings-row">
          <label>EMBEDDING MODEL</label>
          <input id="s-ollama-embed" class="form-control" value="${esc(settings.ollama_embed_model || "")}" />
        </div>
      </div>

      <!-- Google section -->
      <div class="settings-section" id="s-google-section" style="${settings.llm_provider !== "google" ? "opacity:0.4;pointer-events:none" : ""}">
        <div class="settings-section-title">Google Gemini</div>
        <div class="settings-row">
          <label>API KEY</label>
          <input id="s-google-key" class="form-control" type="password" placeholder="${settings.google_api_key ? "••••••••" : "Enter API key"}" />
        </div>
        <div class="settings-row">
          <label>DEFAULT MODEL</label>
          <select id="s-google-model" class="form-control">
            ${["gemini-2.0-flash","gemini-2.0-flash-lite","gemini-1.5-pro","gemini-1.5-flash"].map(m =>
              `<option value="${m}" ${settings.google_model === m ? "selected" : ""}>${m}</option>`
            ).join("")}
          </select>
        </div>
      </div>

      <!-- Per-role model overrides -->
      <div class="settings-section">
        <div class="settings-section-title">Model per Phase</div>
        <div class="text-muted" style="margin-bottom:12px;font-size:12px">
          Leave blank to use the default model above.
        </div>
        <div class="settings-row">
          <label>QUESTION GEN</label>
          <input id="s-qgen-model" class="form-control" value="${esc(settings.question_gen_model || "")}" placeholder="(default)" />
        </div>
        <div class="settings-row">
          <label>EVALUATOR</label>
          <input id="s-eval-model" class="form-control" value="${esc(settings.evaluator_model || "")}" placeholder="(default)" />
        </div>
      </div>

      <!-- Evaluation params -->
      <div class="settings-section">
        <div class="settings-section-title">Evaluation Parameters</div>
        <div class="settings-row">
          <label>TEMPERATURE</label>
          <input id="s-temp" type="number" step="0.05" min="0" max="1" class="form-control" value="${settings.eval_temperature || 0.2}" />
        </div>
        <div class="settings-row">
          <label>TOP-P</label>
          <input id="s-topp" type="number" step="0.05" min="0" max="1" class="form-control" value="${settings.eval_top_p || 0.95}" />
        </div>
        <div class="settings-row">
          <label>DEFAULT TOP-K</label>
          <input id="s-topk" type="number" min="1" max="50" class="form-control" value="${settings.default_top_k || 8}" />
        </div>
      </div>

      <div class="btn-row">
        <button class="btn-primary" onclick="saveSettings()">Save Settings</button>
      </div>
    </div>
  `;

  checkOllamaStatus();
  refreshOllamaModels();
}

function onProviderChange() {
  const provider = document.getElementById("s-provider").value;
  const ollamaSection = document.getElementById("s-ollama-section");
  const googleSection = document.getElementById("s-google-section");
  if (ollamaSection) {
    ollamaSection.style.opacity = provider === "ollama" ? "1" : "0.4";
    ollamaSection.style.pointerEvents = provider === "ollama" ? "" : "none";
  }
  if (googleSection) {
    googleSection.style.opacity = provider === "google" ? "1" : "0.4";
    googleSection.style.pointerEvents = provider === "google" ? "" : "none";
  }
}

async function checkOllamaStatus() {
  const dot = document.getElementById("ollama-status-dot");
  const txt = document.getElementById("ollama-status-text");
  if (!dot) return;
  try {
    const res = await API.ollamaStatus();
    dot.className = `status-dot ${res.online ? "online" : "offline"}`;
    txt.textContent = res.online ? "online" : "offline";
  } catch {
    if (dot) dot.className = "status-dot offline";
    if (txt) txt.textContent = "unreachable";
  }
}

async function refreshOllamaModels() {
  const sel = document.getElementById("s-ollama-model");
  if (!sel) return;
  try {
    const res = await API.ollamaModels();
    if (res.models && res.models.length) {
      const current = sel.value;
      sel.innerHTML = res.models.map(m =>
        `<option value="${esc(m)}" ${m === current ? "selected" : ""}>${esc(m)}</option>`
      ).join("");
    }
  } catch { /* Ollama offline, keep current value */ }
}

async function saveSettings() {
  const apiKeyInput = document.getElementById("s-google-key")?.value?.trim();
  const data = {
    llm_provider:       document.getElementById("s-provider")?.value,
    ollama_base_url:    document.getElementById("s-ollama-url")?.value?.trim(),
    ollama_model:       document.getElementById("s-ollama-model")?.value,
    ollama_embed_model: document.getElementById("s-ollama-embed")?.value?.trim(),
    google_model:       document.getElementById("s-google-model")?.value,
    question_gen_model: document.getElementById("s-qgen-model")?.value?.trim(),
    evaluator_model:    document.getElementById("s-eval-model")?.value?.trim(),
    eval_temperature:   document.getElementById("s-temp")?.value,
    eval_top_p:         document.getElementById("s-topp")?.value,
    default_top_k:      document.getElementById("s-topk")?.value,
  };
  if (apiKeyInput) data.google_api_key = apiKeyInput;

  try {
    await API.saveSettings(data);
    toast("Settings saved", "success");
  } catch (e) {
    toast(e.message, "error");
  }
}


--- END OF FILE: app/static/js/views/settings.js ---
----------------------------------------

--- START OF FILE: app/static/css/main.css ---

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
  --mono: 'IBM Plex Mono', monospace;
  --sans: 'IBM Plex Sans', sans-serif;
  --radius: 6px;
  --sidebar-w: 240px;
}

/* ── Reset ──────────────────────────────────────────────────────────────────── */
*, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }
html, body { height: 100%; }
body { font-family: var(--sans); background: var(--bg); color: var(--text); font-size: 14px; line-height: 1.6; }
button { font-family: inherit; cursor: pointer; border: none; background: none; }
input, textarea, select { font-family: inherit; }
a { color: var(--accent); text-decoration: none; }

/* ── Layout ─────────────────────────────────────────────────────────────────── */
#app { display: flex; height: 100vh; overflow: hidden; }

#sidebar {
  width: var(--sidebar-w);
  min-width: var(--sidebar-w);
  background: var(--bg-1);
  border-right: 1px solid var(--border);
  display: flex;
  flex-direction: column;
  overflow: hidden;
}

#main {
  flex: 1;
  overflow-y: auto;
  position: relative;
}

/* ── Sidebar ─────────────────────────────────────────────────────────────────── */
.sidebar-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 16px 14px;
  border-bottom: 1px solid var(--border);
}

.logo {
  display: flex;
  align-items: center;
  gap: 8px;
  font-family: var(--mono);
  font-size: 14px;
  letter-spacing: 0.01em;
}

.logo-icon { color: var(--accent); font-size: 18px; }
.logo-text { color: var(--text-2); }
.logo-text b { color: var(--text); }

#project-list {
  flex: 1;
  overflow-y: auto;
  padding: 8px 0;
}

.nav-empty { padding: 20px 16px; color: var(--text-3); font-size: 12px; }

.nav-project {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 14px;
  cursor: pointer;
  border-left: 2px solid transparent;
  transition: all 0.15s;
  color: var(--text-2);
}

.nav-project:hover { background: var(--bg-2); color: var(--text); }
.nav-project.active { border-left-color: var(--accent); background: var(--bg-2); color: var(--text); }

.nav-project-dot {
  width: 7px; height: 7px;
  border-radius: 50%;
  background: var(--bg-3);
  border: 1px solid var(--border-light);
  flex-shrink: 0;
}
.nav-project.active .nav-project-dot { background: var(--accent); border-color: var(--accent); }

.nav-project-name {
  font-size: 13px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.nav-project-meta {
  margin-left: auto;
  font-family: var(--mono);
  font-size: 10px;
  color: var(--text-3);
}

.sidebar-footer {
  padding: 12px 14px;
  border-top: 1px solid var(--border);
}

/* ── Views ───────────────────────────────────────────────────────────────────── */
.view { display: none; }
.view.active { display: block; }

/* ── Welcome ─────────────────────────────────────────────────────────────────── */
.welcome-content {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  height: 100vh;
  gap: 16px;
  color: var(--text-2);
  text-align: center;
}

.welcome-icon { font-size: 48px; color: var(--accent); opacity: 0.4; }
.welcome-content h1 { font-size: 28px; font-weight: 300; color: var(--text); }
.welcome-content p { font-size: 14px; }

/* ── Project view ────────────────────────────────────────────────────────────── */
.project-header {
  padding: 24px 32px 0;
  border-bottom: 1px solid var(--border);
}

.project-title-row {
  display: flex;
  align-items: baseline;
  gap: 12px;
  margin-bottom: 4px;
}

.project-title {
  font-size: 20px;
  font-weight: 600;
}

.project-endpoint {
  font-family: var(--mono);
  font-size: 11px;
  color: var(--text-3);
  background: var(--bg-2);
  padding: 2px 8px;
  border-radius: 3px;
  border: 1px solid var(--border);
}

.tab-bar {
  display: flex;
  gap: 0;
  margin-top: 16px;
}

.tab-btn {
  padding: 8px 18px;
  font-size: 13px;
  color: var(--text-3);
  border-bottom: 2px solid transparent;
  transition: all 0.15s;
  font-family: var(--mono);
  letter-spacing: 0.02em;
}

.tab-btn:hover { color: var(--text-2); }
.tab-btn.active { color: var(--accent); border-bottom-color: var(--accent); }

.tab-content { display: none; padding: 24px 32px; }
.tab-content.active { display: block; }

/* ── Cards / panels ──────────────────────────────────────────────────────────── */
.card {
  background: var(--bg-1);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  padding: 20px;
}

.panel-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 16px;
}

.panel-title {
  font-size: 13px;
  font-weight: 600;
  color: var(--text-2);
  letter-spacing: 0.06em;
  text-transform: uppercase;
  font-family: var(--mono);
}

/* ── Table ───────────────────────────────────────────────────────────────────── */
.data-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 13px;
}

.data-table th {
  text-align: left;
  padding: 8px 12px;
  font-family: var(--mono);
  font-size: 10px;
  letter-spacing: 0.08em;
  text-transform: uppercase;
  color: var(--text-3);
  border-bottom: 1px solid var(--border);
  font-weight: 500;
}

.data-table td {
  padding: 10px 12px;
  border-bottom: 1px solid var(--border);
  vertical-align: top;
  color: var(--text-2);
}

.data-table tr:last-child td { border-bottom: none; }
.data-table tr:hover td { background: var(--bg-2); }

.data-table .col-query { max-width: 300px; color: var(--text); }
.data-table .col-answer { max-width: 260px; }
.data-table .col-mono { font-family: var(--mono); font-size: 11px; }

.truncate {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  display: block;
}

/* ── Scores ──────────────────────────────────────────────────────────────────── */
.score-pill {
  display: inline-block;
  font-family: var(--mono);
  font-size: 11px;
  padding: 2px 7px;
  border-radius: 3px;
  font-weight: 500;
}

.score-high { background: var(--green-dim); color: var(--green); }
.score-mid { background: var(--yellow-dim); color: var(--yellow); }
.score-low { background: var(--red-dim); color: var(--red); }

.status-badge {
  font-family: var(--mono);
  font-size: 10px;
  padding: 2px 7px;
  border-radius: 3px;
  text-transform: uppercase;
  letter-spacing: 0.04em;
}
.status-success { background: var(--green-dim); color: var(--green); }
.status-error { background: var(--red-dim); color: var(--red); }
.status-pending { background: var(--bg-3); color: var(--text-3); }
.status-running { background: var(--accent-dim); color: var(--accent); }
.status-completed { background: var(--green-dim); color: var(--green); }

/* ── Metrics grid ────────────────────────────────────────────────────────────── */
.metrics-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(140px, 1fr));
  gap: 12px;
  margin-bottom: 24px;
}

.metric-card {
  background: var(--bg-2);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  padding: 16px;
}

.metric-label {
  font-family: var(--mono);
  font-size: 10px;
  text-transform: uppercase;
  letter-spacing: 0.06em;
  color: var(--text-3);
  margin-bottom: 8px;
}

.metric-value {
  font-family: var(--mono);
  font-size: 24px;
  font-weight: 500;
  color: var(--text);
}

.metric-unit { font-size: 12px; color: var(--text-3); margin-left: 2px; }

/* ── Progress bar ────────────────────────────────────────────────────────────── */
.progress-wrap {
  background: var(--bg-3);
  border-radius: 3px;
  height: 4px;
  overflow: hidden;
  margin: 8px 0;
}

.progress-bar {
  height: 100%;
  background: var(--accent);
  transition: width 0.3s ease;
  border-radius: 3px;
}

/* ── Buttons ─────────────────────────────────────────────────────────────────── */
.btn-primary {
  background: var(--accent);
  color: #fff;
  padding: 8px 18px;
  border-radius: var(--radius);
  font-size: 13px;
  font-weight: 500;
  transition: background 0.15s;
}
.btn-primary:hover { background: var(--accent-hover); }
.btn-primary:disabled { opacity: 0.4; cursor: not-allowed; }

.btn-secondary {
  background: var(--bg-3);
  color: var(--text-2);
  padding: 8px 16px;
  border-radius: var(--radius);
  font-size: 13px;
  border: 1px solid var(--border);
  transition: all 0.15s;
}
.btn-secondary:hover { border-color: var(--border-light); color: var(--text); }

.btn-danger {
  background: var(--red-dim);
  color: var(--red);
  padding: 6px 12px;
  border-radius: var(--radius);
  font-size: 12px;
  border: 1px solid transparent;
  transition: all 0.15s;
}
.btn-danger:hover { border-color: var(--red); }

.btn-icon {
  width: 28px; height: 28px;
  display: flex; align-items: center; justify-content: center;
  border-radius: var(--radius);
  font-size: 18px;
  color: var(--text-3);
  transition: all 0.15s;
  background: var(--bg-2);
  border: 1px solid var(--border);
}
.btn-icon:hover { color: var(--text); border-color: var(--border-light); }

.btn-text {
  color: var(--text-3);
  font-size: 12px;
  padding: 6px 8px;
  border-radius: var(--radius);
  transition: all 0.15s;
  width: 100%;
  text-align: left;
}
.btn-text:hover { color: var(--text-2); background: var(--bg-2); }

.btn-sm {
  padding: 4px 10px;
  font-size: 12px;
  border-radius: 4px;
}

.btn-row { display: flex; gap: 8px; align-items: center; flex-wrap: wrap; }

/* ── Forms ───────────────────────────────────────────────────────────────────── */
.form-group { margin-bottom: 16px; }
.form-group label { display: block; font-size: 12px; color: var(--text-3); margin-bottom: 6px; font-family: var(--mono); letter-spacing: 0.04em; }

.form-control {
  width: 100%;
  background: var(--bg-2);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  color: var(--text);
  padding: 8px 12px;
  font-size: 13px;
  transition: border-color 0.15s;
}
.form-control:focus { outline: none; border-color: var(--accent); }
.form-control::placeholder { color: var(--text-3); }

textarea.form-control { resize: vertical; min-height: 80px; }

select.form-control { cursor: pointer; }

/* ── Modal ───────────────────────────────────────────────────────────────────── */
#modal-overlay {
  position: fixed; inset: 0;
  background: rgba(0,0,0,0.7);
  display: flex; align-items: center; justify-content: center;
  z-index: 100;
  backdrop-filter: blur(2px);
}
#modal-overlay.hidden { display: none; }

#modal-box {
  background: var(--bg-1);
  border: 1px solid var(--border);
  border-radius: 10px;
  padding: 28px;
  min-width: 420px;
  max-width: 600px;
  width: 100%;
  max-height: 90vh;
  overflow-y: auto;
  position: relative;
}

#modal-close {
  position: absolute; top: 14px; right: 14px;
  color: var(--text-3); font-size: 16px;
  width: 28px; height: 28px;
  display: flex; align-items: center; justify-content: center;
  border-radius: 4px;
  transition: all 0.15s;
}
#modal-close:hover { color: var(--text); background: var(--bg-3); }

.modal-title {
  font-size: 16px;
  font-weight: 600;
  margin-bottom: 20px;
  color: var(--text);
}

/* ── Toast ───────────────────────────────────────────────────────────────────── */
#toast-container {
  position: fixed; bottom: 24px; right: 24px;
  display: flex; flex-direction: column; gap: 8px;
  z-index: 200;
}

.toast {
  background: var(--bg-2);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  padding: 10px 16px;
  font-size: 13px;
  color: var(--text);
  animation: slideIn 0.2s ease;
  min-width: 240px;
}
.toast.success { border-left: 3px solid var(--green); }
.toast.error { border-left: 3px solid var(--red); }
.toast.info { border-left: 3px solid var(--accent); }

@keyframes slideIn {
  from { opacity: 0; transform: translateX(20px); }
  to { opacity: 1; transform: translateX(0); }
}

/* ── Misc ────────────────────────────────────────────────────────────────────── */
.section-gap { margin-bottom: 28px; }
.text-muted { color: var(--text-3); font-size: 12px; }
.text-mono { font-family: var(--mono); }
.divider { border: none; border-top: 1px solid var(--border); margin: 20px 0; }

.empty-state {
  text-align: center;
  padding: 40px;
  color: var(--text-3);
  font-size: 13px;
}

.spinner {
  display: inline-block;
  width: 14px; height: 14px;
  border: 2px solid var(--border);
  border-top-color: var(--accent);
  border-radius: 50%;
  animation: spin 0.6s linear infinite;
}

@keyframes spin { to { transform: rotate(360deg); } }

.inline-edit-row {
  display: flex; gap: 8px; align-items: flex-start;
}
.inline-edit-row .form-control { flex: 1; }

.chip {
  display: inline-block;
  font-family: var(--mono);
  font-size: 10px;
  padding: 2px 6px;
  border-radius: 3px;
  background: var(--bg-3);
  border: 1px solid var(--border);
  color: var(--text-3);
}

/* ── Settings page ───────────────────────────────────────────────────────────── */
.settings-layout {
  max-width: 600px;
  padding: 32px;
}

.settings-section {
  margin-bottom: 32px;
}

.settings-section-title {
  font-family: var(--mono);
  font-size: 11px;
  text-transform: uppercase;
  letter-spacing: 0.08em;
  color: var(--accent);
  margin-bottom: 16px;
  padding-bottom: 8px;
  border-bottom: 1px solid var(--border);
}

.settings-row {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 12px;
}

.settings-row label {
  width: 160px;
  min-width: 160px;
  font-size: 12px;
  color: var(--text-2);
  font-family: var(--mono);
}

.settings-row .form-control { flex: 1; }

.status-dot {
  width: 8px; height: 8px;
  border-radius: 50%;
  background: var(--text-3);
  flex-shrink: 0;
}
.status-dot.online { background: var(--green); box-shadow: 0 0 6px var(--green); }
.status-dot.offline { background: var(--red); }

/* ── Run results detail ──────────────────────────────────────────────────────── */
.result-row-expanded {
  background: var(--bg-2);
  padding: 16px;
  border-radius: var(--radius);
  margin: 4px 0;
  border: 1px solid var(--border);
  font-size: 12px;
}

.result-row-expanded .label {
  color: var(--text-3);
  font-family: var(--mono);
  font-size: 10px;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  margin-bottom: 4px;
}

.result-row-expanded .value {
  color: var(--text);
  white-space: pre-wrap;
  word-break: break-word;
}

.scores-row {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
  margin-top: 8px;
}

/* Scrollbar */
::-webkit-scrollbar { width: 6px; }
::-webkit-scrollbar-track { background: transparent; }
::-webkit-scrollbar-thumb { background: var(--border); border-radius: 3px; }
::-webkit-scrollbar-thumb:hover { background: var(--border-light); }

/* ── Nuova UI Evaluate ──────────────────────────────────────────────────────── */
.status-icon { display: inline-flex; align-items: center; justify-content: center; width: 20px; height: 20px; border-radius: 50%; }
.status-icon svg { width: 14px; height: 14px; }
.status-icon.success { background: var(--green-dim); color: var(--green); }
.status-icon.pending { background: var(--bg-3); color: var(--text-3); }
.status-icon.error { background: var(--red-dim); color: var(--red); }
.status-icon.running { background: var(--accent-dim); color: var(--accent); animation: pulse 1.5s infinite; }

.eval-bars-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; margin-top: 12px; padding-top: 12px; border-top: 1px dashed var(--border); }
.bar-row { display: flex; align-items: center; gap: 10px; font-size: 11px; font-family: var(--mono); }
.bar-label { width: 90px; color: var(--text-3); }
.bar-track { flex: 1; height: 6px; background: var(--bg-3); border-radius: 3px; overflow: hidden; }
.bar-fill { height: 100%; border-radius: 3px; }
.bar-val { width: 24px; text-align: right; color: var(--text); }

@keyframes pulse {
  0% { transform: scale(1); opacity: 1; }
  50% { transform: scale(1.15); opacity: 0.7; }
  100% { transform: scale(1); opacity: 1; }
}

--- END OF FILE: app/static/css/main.css ---
----------------------------------------

--- START OF FILE: doc/RagTester-full.md ---

# Project Context: RagTester

================================================================================
### PROJECT STRUCTURE ###
================================================================================

> Total Size: 171.96 KB | Est. Tokens: ~44,022
📁 RagTester/
├── 📄 .gitignore (0.0% | ~5t)
├── 📄 README.md (1.8% | ~789t)
├── 📁 app/ (65.3% | ~28.8k t)
│   ├── 📄 __init__.py (1.1% | ~483t)
│   ├── 📄 database.py (2.8% | ~1.2k t)
│   ├── 📁 routes/ (11.8% | ~5.2k t)
│   │   ├── 📄 dataset.py (4.3% | ~1.9k t)
│   │   ├── 📄 projects.py (1.8% | ~771t)
│   │   ├── 📄 runs.py (4.4% | ~2.0k t)
│   │   └── 📄 settings.py (1.3% | ~580t)
│   ├── 📁 services/ (12.7% | ~5.6k t)
│   │   ├── 📄 doc_parser.py (0.9% | ~403t)
│   │   ├── 📄 evaluator.py (2.9% | ~1.3k t)
│   │   ├── 📄 exporter.py (2.2% | ~956t)
│   │   ├── 📄 llm_client.py (1.8% | ~799t)
│   │   ├── 📄 question_gen.py (1.7% | ~739t)
│   │   └── 📄 runner.py (3.2% | ~1.4k t)
│   ├── 📁 static/ (35.8% | ~15.7k t)
│   │   ├── 📁 css/ (9.9% | ~4.4k t)
│   │   │   └── 📄 main.css (9.9% | ~4.4k t)
│   │   └── 📁 js/ (25.8% | ~11.4k t)
│   │       ├── 📄 api.js (1.8% | ~791t)
│   │       ├── 📄 app.js (3.1% | ~1.4k t)
│   │       ├── 📄 ui.js (2.0% | ~872t)
│   │       └── 📁 views/ (18.9% | ~8.3k t)
│   │           ├── 📄 dataset.js (5.8% | ~2.5k t)
│   │           ├── 📄 projects.js (1.2% | ~523t)
│   │           ├── 📄 runs.js (7.7% | ~3.4k t)
│   │           └── 📄 settings.js (4.2% | ~1.9k t)
│   └── 📁 templates/ (1.2% | ~544t)
│       └── 📄 index.html (1.2% | ~544t)
├── 📁 data/ (32.6% | ~14.3k t)
│   └── 🗄️ rag_tester.db (32.6% | ~14.3k t)
├── 📄 requirements.txt (0.1% | ~42t)
└── 📄 run.py (0.2% | ~93t)


================================================================================
### FILE CONTENTS ###
================================================================================

--- START OF FILE: .gitignore ---

.env
.venv/
venv/

--- END OF FILE: .gitignore ---
----------------------------------------

--- START OF FILE: README.md ---

# RAG Tester

Framework web per testare sistemi RAG in modo metodologico e riproducibile.

## Setup

```bash
# 1. Installa dipendenze
pip install -r requirements.txt

# 2. Configura l'ambiente
cp .env.example .env
# Edita .env con i tuoi valori

# 3. Avvia
python run.py
# → http://localhost:5000
```

## Struttura

```
rag_tester/
├── app/
│   ├── __init__.py          # Flask app factory
│   ├── database.py          # SQLite schema + context manager
│   ├── routes/
│   │   ├── projects.py      # CRUD progetti e versioni
│   │   ├── dataset.py       # Golden dataset, upload docs, gen domande
│   │   ├── runs.py          # Test run: crea, esegui, valuta
│   │   └── settings.py      # Config globale (provider, modelli)
│   └── services/
│       ├── llm_client.py    # Abstraction Ollama / Google Gemini
│       ├── question_gen.py  # Generazione domande da documenti
│       ├── runner.py        # Query RAG endpoint, salva risultati
│       ├── evaluator.py     # LLM-as-judge scoring (4 metriche)
│       ├── exporter.py      # Export JSON nel formato legacy
│       └── doc_parser.py    # Parser documenti (md, txt, pdf)
├── data/
│   └── rag_tester.db        # SQLite (auto-creato)
├── run.py                   # Entry point
├── requirements.txt
└── .env.example
```

## Flusso di lavoro

### 1. Crea un progetto
- Nome, endpoint RAG, descrizione opzionale
- Puoi aggiungere versioni (v1, v2, ...) per tracciare evoluzioni del RAG

### 2. Carica documenti e genera il Golden Dataset
- Carica file `.md` o `.txt` (`.pdf` con `pypdf` installato)
- Genera domande automaticamente con l'LLM configurato
- Aggiungi / modifica domande manualmente
- Esporta il dataset in JSON compatibile con il formato legacy

### 3. Crea ed esegui una Run
- Ogni run registra: modello RAG, embedding, top_k, endpoint
- Progresso in tempo reale durante l'esecuzione
- Riprendibile: i risultati pending vengono completati senza ripartire da zero

### 4. Valuta
- Usa il pulsante "Evaluate" su una run completata
- LLM-as-judge calcola 4 metriche per ogni risposta (0-100)
- Dashboard con medie aggregate
- Esporta risultati in JSON (con o senza valutazioni)

## Provider LLM

Le impostazioni si configurano dall'interfaccia (⚙ Settings) o dal `.env`.

| Fase             | Setting key          |
|------------------|----------------------|
| Generazione QA   | `question_gen_model` |
| Evaluazione      | `evaluator_model`    |

Se i model override sono vuoti, si usa il modello di default del provider scelto.

## Aggiungere supporto PDF

```bash
pip install pypdf
```

Il parser è già implementato in `app/services/doc_parser.py`.

## Estendibilità

- **Nuovi formati documento**: aggiungi una funzione in `doc_parser.py` e registrala in `PARSERS`
- **Nuovi provider LLM**: estendi `llm_client.py` con una nuova classe e aggiornala in `get_llm_client()`
- **Script di confronto run**: file di confronto già implementato ma non integrato: l'integrazione avviene in `services/` senza toccare il resto


--- END OF FILE: README.md ---
----------------------------------------

--- START OF FILE: requirements.txt ---

flask>=3.0
python-dotenv>=1.0
httpx>=0.27
tqdm>=4.66
# Cloud evaluation
google-genai>=1.0
# PDF support (optional — install if you need .pdf uploads)
# pypdf>=4.0


--- END OF FILE: requirements.txt ---
----------------------------------------

--- START OF FILE: run.py ---

#!/usr/bin/env python3
"""Entry point — run with: python run.py"""
import os
from app import create_app

app = create_app()

if __name__ == "__main__":
    port = int(os.getenv("PORT", 5000))
    debug = os.getenv("FLASK_DEBUG", "false").lower() == "true"
    print(f"\n  RAG Tester  →  http://localhost:{port}\n")
    app.run(host="0.0.0.0", port=port, debug=debug)


--- END OF FILE: run.py ---
----------------------------------------

--- START OF FILE: app/__init__.py ---

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv
from flask import Flask, render_template

# Load .env from project root
load_dotenv(Path(__file__).parent.parent / ".env", override=False)


def create_app() -> Flask:
    app = Flask(__name__, template_folder="templates", static_folder="static")
    app.secret_key = os.getenv("FLASK_SECRET", "dev-secret-change-me")

    # Initialize DB
    from .database import init_db
    init_db()

    # Seed settings from .env if not already set
    _seed_settings_from_env()

    # Register blueprints
    from .routes.projects import bp as projects_bp
    from .routes.dataset import bp as dataset_bp
    from .routes.runs import bp as runs_bp
    from .routes.settings import bp as settings_bp

    app.register_blueprint(projects_bp)
    app.register_blueprint(dataset_bp)
    app.register_blueprint(runs_bp)
    app.register_blueprint(settings_bp)

    @app.get("/")
    def index():
        return render_template("index.html")

    return app


def _seed_settings_from_env() -> None:
    """Write .env values into settings table (only if the DB value is empty)."""
    from .database import get_db

    env_map = {
        "OLLAMA_BASE_URL": "ollama_base_url",
        "OLLAMA_MODEL": "ollama_model",
        "EMBEDDING_MODEL": "ollama_embed_model",
        "GOOGLE_API_KEY": "google_api_key",
        "GOOGLE_MODEL": "google_model",
        "LLM_PROVIDER": "llm_provider",
    }
    with get_db() as conn:
        for env_key, db_key in env_map.items():
            val = os.getenv(env_key, "").strip()
            if val:
                conn.execute(
                    """INSERT INTO settings (key, value)
                       VALUES (?, ?)
                       ON CONFLICT(key) DO UPDATE SET value = excluded.value
                       WHERE settings.value = ''""",
                    (db_key, val),
                )


--- END OF FILE: app/__init__.py ---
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
"""


--- END OF FILE: app/database.py ---
----------------------------------------

--- START OF FILE: app/services/doc_parser.py ---

"""
Document parser.
Currently supports Markdown and plain text.
Easy to extend: add a new entry to PARSERS dict.
"""
from __future__ import annotations

import logging
from pathlib import Path

logger = logging.getLogger(__name__)


def parse_document(filename: str, raw_bytes: bytes) -> str:
    """
    Extract plain text from uploaded document bytes.
    Dispatches by file extension.
    """
    ext = Path(filename).suffix.lower()
    parser = PARSERS.get(ext, _parse_text)
    try:
        return parser(raw_bytes)
    except Exception as exc:
        logger.warning("Failed to parse %s with %s: %s", filename, parser.__name__, exc)
        return raw_bytes.decode("utf-8", errors="replace")


def _parse_text(raw: bytes) -> str:
    return raw.decode("utf-8", errors="replace")


def _parse_markdown(raw: bytes) -> str:
    # Markdown is plain text — strip any HTML tags if present
    import re
    text = raw.decode("utf-8", errors="replace")
    text = re.sub(r"<[^>]+>", "", text)
    return text


def _parse_pdf(raw: bytes) -> str:
    """PDF support via pypdf (optional dependency)."""
    import io
    try:
        from pypdf import PdfReader
        reader = PdfReader(io.BytesIO(raw))
        pages = [page.extract_text() or "" for page in reader.pages]
        return "\n\n".join(pages)
    except ImportError:
        raise RuntimeError("Install pypdf to support PDF files: pip install pypdf")


# Extension → parser function
PARSERS: dict[str, callable] = {
    ".md":   _parse_markdown,
    ".txt":  _parse_text,
    ".pdf":  _parse_pdf,
}

SUPPORTED_EXTENSIONS = list(PARSERS.keys())


--- END OF FILE: app/services/doc_parser.py ---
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
            progress_callback(i + 1, total, row["query"])

        # Small delay to avoid rate-limiting on cloud providers
        if provider == "google":
            time.sleep(0.5)

    logger.info("Evaluation complete for run %d", run_id)


--- END OF FILE: app/services/evaluator.py ---
----------------------------------------

--- START OF FILE: app/services/exporter.py ---

"""
Export service.
Converts DB records to the original JSON format used by run_tests.py / evaluate_tests.py.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone

from ..database import get_db


def export_run_json(run_id: int, include_evaluations: bool = False) -> dict:
    """Build the full run JSON matching the legacy format."""
    with get_db() as conn:
        run = conn.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
        if not run:
            raise ValueError(f"Run {run_id} not found")

        results = conn.execute(
            "SELECT * FROM run_results WHERE run_id = ? ORDER BY id",
            (run_id,),
        ).fetchall()

        # Evaluations indexed by result_id
        evals = {}
        if include_evaluations:
            rows = conn.execute(
                """SELECT e.*, rr.id as rr_id
                   FROM evaluations e
                   JOIN run_results rr ON rr.id = e.result_id
                   WHERE rr.run_id = ?""",
                (run_id,),
            ).fetchall()
            for row in rows:
                evals[row["result_id"]] = dict(row)

    run_dict = dict(run)
    metadata = {
        "timestamp": run_dict.get("started_at") or run_dict.get("created_at"),
        "rag_model": run_dict.get("rag_model", ""),
        "embedding_model": run_dict.get("embedding_model", ""),
        "retriever_config": {"top_k": run_dict.get("top_k", 8)},
        "evaluator_model": None,
        "hardware_info": {},
    }

    items = []
    for i, row in enumerate(results, 1):
        r = dict(row)

        # Deserialize JSON strings
        retrieved_contexts = r.get("retrieved_contexts")
        if isinstance(retrieved_contexts, str):
            try:
                retrieved_contexts = json.loads(retrieved_contexts)
            except Exception:
                retrieved_contexts = []

        retrieval_scores = r.get("retrieval_scores")
        if isinstance(retrieval_scores, str):
            try:
                retrieval_scores = json.loads(retrieval_scores)
            except Exception:
                retrieval_scores = []

        item = {
            "id": i,
            "category": r.get("category", "standard"),
            "query": r.get("query", ""),
            "expected_answer": r.get("expected_answer", ""),
            "generated_answer": r.get("generated_answer", ""),
            "retrieved_contexts": retrieved_contexts or [],
            "latency_sec": r.get("latency_sec", 0.0),
            "status": r.get("status", "pending"),
            "n_retrieved": r.get("n_retrieved", 0),
            "retrieval_scores": retrieval_scores or [],
            "output_token_count": r.get("output_token_count", 0),
        }

        if include_evaluations and r["id"] in evals:
            ev = evals[r["id"]]
            item["evaluation"] = {
                "model": ev["evaluator_model"],
                "answer_correctness": ev["answer_correctness"],
                "context_relevance": ev["context_relevance"],
                "faithfulness": ev["faithfulness"],
                "answer_relevance": ev["answer_relevance"],
            }
            metadata["evaluator_model"] = ev["evaluator_model"]

        items.append(item)

    return {"run_metadata": metadata, "results": items}


def export_golden_dataset_json(project_id: int) -> list[dict]:
    with get_db() as conn:
        items = conn.execute(
            "SELECT * FROM golden_items WHERE project_id = ? ORDER BY id",
            (project_id,),
        ).fetchall()
    return [
        {
            "query": row["query"],
            "expected_answer": row["expected_answer"],
            "source_file": row["source_file"] or "",
            "category": row["category"],
        }
        for row in items
    ]


--- END OF FILE: app/services/exporter.py ---
----------------------------------------

--- START OF FILE: app/services/llm_client.py ---

"""
LLM client abstraction.
Supports: Ollama (local) and Google Gemini (cloud).
Provider and model are resolved at call time from settings.
"""
from __future__ import annotations

import json
import logging
from typing import Any

import httpx

logger = logging.getLogger(__name__)


class OllamaClient:
    def __init__(self, base_url: str, model: str):
        self.base_url = base_url.rstrip("/")
        self.model = model

    def generate(self, prompt: str, temperature: float = 0.7) -> str:
        url = f"{self.base_url}/api/generate"
        payload = {
            "model": self.model,
            "prompt": prompt,
            "stream": False,
            "options": {"temperature": temperature},
        }
        with httpx.Client(timeout=120) as client:
            resp = client.post(url, json=payload)
            resp.raise_for_status()
            return resp.json().get("response", "").strip()

    def list_models(self) -> list[str]:
        try:
            with httpx.Client(timeout=10) as client:
                resp = client.get(f"{self.base_url}/api/tags")
                resp.raise_for_status()
                return [m["name"] for m in resp.json().get("models", [])]
        except Exception as exc:
            logger.warning("Cannot list Ollama models: %s", exc)
            return []


class GeminiClient:
    def __init__(self, api_key: str, model: str):
        self.api_key = api_key
        self.model = model

    def generate(self, prompt: str, temperature: float = 0.2) -> str:
        from google import genai
        from google.genai import types as genai_types
        import os
        os.environ["GOOGLE_API_KEY"] = self.api_key
        client = genai.Client()
        resp = client.models.generate_content(
            model=self.model,
            contents=prompt,
            config=genai_types.GenerateContentConfig(
                temperature=temperature,
                max_output_tokens=2048,
            ),
        )
        return (resp.text or "").strip()

    def list_models(self) -> list[str]:
        return [
            "gemini-2.0-flash",
            "gemini-2.0-flash-lite",
            "gemini-1.5-pro",
            "gemini-1.5-flash",
        ]


def get_llm_client(settings: dict[str, str], role: str = "default") -> OllamaClient | GeminiClient:
    """
    Build the right client based on settings.
    role: 'question_gen' | 'evaluator' | 'default'
    If role-specific model is set, it overrides the global model.
    """
    provider = settings.get("llm_provider", "ollama")

    if provider == "google":
        base_model = settings.get("google_model", "gemini-2.0-flash")
        role_model = settings.get(f"{role}_model", "").strip()
        model = role_model or base_model
        return GeminiClient(
            api_key=settings.get("google_api_key", ""),
            model=model,
        )
    else:
        base_model = settings.get("ollama_model", "llama3.2")
        role_model = settings.get(f"{role}_model", "").strip()
        model = role_model or base_model
        return OllamaClient(
            base_url=settings.get("ollama_base_url", "http://localhost:11434"),
            model=model,
        )


--- END OF FILE: app/services/llm_client.py ---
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
    "category": "standard"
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
    prompt = _GENERATION_PROMPT.format(
        source_file=source_file,
        n=n_questions,
        text=content,
    )

    try:
        raw = client.generate(prompt, temperature=0.7)
        items = _extract_json_array(raw)
    except Exception as exc:
        logger.error("LLM call failed during question generation: %s", exc)
        return []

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
                    generated_answer = ?,
                    retrieved_contexts = ?,
                    latency_sec = ?,
                    status = ?,
                    n_retrieved = ?,
                    retrieval_scores = ?,
                    output_token_count = ?
                WHERE id = ?""",
                (
                    answer,
                    json.dumps(contexts, ensure_ascii=False),
                    latency,
                    status,
                    len(contexts),
                    json.dumps(scores),
                    token_count,
                    row["id"],
                ),
            )

        if progress_callback:
            progress_callback(i + 1, total, row["query"], status)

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

--- START OF FILE: app/templates/index.html ---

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
      </div>

      <nav id="project-list">
        <div class="nav-empty">No projects yet</div>
      </nav>

      <div class="sidebar-footer">
        <button id="btn-settings" class="btn-text">⚙ Settings</button>
      </div>
    </aside>

    <!-- Main content area -->
    <main id="main">
      <div id="view-welcome" class="view active">
        <div class="welcome-content">
          <span class="welcome-icon">◈</span>
          <h1>RAG Tester</h1>
          <p>Select a project or create a new one to begin.</p>
          <button class="btn-primary" onclick="openNewProjectModal()">New Project</button>
        </div>
      </div>

      <div id="view-project" class="view"></div>
      <div id="view-settings" class="view"></div>
    </main>
  </div>

  <!-- Modals container -->
  <div id="modal-overlay" class="hidden">
    <div id="modal-box">
      <button id="modal-close" onclick="closeModal()">✕</button>
      <div id="modal-content"></div>
    </div>
  </div>

  <div id="toast-container"></div>

  <script src="/static/js/api.js"></script>
  <script src="/static/js/ui.js"></script>
  <script src="/static/js/views/projects.js"></script>
  <script src="/static/js/views/dataset.js"></script>
  <script src="/static/js/views/runs.js"></script>
  <script src="/static/js/views/settings.js"></script>
  <script src="/static/js/app.js"></script>
</body>
</html>


--- END OF FILE: app/templates/index.html ---
----------------------------------------

--- START OF FILE: app/routes/dataset.py ---

from __future__ import annotations

import threading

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
    job_key = f"{project_id}_{doc_id}"

    if _gen_jobs.get(job_key, {}).get("status") == "running":
        return jsonify({"error": "Generation already in progress"}), 409

    with get_db() as conn:
        if doc_id:
            doc = conn.execute(
                "SELECT * FROM documents WHERE id = ? AND project_id = ?",
                (doc_id, project_id),
            ).fetchone()
            docs = [doc] if doc else []
        else:
            docs = conn.execute(
                "SELECT * FROM documents WHERE project_id = ?",
                (project_id,),
            ).fetchall()

    if not docs:
        return jsonify({"error": "No documents found"}), 404

    settings = _get_settings()
    _gen_jobs[job_key] = {"status": "running", "added": 0, "error": None}

    def _run():
        total_added = 0
        try:
            for doc in docs:
                items = generate_questions_from_document(
                    content=doc["content"],
                    source_file=doc["filename"],
                    settings=settings,
                    n_questions=n_questions,
                )
                with get_db() as conn:
                    for item in items:
                        conn.execute(
                            """INSERT INTO golden_items
                               (project_id, query, expected_answer, source_file, category)
                               VALUES (?, ?, ?, ?, ?)""",
                            (
                                project_id,
                                item["query"],
                                item["expected_answer"],
                                item["source_file"],
                                item["category"],
                            ),
                        )
                        total_added += 1
            _gen_jobs[job_key] = {"status": "done", "added": total_added, "error": None}
        except Exception as exc:
            _gen_jobs[job_key] = {"status": "error", "added": total_added, "error": str(exc)}

    threading.Thread(target=_run, daemon=True).start()
    return jsonify({"job_key": job_key, "status": "running"}), 202


@bp.get("/generate/status/<path:job_key>")
def generation_status(project_id: int, job_key: str):
    job = _gen_jobs.get(job_key, {"status": "unknown"})
    return jsonify(job)


# ── Export ────────────────────────────────────────────────────────────────────

@bp.get("/export")
def export_dataset(project_id: int):
    data = export_golden_dataset_json(project_id)
    return jsonify(data)


--- END OF FILE: app/routes/dataset.py ---
----------------------------------------

--- START OF FILE: app/routes/projects.py ---

from __future__ import annotations

from flask import Blueprint, jsonify, request

from ..database import get_db

bp = Blueprint("projects", __name__, url_prefix="/api/projects")


@bp.get("/")
def list_projects():
    with get_db() as conn:
        rows = conn.execute(
            """SELECT p.*, COUNT(DISTINCT gi.id) as dataset_size,
                      COUNT(DISTINCT r.id) as run_count
               FROM projects p
               LEFT JOIN golden_items gi ON gi.project_id = p.id
               LEFT JOIN runs r ON r.project_id = p.id
               GROUP BY p.id ORDER BY p.updated_at DESC"""
        ).fetchall()
    return jsonify([dict(r) for r in rows])


@bp.post("/")
def create_project():
    data = request.json
    name = (data.get("name") or "").strip()
    endpoint = (data.get("endpoint") or "").strip()
    if not name or not endpoint:
        return jsonify({"error": "name and endpoint are required"}), 400

    with get_db() as conn:
        cur = conn.execute(
            "INSERT INTO projects (name, description, endpoint) VALUES (?, ?, ?)",
            (name, data.get("description", ""), endpoint),
        )
        project_id = cur.lastrowid
        conn.execute(
            "INSERT INTO project_versions (project_id, version, notes) VALUES (?, 'v1', 'Initial version')",
            (project_id,),
        )
    return jsonify({"id": project_id}), 201


@bp.get("/<int:project_id>")
def get_project(project_id: int):
    with get_db() as conn:
        row = conn.execute(
            "SELECT * FROM projects WHERE id = ?", (project_id,)
        ).fetchone()
        if not row:
            return jsonify({"error": "Not found"}), 404
        versions = conn.execute(
            "SELECT * FROM project_versions WHERE project_id = ? ORDER BY created_at",
            (project_id,),
        ).fetchall()
    result = dict(row)
    result["versions"] = [dict(v) for v in versions]
    return jsonify(result)


@bp.put("/<int:project_id>")
def update_project(project_id: int):
    data = request.json
    with get_db() as conn:
        conn.execute(
            """UPDATE projects SET name = ?, description = ?, endpoint = ?,
               updated_at = strftime('%Y-%m-%dT%H:%M:%SZ','now')
               WHERE id = ?""",
            (data.get("name"), data.get("description"), data.get("endpoint"), project_id),
        )
    return jsonify({"ok": True})


@bp.delete("/<int:project_id>")
def delete_project(project_id: int):
    with get_db() as conn:
        conn.execute("DELETE FROM projects WHERE id = ?", (project_id,))
    return jsonify({"ok": True})


@bp.post("/<int:project_id>/versions")
def add_version(project_id: int):
    data = request.json
    version = (data.get("version") or "").strip()
    if not version:
        return jsonify({"error": "version is required"}), 400
    with get_db() as conn:
        cur = conn.execute(
            "INSERT INTO project_versions (project_id, version, notes) VALUES (?, ?, ?)",
            (project_id, version, data.get("notes", "")),
        )
    return jsonify({"id": cur.lastrowid}), 201


--- END OF FILE: app/routes/projects.py ---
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

    _run_progress[run_id] = {"total": 0, "done": 0, "current_query": "", "status": "starting"}

    def _progress(done, total, query, status):
        _run_progress[run_id] = {
            "total": total, "done": done, "current_query": query, "status": "running"
        }

    def _run():
        try:
            asyncio.run(run_tests_for_run(run_id, progress_callback=_progress))
            _run_progress[run_id]["status"] = "done"
        except Exception as exc:
            _run_progress[run_id] = {"status": "error", "error": str(exc)}

    threading.Thread(target=_run, daemon=True).start()
    return jsonify({"status": "started"}), 202


@bp.post("/<int:run_id>/evaluate")
def evaluate(project_id: int, run_id: int):
    eval_key = f"eval_{run_id}"
    if _run_progress.get(eval_key, {}).get("status") == "running":
        return jsonify({"error": "Evaluation already in progress"}), 409

    settings = _get_settings()
    _run_progress[eval_key] = {"total": 0, "done": 0, "status": "starting"}

    def _progress(done, total, query):
        _run_progress[eval_key] = {"total": total, "done": done, "status": "running"}

    def _run():
        try:
            evaluate_run(run_id, settings, progress_callback=_progress)
            _run_progress[eval_key]["status"] = "done"
        except Exception as exc:
            _run_progress[eval_key] = {"status": "error", "error": str(exc)}

    threading.Thread(target=_run, daemon=True).start()
    return jsonify({"status": "started"}), 202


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

--- START OF FILE: app/routes/settings.py ---

from __future__ import annotations

from flask import Blueprint, jsonify, request

from ..database import get_db
from ..services.llm_client import OllamaClient

bp = Blueprint("settings", __name__, url_prefix="/api/settings")


@bp.get("/")
def get_settings():
    with get_db() as conn:
        rows = conn.execute("SELECT key, value FROM settings").fetchall()
    # Never expose the full API key value to the frontend
    result = {}
    for row in rows:
        if row["key"] == "google_api_key":
            val = row["value"]
            result[row["key"]] = ("*" * 8 + val[-4:]) if len(val) > 4 else ("set" if val else "")
        else:
            result[row["key"]] = row["value"]
    return jsonify(result)


@bp.put("/")
def update_settings():
    data = request.json or {}
    with get_db() as conn:
        for key, value in data.items():
            # Don't overwrite API key with masked value
            if key == "google_api_key" and value and set(value) <= {"*"}:
                continue
            conn.execute(
                """INSERT INTO settings (key, value, updated_at)
                   VALUES (?, ?, strftime('%Y-%m-%dT%H:%M:%SZ','now'))
                   ON CONFLICT(key) DO UPDATE SET value = excluded.value,
                   updated_at = excluded.updated_at""",
                (key, str(value)),
            )
    return jsonify({"ok": True})


@bp.get("/ollama/models")
def ollama_models():
    with get_db() as conn:
        rows = conn.execute("SELECT key, value FROM settings").fetchall()
    settings = {r["key"]: r["value"] for r in rows}
    client = OllamaClient(
        base_url=settings.get("ollama_base_url", "http://localhost:11434"),
        model="",
    )
    models = client.list_models()
    return jsonify({"models": models})


@bp.get("/ollama/status")
def ollama_status():
    with get_db() as conn:
        rows = conn.execute("SELECT key, value FROM settings").fetchall()
    settings = {r["key"]: r["value"] for r in rows}
    import httpx
    base_url = settings.get("ollama_base_url", "http://localhost:11434")
    try:
        with httpx.Client(timeout=5) as client:
            resp = client.get(f"{base_url}/api/tags")
            ok = resp.status_code == 200
    except Exception:
        ok = False
    return jsonify({"online": ok, "url": base_url})


--- END OF FILE: app/routes/settings.py ---
----------------------------------------

--- START OF FILE: app/static/js/api.js ---

/* Thin API wrapper over fetch */
const API = {
  async _req(method, url, body, isForm) {
    const opts = { method, headers: {} };
    if (body && !isForm) {
      opts.headers["Content-Type"] = "application/json";
      opts.body = JSON.stringify(body);
    } else if (body && isForm) {
      opts.body = body;
    }
    const res = await fetch(url, opts);
    if (!res.ok) {
      let msg = `HTTP ${res.status}`;
      try { const j = await res.json(); msg = j.error || msg; } catch {}
      throw new Error(msg);
    }
    return res.json();
  },

  get:    (url)        => API._req("GET",    url),
  post:   (url, body)  => API._req("POST",   url, body),
  put:    (url, body)  => API._req("PUT",    url, body),
  delete: (url)        => API._req("DELETE", url),
  upload: (url, form)  => API._req("POST",   url, form, true),

  // Projects
  listProjects:   ()     => API.get("/api/projects/"),
  getProject:     (id)   => API.get(`/api/projects/${id}`),
  createProject:  (data) => API.post("/api/projects/", data),
  updateProject:  (id, data) => API.put(`/api/projects/${id}`, data),
  deleteProject:  (id)   => API.delete(`/api/projects/${id}`),
  addVersion:     (id, data) => API.post(`/api/projects/${id}/versions`, data),

  // Dataset
  listItems:      (pid) => API.get(`/api/projects/${pid}/dataset/`),
  createItem:     (pid, data) => API.post(`/api/projects/${pid}/dataset/`, data),
  updateItem:     (pid, iid, data) => API.put(`/api/projects/${pid}/dataset/items/${iid}`, data),
  deleteItem:     (pid, iid) => API.delete(`/api/projects/${pid}/dataset/items/${iid}`),
  exportDataset:  (pid) => API.get(`/api/projects/${pid}/dataset/export`),

  // Documents
  listDocs:       (pid) => API.get(`/api/projects/${pid}/dataset/documents`),
  uploadDoc:      (pid, form) => API.upload(`/api/projects/${pid}/dataset/documents`, form),
  deleteDoc:      (pid, did) => API.delete(`/api/projects/${pid}/dataset/documents/${did}`),
  generateQs:     (pid, data) => API.post(`/api/projects/${pid}/dataset/generate`, data),
  genStatus:      (pid, key) => API.get(`/api/projects/${pid}/dataset/generate/status/${key}`),

  // Runs
  listRuns:       (pid) => API.get(`/api/projects/${pid}/runs/`),
  createRun:      (pid, data) => API.post(`/api/projects/${pid}/runs/`, data),
  executeRun:     (pid, rid) => API.post(`/api/projects/${pid}/runs/${rid}/execute`),
  evaluateRun:    (pid, rid) => API.post(`/api/projects/${pid}/runs/${rid}/evaluate`),
  getRun:         (pid, rid) => API.get(`/api/projects/${pid}/runs/${rid}`),
  getRunSummary:  (pid, rid) => API.get(`/api/projects/${pid}/runs/${rid}/summary`),
  getRunProgress: (pid, rid) => API.get(`/api/projects/${pid}/runs/${rid}/progress`),
  exportRun:      (pid, rid, ev) => API.get(`/api/projects/${pid}/runs/${rid}/export${ev ? "?evaluated=true" : ""}`),
  deleteRun:      (pid, rid) => API.delete(`/api/projects/${pid}/runs/${rid}`),

  // Settings
  getSettings:    () => API.get("/api/settings/"),
  saveSettings:   (data) => API.put("/api/settings/", data),
  ollamaModels:   () => API.get("/api/settings/ollama/models"),
  ollamaStatus:   () => API.get("/api/settings/ollama/status"),
};


--- END OF FILE: app/static/js/api.js ---
----------------------------------------

--- START OF FILE: app/static/js/app.js ---

/* App entry point */

let _currentProjectId = null;
const TABS = ["dataset", "runs"];

// ── Boot ──────────────────────────────────────────────────────────────────────
document.addEventListener("DOMContentLoaded", async () => {
  await loadProjects();

  document.getElementById("btn-new-project").addEventListener("click", openNewProjectModal);
  document.getElementById("btn-settings").addEventListener("click", renderSettingsView);
});

// ── Project navigation ────────────────────────────────────────────────────────
async function openProject(pid) {
  _currentProjectId = pid;

  // Highlight sidebar
  document.querySelectorAll(".nav-project").forEach(el => {
    el.classList.toggle("active", parseInt(el.dataset.pid) === pid);
  });

  showView("view-project");

  const project = await API.getProject(pid);
  const view = document.getElementById("view-project");

  const versionsHtml = project.versions?.length
    ? project.versions.map(v =>
        `<span class="chip" style="cursor:pointer" title="${esc(v.notes || "")}">${esc(v.version)}</span>`
      ).join(" ")
    : "";

  view.innerHTML = `
    <div class="project-header">
      <div class="project-title-row">
        <span class="project-title">${esc(project.name)}</span>
        <span class="project-endpoint">${esc(project.endpoint)}</span>
        ${versionsHtml}
        <button class="btn-icon" style="margin-left:auto;font-size:13px" onclick="openEditProjectModal(${pid})" title="Edit project">✎</button>
      </div>
      ${project.description ? `<p class="text-muted" style="margin-bottom:8px">${esc(project.description)}</p>` : ""}
      <div class="tab-bar">
        <button class="tab-btn active" data-tab="dataset" onclick="switchTab('dataset', ${pid})">Dataset</button>
        <button class="tab-btn" data-tab="runs" onclick="switchTab('runs', ${pid})">Runs</button>
      </div>
    </div>
    <div id="tab-dataset" class="tab-content active"></div>
    <div id="tab-runs" class="tab-content"></div>
  `;

  await renderDatasetTab(pid);
}

async function switchTab(tabName, pid) {
  document.querySelectorAll(".tab-btn").forEach(b => b.classList.toggle("active", b.dataset.tab === tabName));
  document.querySelectorAll(".tab-content").forEach(c => c.classList.remove("active"));
  document.getElementById(`tab-${tabName}`).classList.add("active");

  if (tabName === "dataset") await renderDatasetTab(pid);
  if (tabName === "runs") await renderRunsTab(pid);
}

// ── Edit project modal ────────────────────────────────────────────────────────
function openEditProjectModal(pid) {
  API.getProject(pid).then(p => {
    openModal(`
      <div class="modal-title">Edit Project</div>
      <div class="form-group">
        <label>PROJECT NAME</label>
        <input id="ep-name" class="form-control" value="${esc(p.name)}" />
      </div>
      <div class="form-group">
        <label>RAG ENDPOINT</label>
        <input id="ep-endpoint" class="form-control" value="${esc(p.endpoint)}" />
      </div>
      <div class="form-group">
        <label>DESCRIPTION</label>
        <textarea id="ep-desc" class="form-control">${esc(p.description || "")}</textarea>
      </div>
      <hr class="divider">
      <div class="form-group">
        <label>ADD VERSION</label>
        <div class="inline-edit-row">
          <input id="ep-version" class="form-control" placeholder="v2" />
          <input id="ep-vnotes" class="form-control" placeholder="Notes (optional)" />
          <button class="btn-secondary btn-sm" onclick="submitAddVersion(${pid})">Add</button>
        </div>
      </div>
      <div class="btn-row" style="margin-top:8px">
        <button class="btn-primary" onclick="submitEditProject(${pid})">Save</button>
        <button class="btn-danger" onclick="confirmDeleteProject(${pid})">Delete Project</button>
        <button class="btn-secondary" onclick="closeModal()">Cancel</button>
      </div>
    `);
  });
}

async function submitEditProject(pid) {
  try {
    await API.updateProject(pid, {
      name: document.getElementById("ep-name").value.trim(),
      endpoint: document.getElementById("ep-endpoint").value.trim(),
      description: document.getElementById("ep-desc").value.trim(),
    });
    closeModal();
    toast("Project updated", "success");
    await loadProjects();
    await openProject(pid);
  } catch (e) { toast(e.message, "error"); }
}

async function submitAddVersion(pid) {
  const version = document.getElementById("ep-version").value.trim();
  if (!version) { toast("Version string required", "error"); return; }
  try {
    await API.addVersion(pid, {
      version,
      notes: document.getElementById("ep-vnotes").value.trim(),
    });
    toast(`Version ${version} added`, "success");
    closeModal();
    await openProject(pid);
  } catch (e) { toast(e.message, "error"); }
}

async function confirmDeleteProject(pid) {
  if (!confirm("Delete this project and ALL its data? This cannot be undone.")) return;
  await API.deleteProject(pid);
  closeModal();
  toast("Project deleted", "info");
  _currentProjectId = null;
  showView("view-welcome");
  await loadProjects();
}


--- END OF FILE: app/static/js/app.js ---
----------------------------------------

--- START OF FILE: app/static/js/ui.js ---

/* UI utilities: toasts, modals, generic helpers */

// ── Toast ────────────────────────────────────────────────────────────────────
function toast(msg, type = "info", duration = 3500) {
  const el = document.createElement("div");
  el.className = `toast ${type}`;
  el.textContent = msg;
  document.getElementById("toast-container").appendChild(el);
  setTimeout(() => el.remove(), duration);
}

// ── Modal ─────────────────────────────────────────────────────────────────────
function openModal(html) {
  document.getElementById("modal-content").innerHTML = html;
  document.getElementById("modal-overlay").classList.remove("hidden");
}

function closeModal() {
  document.getElementById("modal-overlay").classList.add("hidden");
  document.getElementById("modal-content").innerHTML = "";
}

document.getElementById("modal-overlay").addEventListener("click", (e) => {
  if (e.target === document.getElementById("modal-overlay")) closeModal();
});

// ── View switching ────────────────────────────────────────────────────────────
function showView(id) {
  document.querySelectorAll(".view").forEach((v) => v.classList.remove("active"));
  document.getElementById(id).classList.add("active");
}

// ── Score formatting ──────────────────────────────────────────────────────────
function scorePill(val) {
  if (val == null) return '<span class="text-muted">—</span>';
  const n = Number(val);
  const cls = n >= 80 ? "score-high" : n >= 50 ? "score-mid" : "score-low";
  return `<span class="score-pill ${cls}">${n}</span>`;
}

function statusBadge(status) {
  return `<span class="status-badge status-${status}">${status}</span>`;
}

// ── Download JSON ─────────────────────────────────────────────────────────────
function downloadJson(data, filename) {
  const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url; a.download = filename; a.click();
  URL.revokeObjectURL(url);
}

// ── Escape HTML ───────────────────────────────────────────────────────────────
function esc(str) {
  return String(str ?? "")
    .replace(/&/g, "&amp;").replace(/</g, "&lt;")
    .replace(/>/g, "&gt;").replace(/"/g, "&quot;");
}

// ── Polling helper ────────────────────────────────────────────────────────────
function poll(fn, intervalMs = 1500) {
  let stopped = false;
  const tick = async () => {
    if (stopped) return;
    const done = await fn();
    if (!done) setTimeout(tick, intervalMs);
  };
  tick();
  return { stop: () => { stopped = true; } };
}


--- END OF FILE: app/static/js/ui.js ---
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
          <select id="gen-doc-select" class="form-control" style="max-width:280px">
            <option value="">All documents</option>
          </select>
          <input id="gen-n" type="number" class="form-control" style="max-width:80px" value="5" min="1" max="20" />
          <button class="btn-primary btn-sm" onclick="startGeneration(${pid})">Generate</button>
        </div>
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
  await refreshDatasetTable(pid);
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
  const statusEl = document.getElementById("gen-status");
  statusEl.innerHTML = '<span class="spinner"></span> Generating…';

  try {
    const res = await API.generateQs(pid, { doc_id: docId || undefined, n_questions: n });
    const jobKey = res.job_key;
    if (!jobKey) {
      throw new Error("Missing job key from generation response");
    }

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
        ${["standard","edge_case","adversarial","factual"].map(c =>
          `<option value="${c}" ${item.category === c ? "selected" : ""}>${c}</option>`
        ).join("")}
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


--- END OF FILE: app/static/js/views/dataset.js ---
----------------------------------------

--- START OF FILE: app/static/js/views/projects.js ---

/* Projects: sidebar list + new project modal */

async function loadProjects() {
  const projects = await API.listProjects();
  renderProjectList(projects);
}

function renderProjectList(projects) {
  const nav = document.getElementById("project-list");
  if (!projects.length) {
    nav.innerHTML = '<div class="nav-empty">No projects yet</div>';
    return;
  }
  nav.innerHTML = projects.map(p => `
    <div class="nav-project" data-pid="${p.id}" onclick="openProject(${p.id})">
      <div class="nav-project-dot"></div>
      <span class="nav-project-name">${esc(p.name)}</span>
      <span class="nav-project-meta">${p.dataset_size || 0}</span>
    </div>
  `).join("");
}

function openNewProjectModal() {
  openModal(`
    <div class="modal-title">New Project</div>
    <div class="form-group">
      <label>PROJECT NAME</label>
      <input id="np-name" class="form-control" placeholder="e.g. Cagliari FAQ RAG" />
    </div>
    <div class="form-group">
      <label>RAG ENDPOINT</label>
      <input id="np-endpoint" class="form-control" placeholder="http://localhost:8080" />
    </div>
    <div class="form-group">
      <label>DESCRIPTION (optional)</label>
      <textarea id="np-desc" class="form-control" rows="2"></textarea>
    </div>
    <div class="btn-row">
      <button class="btn-primary" onclick="submitNewProject()">Create</button>
      <button class="btn-secondary" onclick="closeModal()">Cancel</button>
    </div>
  `);
  setTimeout(() => document.getElementById("np-name")?.focus(), 50);
}

async function submitNewProject() {
  const name = document.getElementById("np-name").value.trim();
  const endpoint = document.getElementById("np-endpoint").value.trim();
  const description = document.getElementById("np-desc").value.trim();
  if (!name || !endpoint) { toast("Name and endpoint are required", "error"); return; }
  try {
    const res = await API.createProject({ name, endpoint, description });
    closeModal();
    toast("Project created", "success");
    await loadProjects();
    openProject(res.id);
  } catch (e) { toast(e.message, "error"); }
}


--- END OF FILE: app/static/js/views/projects.js ---
----------------------------------------

--- START OF FILE: app/static/js/views/runs.js ---

/* Runs tab: create/execute/evaluate runs, live progress, results */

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
              ${r.status === "pending" ? `<button class="btn-primary btn-sm" onclick="executeRun(${pid}, ${r.id})">Run</button>` : ""}
              ${r.status === "completed" ? `<button class="btn-secondary btn-sm" onclick="startEvaluation(${pid}, ${r.id})">Evaluate</button>` : ""}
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

async function executeRun(pid, rid) {
  try {
    await API.executeRun(pid, rid);
    toast("Run started", "info");
    await refreshRunsList(pid);
    await openRunDetail(pid, rid);
    _startRunPolling(pid, rid);
  } catch (e) { toast(e.message, "error"); }
}

async function startEvaluation(pid, rid) {
  try {
    await API.evaluateRun(pid, rid);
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
    <div style="display:flex;justify-content:space-between;margin-bottom:4px">
      <span class="text-muted" style="font-size:11px">${prog.current_query ? esc(prog.current_query.slice(0, 60)) + "…" : prog.status}</span>
      <span class="text-mono" style="font-size:11px">${prog.done || 0}/${prog.total || "?"}</span>
    </div>
    <div class="progress-wrap"><div class="progress-bar" style="width:${pct}%"></div></div>
  `;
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
  const isRunning = ["pending", "running"].includes(run.status);
  const isComplete = run.status === "completed";

  wrap.innerHTML = `
    <div class="card">
      <div class="panel-header">
        <div>
          <span class="panel-title">${esc(run.name)}</span>
          <span style="margin-left:10px">${statusBadge(run.status)}</span>
        </div>
        <div class="btn-row">
          ${isComplete ? `<button class="btn-secondary btn-sm" onclick="startEvaluation(${pid}, ${rid})">▶ Evaluate</button>` : ""}
          ${isRunning ? `<button class="btn-primary btn-sm" onclick="executeRun(${pid}, ${rid})">▶ Execute</button>` : ""}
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
        <th>#</th><th>Query</th><th>Status</th><th>Latency</th>
        ${hasEvals ? "<th>Correct</th><th>Faith.</th><th>Rel.</th>" : ""}
        <th></th>
      </tr>
    </thead>
    <tbody>
      ${results.map((r, i) => `
        <tr>
          <td class="text-mono text-muted">${i + 1}</td>
          <td class="col-query"><span class="truncate" style="max-width:260px">${esc(r.query)}</span></td>
          <td>${statusBadge(r.status)}</td>
          <td class="text-mono">${r.latency_sec != null ? r.latency_sec.toFixed(2) + "s" : "—"}</td>
          ${hasEvals ? `
            <td>${scorePill(r.answer_correctness)}</td>
            <td>${scorePill(r.faithfulness)}</td>
            <td>${scorePill(r.answer_relevance)}</td>
          ` : ""}
          <td><button class="btn-secondary btn-sm" onclick="toggleResultDetail(${r.id})">Detail</button></td>
        </tr>
        <tr id="detail-${r.id}" style="display:none">
          <td colspan="${hasEvals ? 8 : 5}" style="padding:0">
            ${_renderResultDetail(r, hasEvals)}
          </td>
        </tr>
      `).join("")}
    </tbody>
  </table>`;
}

function _renderResultDetail(r, hasEvals) {
  const contexts = Array.isArray(r.retrieved_contexts) ? r.retrieved_contexts : [];
  return `<div class="result-row-expanded">
    <div style="display:grid;grid-template-columns:1fr 1fr;gap:16px;margin-bottom:12px">
      <div>
        <div class="label">Expected Answer</div>
        <div class="value">${esc(r.expected_answer)}</div>
      </div>
      <div>
        <div class="label">Generated Answer</div>
        <div class="value">${esc(r.generated_answer || "—")}</div>
      </div>
    </div>
    <div style="margin-bottom:10px">
      <div class="label">Retrieved Contexts (${contexts.length})</div>
      ${contexts.length ? contexts.map(c => `<div class="value" style="margin-top:4px;padding:6px 8px;background:var(--bg-3);border-radius:4px;font-size:11px">${esc(c)}</div>`).join("") : '<span class="text-muted">None</span>'}
    </div>
    ${hasEvals && r.answer_correctness != null ? `
      <div class="scores-row">
        <span class="text-muted" style="font-size:11px">Scores:</span>
        <span class="chip">correctness ${r.answer_correctness}</span>
        <span class="chip">ctx_rel ${r.context_relevance}</span>
        <span class="chip">faithful ${r.faithfulness}</span>
        <span class="chip">ans_rel ${r.answer_relevance}</span>
        <span class="chip">model: ${esc(r.evaluator_model || "—")}</span>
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

--- START OF FILE: app/static/js/views/settings.js ---

/* Settings view */

async function renderSettingsView() {
  showView("view-settings");
  document.querySelectorAll(".nav-project").forEach(el => el.classList.remove("active"));

  const settings = await API.getSettings();
  const view = document.getElementById("view-settings");

  view.innerHTML = `
    <div class="settings-layout">
      <div class="settings-section">
        <div class="settings-section-title">LLM Provider</div>
        <div class="settings-row">
          <label>PROVIDER</label>
          <select id="s-provider" class="form-control" onchange="onProviderChange()">
            <option value="ollama" ${settings.llm_provider === "ollama" ? "selected" : ""}>Ollama (local)</option>
            <option value="google" ${settings.llm_provider === "google" ? "selected" : ""}>Google Gemini (cloud)</option>
          </select>
        </div>
      </div>

      <!-- Ollama section -->
      <div class="settings-section" id="s-ollama-section" style="${settings.llm_provider !== "ollama" ? "opacity:0.4;pointer-events:none" : ""}">
        <div class="settings-section-title">
          Ollama
          <span id="ollama-status-dot" class="status-dot" style="margin-left:8px;vertical-align:middle"></span>
          <span id="ollama-status-text" class="text-muted" style="font-size:11px;margin-left:6px"></span>
        </div>
        <div class="settings-row">
          <label>BASE URL</label>
          <input id="s-ollama-url" class="form-control" value="${esc(settings.ollama_base_url || "")}" />
          <button class="btn-secondary btn-sm" onclick="checkOllamaStatus()">Test</button>
        </div>
        <div class="settings-row">
          <label>DEFAULT MODEL</label>
          <select id="s-ollama-model" class="form-control">
            <option value="${esc(settings.ollama_model || "")}">${esc(settings.ollama_model || "loading…")}</option>
          </select>
          <button class="btn-secondary btn-sm" onclick="refreshOllamaModels()">↻</button>
        </div>
        <div class="settings-row">
          <label>EMBEDDING MODEL</label>
          <input id="s-ollama-embed" class="form-control" value="${esc(settings.ollama_embed_model || "")}" />
        </div>
      </div>

      <!-- Google section -->
      <div class="settings-section" id="s-google-section" style="${settings.llm_provider !== "google" ? "opacity:0.4;pointer-events:none" : ""}">
        <div class="settings-section-title">Google Gemini</div>
        <div class="settings-row">
          <label>API KEY</label>
          <input id="s-google-key" class="form-control" type="password" placeholder="${settings.google_api_key ? "••••••••" : "Enter API key"}" />
        </div>
        <div class="settings-row">
          <label>DEFAULT MODEL</label>
          <select id="s-google-model" class="form-control">
            ${["gemini-2.0-flash","gemini-2.0-flash-lite","gemini-1.5-pro","gemini-1.5-flash"].map(m =>
              `<option value="${m}" ${settings.google_model === m ? "selected" : ""}>${m}</option>`
            ).join("")}
          </select>
        </div>
      </div>

      <!-- Per-role model overrides -->
      <div class="settings-section">
        <div class="settings-section-title">Model per Phase</div>
        <div class="text-muted" style="margin-bottom:12px;font-size:12px">
          Leave blank to use the default model above.
        </div>
        <div class="settings-row">
          <label>QUESTION GEN</label>
          <input id="s-qgen-model" class="form-control" value="${esc(settings.question_gen_model || "")}" placeholder="(default)" />
        </div>
        <div class="settings-row">
          <label>EVALUATOR</label>
          <input id="s-eval-model" class="form-control" value="${esc(settings.evaluator_model || "")}" placeholder="(default)" />
        </div>
      </div>

      <!-- Evaluation params -->
      <div class="settings-section">
        <div class="settings-section-title">Evaluation Parameters</div>
        <div class="settings-row">
          <label>TEMPERATURE</label>
          <input id="s-temp" type="number" step="0.05" min="0" max="1" class="form-control" value="${settings.eval_temperature || 0.2}" />
        </div>
        <div class="settings-row">
          <label>TOP-P</label>
          <input id="s-topp" type="number" step="0.05" min="0" max="1" class="form-control" value="${settings.eval_top_p || 0.95}" />
        </div>
        <div class="settings-row">
          <label>DEFAULT TOP-K</label>
          <input id="s-topk" type="number" min="1" max="50" class="form-control" value="${settings.default_top_k || 8}" />
        </div>
      </div>

      <div class="btn-row">
        <button class="btn-primary" onclick="saveSettings()">Save Settings</button>
      </div>
    </div>
  `;

  checkOllamaStatus();
  refreshOllamaModels();
}

function onProviderChange() {
  const provider = document.getElementById("s-provider").value;
  const ollamaSection = document.getElementById("s-ollama-section");
  const googleSection = document.getElementById("s-google-section");
  if (ollamaSection) {
    ollamaSection.style.opacity = provider === "ollama" ? "1" : "0.4";
    ollamaSection.style.pointerEvents = provider === "ollama" ? "" : "none";
  }
  if (googleSection) {
    googleSection.style.opacity = provider === "google" ? "1" : "0.4";
    googleSection.style.pointerEvents = provider === "google" ? "" : "none";
  }
}

async function checkOllamaStatus() {
  const dot = document.getElementById("ollama-status-dot");
  const txt = document.getElementById("ollama-status-text");
  if (!dot) return;
  try {
    const res = await API.ollamaStatus();
    dot.className = `status-dot ${res.online ? "online" : "offline"}`;
    txt.textContent = res.online ? "online" : "offline";
  } catch {
    if (dot) dot.className = "status-dot offline";
    if (txt) txt.textContent = "unreachable";
  }
}

async function refreshOllamaModels() {
  const sel = document.getElementById("s-ollama-model");
  if (!sel) return;
  try {
    const res = await API.ollamaModels();
    if (res.models && res.models.length) {
      const current = sel.value;
      sel.innerHTML = res.models.map(m =>
        `<option value="${esc(m)}" ${m === current ? "selected" : ""}>${esc(m)}</option>`
      ).join("");
    }
  } catch { /* Ollama offline, keep current value */ }
}

async function saveSettings() {
  const apiKeyInput = document.getElementById("s-google-key")?.value?.trim();
  const data = {
    llm_provider:       document.getElementById("s-provider")?.value,
    ollama_base_url:    document.getElementById("s-ollama-url")?.value?.trim(),
    ollama_model:       document.getElementById("s-ollama-model")?.value,
    ollama_embed_model: document.getElementById("s-ollama-embed")?.value?.trim(),
    google_model:       document.getElementById("s-google-model")?.value,
    question_gen_model: document.getElementById("s-qgen-model")?.value?.trim(),
    evaluator_model:    document.getElementById("s-eval-model")?.value?.trim(),
    eval_temperature:   document.getElementById("s-temp")?.value,
    eval_top_p:         document.getElementById("s-topp")?.value,
    default_top_k:      document.getElementById("s-topk")?.value,
  };
  if (apiKeyInput) data.google_api_key = apiKeyInput;

  try {
    await API.saveSettings(data);
    toast("Settings saved", "success");
  } catch (e) {
    toast(e.message, "error");
  }
}


--- END OF FILE: app/static/js/views/settings.js ---
----------------------------------------

--- START OF FILE: app/static/css/main.css ---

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
  --mono: 'IBM Plex Mono', monospace;
  --sans: 'IBM Plex Sans', sans-serif;
  --radius: 6px;
  --sidebar-w: 240px;
}

/* ── Reset ──────────────────────────────────────────────────────────────────── */
*, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }
html, body { height: 100%; }
body { font-family: var(--sans); background: var(--bg); color: var(--text); font-size: 14px; line-height: 1.6; }
button { font-family: inherit; cursor: pointer; border: none; background: none; }
input, textarea, select { font-family: inherit; }
a { color: var(--accent); text-decoration: none; }

/* ── Layout ─────────────────────────────────────────────────────────────────── */
#app { display: flex; height: 100vh; overflow: hidden; }

#sidebar {
  width: var(--sidebar-w);
  min-width: var(--sidebar-w);
  background: var(--bg-1);
  border-right: 1px solid var(--border);
  display: flex;
  flex-direction: column;
  overflow: hidden;
}

#main {
  flex: 1;
  overflow-y: auto;
  position: relative;
}

/* ── Sidebar ─────────────────────────────────────────────────────────────────── */
.sidebar-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 16px 14px;
  border-bottom: 1px solid var(--border);
}

.logo {
  display: flex;
  align-items: center;
  gap: 8px;
  font-family: var(--mono);
  font-size: 14px;
  letter-spacing: 0.01em;
}

.logo-icon { color: var(--accent); font-size: 18px; }
.logo-text { color: var(--text-2); }
.logo-text b { color: var(--text); }

#project-list {
  flex: 1;
  overflow-y: auto;
  padding: 8px 0;
}

.nav-empty { padding: 20px 16px; color: var(--text-3); font-size: 12px; }

.nav-project {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 14px;
  cursor: pointer;
  border-left: 2px solid transparent;
  transition: all 0.15s;
  color: var(--text-2);
}

.nav-project:hover { background: var(--bg-2); color: var(--text); }
.nav-project.active { border-left-color: var(--accent); background: var(--bg-2); color: var(--text); }

.nav-project-dot {
  width: 7px; height: 7px;
  border-radius: 50%;
  background: var(--bg-3);
  border: 1px solid var(--border-light);
  flex-shrink: 0;
}
.nav-project.active .nav-project-dot { background: var(--accent); border-color: var(--accent); }

.nav-project-name {
  font-size: 13px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.nav-project-meta {
  margin-left: auto;
  font-family: var(--mono);
  font-size: 10px;
  color: var(--text-3);
}

.sidebar-footer {
  padding: 12px 14px;
  border-top: 1px solid var(--border);
}

/* ── Views ───────────────────────────────────────────────────────────────────── */
.view { display: none; }
.view.active { display: block; }

/* ── Welcome ─────────────────────────────────────────────────────────────────── */
.welcome-content {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  height: 100vh;
  gap: 16px;
  color: var(--text-2);
  text-align: center;
}

.welcome-icon { font-size: 48px; color: var(--accent); opacity: 0.4; }
.welcome-content h1 { font-size: 28px; font-weight: 300; color: var(--text); }
.welcome-content p { font-size: 14px; }

/* ── Project view ────────────────────────────────────────────────────────────── */
.project-header {
  padding: 24px 32px 0;
  border-bottom: 1px solid var(--border);
}

.project-title-row {
  display: flex;
  align-items: baseline;
  gap: 12px;
  margin-bottom: 4px;
}

.project-title {
  font-size: 20px;
  font-weight: 600;
}

.project-endpoint {
  font-family: var(--mono);
  font-size: 11px;
  color: var(--text-3);
  background: var(--bg-2);
  padding: 2px 8px;
  border-radius: 3px;
  border: 1px solid var(--border);
}

.tab-bar {
  display: flex;
  gap: 0;
  margin-top: 16px;
}

.tab-btn {
  padding: 8px 18px;
  font-size: 13px;
  color: var(--text-3);
  border-bottom: 2px solid transparent;
  transition: all 0.15s;
  font-family: var(--mono);
  letter-spacing: 0.02em;
}

.tab-btn:hover { color: var(--text-2); }
.tab-btn.active { color: var(--accent); border-bottom-color: var(--accent); }

.tab-content { display: none; padding: 24px 32px; }
.tab-content.active { display: block; }

/* ── Cards / panels ──────────────────────────────────────────────────────────── */
.card {
  background: var(--bg-1);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  padding: 20px;
}

.panel-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 16px;
}

.panel-title {
  font-size: 13px;
  font-weight: 600;
  color: var(--text-2);
  letter-spacing: 0.06em;
  text-transform: uppercase;
  font-family: var(--mono);
}

/* ── Table ───────────────────────────────────────────────────────────────────── */
.data-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 13px;
}

.data-table th {
  text-align: left;
  padding: 8px 12px;
  font-family: var(--mono);
  font-size: 10px;
  letter-spacing: 0.08em;
  text-transform: uppercase;
  color: var(--text-3);
  border-bottom: 1px solid var(--border);
  font-weight: 500;
}

.data-table td {
  padding: 10px 12px;
  border-bottom: 1px solid var(--border);
  vertical-align: top;
  color: var(--text-2);
}

.data-table tr:last-child td { border-bottom: none; }
.data-table tr:hover td { background: var(--bg-2); }

.data-table .col-query { max-width: 300px; color: var(--text); }
.data-table .col-answer { max-width: 260px; }
.data-table .col-mono { font-family: var(--mono); font-size: 11px; }

.truncate {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  display: block;
}

/* ── Scores ──────────────────────────────────────────────────────────────────── */
.score-pill {
  display: inline-block;
  font-family: var(--mono);
  font-size: 11px;
  padding: 2px 7px;
  border-radius: 3px;
  font-weight: 500;
}

.score-high { background: var(--green-dim); color: var(--green); }
.score-mid { background: var(--yellow-dim); color: var(--yellow); }
.score-low { background: var(--red-dim); color: var(--red); }

.status-badge {
  font-family: var(--mono);
  font-size: 10px;
  padding: 2px 7px;
  border-radius: 3px;
  text-transform: uppercase;
  letter-spacing: 0.04em;
}
.status-success { background: var(--green-dim); color: var(--green); }
.status-error { background: var(--red-dim); color: var(--red); }
.status-pending { background: var(--bg-3); color: var(--text-3); }
.status-running { background: var(--accent-dim); color: var(--accent); }
.status-completed { background: var(--green-dim); color: var(--green); }

/* ── Metrics grid ────────────────────────────────────────────────────────────── */
.metrics-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(140px, 1fr));
  gap: 12px;
  margin-bottom: 24px;
}

.metric-card {
  background: var(--bg-2);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  padding: 16px;
}

.metric-label {
  font-family: var(--mono);
  font-size: 10px;
  text-transform: uppercase;
  letter-spacing: 0.06em;
  color: var(--text-3);
  margin-bottom: 8px;
}

.metric-value {
  font-family: var(--mono);
  font-size: 24px;
  font-weight: 500;
  color: var(--text);
}

.metric-unit { font-size: 12px; color: var(--text-3); margin-left: 2px; }

/* ── Progress bar ────────────────────────────────────────────────────────────── */
.progress-wrap {
  background: var(--bg-3);
  border-radius: 3px;
  height: 4px;
  overflow: hidden;
  margin: 8px 0;
}

.progress-bar {
  height: 100%;
  background: var(--accent);
  transition: width 0.3s ease;
  border-radius: 3px;
}

/* ── Buttons ─────────────────────────────────────────────────────────────────── */
.btn-primary {
  background: var(--accent);
  color: #fff;
  padding: 8px 18px;
  border-radius: var(--radius);
  font-size: 13px;
  font-weight: 500;
  transition: background 0.15s;
}
.btn-primary:hover { background: var(--accent-hover); }
.btn-primary:disabled { opacity: 0.4; cursor: not-allowed; }

.btn-secondary {
  background: var(--bg-3);
  color: var(--text-2);
  padding: 8px 16px;
  border-radius: var(--radius);
  font-size: 13px;
  border: 1px solid var(--border);
  transition: all 0.15s;
}
.btn-secondary:hover { border-color: var(--border-light); color: var(--text); }

.btn-danger {
  background: var(--red-dim);
  color: var(--red);
  padding: 6px 12px;
  border-radius: var(--radius);
  font-size: 12px;
  border: 1px solid transparent;
  transition: all 0.15s;
}
.btn-danger:hover { border-color: var(--red); }

.btn-icon {
  width: 28px; height: 28px;
  display: flex; align-items: center; justify-content: center;
  border-radius: var(--radius);
  font-size: 18px;
  color: var(--text-3);
  transition: all 0.15s;
  background: var(--bg-2);
  border: 1px solid var(--border);
}
.btn-icon:hover { color: var(--text); border-color: var(--border-light); }

.btn-text {
  color: var(--text-3);
  font-size: 12px;
  padding: 6px 8px;
  border-radius: var(--radius);
  transition: all 0.15s;
  width: 100%;
  text-align: left;
}
.btn-text:hover { color: var(--text-2); background: var(--bg-2); }

.btn-sm {
  padding: 4px 10px;
  font-size: 12px;
  border-radius: 4px;
}

.btn-row { display: flex; gap: 8px; align-items: center; flex-wrap: wrap; }

/* ── Forms ───────────────────────────────────────────────────────────────────── */
.form-group { margin-bottom: 16px; }
.form-group label { display: block; font-size: 12px; color: var(--text-3); margin-bottom: 6px; font-family: var(--mono); letter-spacing: 0.04em; }

.form-control {
  width: 100%;
  background: var(--bg-2);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  color: var(--text);
  padding: 8px 12px;
  font-size: 13px;
  transition: border-color 0.15s;
}
.form-control:focus { outline: none; border-color: var(--accent); }
.form-control::placeholder { color: var(--text-3); }

textarea.form-control { resize: vertical; min-height: 80px; }

select.form-control { cursor: pointer; }

/* ── Modal ───────────────────────────────────────────────────────────────────── */
#modal-overlay {
  position: fixed; inset: 0;
  background: rgba(0,0,0,0.7);
  display: flex; align-items: center; justify-content: center;
  z-index: 100;
  backdrop-filter: blur(2px);
}
#modal-overlay.hidden { display: none; }

#modal-box {
  background: var(--bg-1);
  border: 1px solid var(--border);
  border-radius: 10px;
  padding: 28px;
  min-width: 420px;
  max-width: 600px;
  width: 100%;
  max-height: 90vh;
  overflow-y: auto;
  position: relative;
}

#modal-close {
  position: absolute; top: 14px; right: 14px;
  color: var(--text-3); font-size: 16px;
  width: 28px; height: 28px;
  display: flex; align-items: center; justify-content: center;
  border-radius: 4px;
  transition: all 0.15s;
}
#modal-close:hover { color: var(--text); background: var(--bg-3); }

.modal-title {
  font-size: 16px;
  font-weight: 600;
  margin-bottom: 20px;
  color: var(--text);
}

/* ── Toast ───────────────────────────────────────────────────────────────────── */
#toast-container {
  position: fixed; bottom: 24px; right: 24px;
  display: flex; flex-direction: column; gap: 8px;
  z-index: 200;
}

.toast {
  background: var(--bg-2);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  padding: 10px 16px;
  font-size: 13px;
  color: var(--text);
  animation: slideIn 0.2s ease;
  min-width: 240px;
}
.toast.success { border-left: 3px solid var(--green); }
.toast.error { border-left: 3px solid var(--red); }
.toast.info { border-left: 3px solid var(--accent); }

@keyframes slideIn {
  from { opacity: 0; transform: translateX(20px); }
  to { opacity: 1; transform: translateX(0); }
}

/* ── Misc ────────────────────────────────────────────────────────────────────── */
.section-gap { margin-bottom: 28px; }
.text-muted { color: var(--text-3); font-size: 12px; }
.text-mono { font-family: var(--mono); }
.divider { border: none; border-top: 1px solid var(--border); margin: 20px 0; }

.empty-state {
  text-align: center;
  padding: 40px;
  color: var(--text-3);
  font-size: 13px;
}

.spinner {
  display: inline-block;
  width: 14px; height: 14px;
  border: 2px solid var(--border);
  border-top-color: var(--accent);
  border-radius: 50%;
  animation: spin 0.6s linear infinite;
}

@keyframes spin { to { transform: rotate(360deg); } }

.inline-edit-row {
  display: flex; gap: 8px; align-items: flex-start;
}
.inline-edit-row .form-control { flex: 1; }

.chip {
  display: inline-block;
  font-family: var(--mono);
  font-size: 10px;
  padding: 2px 6px;
  border-radius: 3px;
  background: var(--bg-3);
  border: 1px solid var(--border);
  color: var(--text-3);
}

/* ── Settings page ───────────────────────────────────────────────────────────── */
.settings-layout {
  max-width: 600px;
  padding: 32px;
}

.settings-section {
  margin-bottom: 32px;
}

.settings-section-title {
  font-family: var(--mono);
  font-size: 11px;
  text-transform: uppercase;
  letter-spacing: 0.08em;
  color: var(--accent);
  margin-bottom: 16px;
  padding-bottom: 8px;
  border-bottom: 1px solid var(--border);
}

.settings-row {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 12px;
}

.settings-row label {
  width: 160px;
  min-width: 160px;
  font-size: 12px;
  color: var(--text-2);
  font-family: var(--mono);
}

.settings-row .form-control { flex: 1; }

.status-dot {
  width: 8px; height: 8px;
  border-radius: 50%;
  background: var(--text-3);
  flex-shrink: 0;
}
.status-dot.online { background: var(--green); box-shadow: 0 0 6px var(--green); }
.status-dot.offline { background: var(--red); }

/* ── Run results detail ──────────────────────────────────────────────────────── */
.result-row-expanded {
  background: var(--bg-2);
  padding: 16px;
  border-radius: var(--radius);
  margin: 4px 0;
  border: 1px solid var(--border);
  font-size: 12px;
}

.result-row-expanded .label {
  color: var(--text-3);
  font-family: var(--mono);
  font-size: 10px;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  margin-bottom: 4px;
}

.result-row-expanded .value {
  color: var(--text);
  white-space: pre-wrap;
  word-break: break-word;
}

.scores-row {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
  margin-top: 8px;
}

/* Scrollbar */
::-webkit-scrollbar { width: 6px; }
::-webkit-scrollbar-track { background: transparent; }
::-webkit-scrollbar-thumb { background: var(--border); border-radius: 3px; }
::-webkit-scrollbar-thumb:hover { background: var(--border-light); }


--- END OF FILE: app/static/css/main.css ---
----------------------------------------

--- START OF FILE: 🗄️ data/rag_tester.db ---

# Database: rag_tester.db
## Overview
- Total Tables: 8
- Total Rows: 17
- File Size: 57,344 bytes (56.00 KB)

## Schema Details

### Table: `projects`
- Rows: 1

#### Columns:
| Column | Type | Nullable | Default | PK |
|--------|------|----------|---------|-----|
| `id` | INTEGER | ✓ | - | ✓ |
| `name` | TEXT | NOT NULL | - |  |
| `description` | TEXT | ✓ | - |  |
| `endpoint` | TEXT | NOT NULL | - |  |
| `created_at` | TEXT | NOT NULL | strftime('%Y-%m-%dT%H:%M:%SZ','now') |  |
| `updated_at` | TEXT | NOT NULL | strftime('%Y-%m-%dT%H:%M:%SZ','now') |  |

---

### Table: `project_versions`
- Rows: 1

#### Columns:
| Column | Type | Nullable | Default | PK |
|--------|------|----------|---------|-----|
| `id` | INTEGER | ✓ | - | ✓ |
| `project_id` | INTEGER | NOT NULL | - |  |
| `version` | TEXT | NOT NULL | 'v1' |  |
| `notes` | TEXT | ✓ | - |  |
| `created_at` | TEXT | NOT NULL | strftime('%Y-%m-%dT%H:%M:%SZ','now') |  |

#### Foreign Keys:
- `project_id` → `projects`.`id` (ON UPDATE: NO ACTION, ON DELETE: CASCADE)

#### Indexes:
- UNIQUE `sqlite_autoindex_project_versions_1` on (`project_id`, `version`)

---

### Table: `documents`
- Rows: 1

#### Columns:
| Column | Type | Nullable | Default | PK |
|--------|------|----------|---------|-----|
| `id` | INTEGER | ✓ | - | ✓ |
| `project_id` | INTEGER | NOT NULL | - |  |
| `filename` | TEXT | NOT NULL | - |  |
| `content` | TEXT | NOT NULL | - |  |
| `created_at` | TEXT | NOT NULL | strftime('%Y-%m-%dT%H:%M:%SZ','now') |  |

#### Foreign Keys:
- `project_id` → `projects`.`id` (ON UPDATE: NO ACTION, ON DELETE: CASCADE)

---

### Table: `golden_items`
- Rows: 1

#### Columns:
| Column | Type | Nullable | Default | PK |
|--------|------|----------|---------|-----|
| `id` | INTEGER | ✓ | - | ✓ |
| `project_id` | INTEGER | NOT NULL | - |  |
| `query` | TEXT | NOT NULL | - |  |
| `expected_answer` | TEXT | NOT NULL | - |  |
| `source_file` | TEXT | ✓ | - |  |
| `category` | TEXT | NOT NULL | 'standard' |  |
| `created_at` | TEXT | NOT NULL | strftime('%Y-%m-%dT%H:%M:%SZ','now') |  |
| `updated_at` | TEXT | NOT NULL | strftime('%Y-%m-%dT%H:%M:%SZ','now') |  |

#### Foreign Keys:
- `project_id` → `projects`.`id` (ON UPDATE: NO ACTION, ON DELETE: CASCADE)

---

### Table: `runs`
- Rows: 1

#### Columns:
| Column | Type | Nullable | Default | PK |
|--------|------|----------|---------|-----|
| `id` | INTEGER | ✓ | - | ✓ |
| `project_id` | INTEGER | NOT NULL | - |  |
| `version_id` | INTEGER | ✓ | - |  |
| `name` | TEXT | NOT NULL | - |  |
| `status` | TEXT | NOT NULL | 'pending' |  |
| `rag_model` | TEXT | ✓ | - |  |
| `embedding_model` | TEXT | ✓ | - |  |
| `top_k` | INTEGER | ✓ | - |  |
| `endpoint` | TEXT | NOT NULL | - |  |
| `started_at` | TEXT | ✓ | - |  |
| `completed_at` | TEXT | ✓ | - |  |
| `created_at` | TEXT | NOT NULL | strftime('%Y-%m-%dT%H:%M:%SZ','now') |  |

#### Foreign Keys:
- `version_id` → `project_versions`.`id` (ON UPDATE: NO ACTION, ON DELETE: SET NULL)
- `project_id` → `projects`.`id` (ON UPDATE: NO ACTION, ON DELETE: CASCADE)

---

### Table: `run_results`
- Rows: 1

#### Columns:
| Column | Type | Nullable | Default | PK |
|--------|------|----------|---------|-----|
| `id` | INTEGER | ✓ | - | ✓ |
| `run_id` | INTEGER | NOT NULL | - |  |
| `golden_item_id` | INTEGER | ✓ | - |  |
| `category` | TEXT | NOT NULL | 'standard' |  |
| `query` | TEXT | NOT NULL | - |  |
| `expected_answer` | TEXT | NOT NULL | - |  |
| `generated_answer` | TEXT | ✓ | - |  |
| `retrieved_contexts` | TEXT | ✓ | - |  |
| `latency_sec` | REAL | ✓ | - |  |
| `status` | TEXT | NOT NULL | 'pending' |  |
| `n_retrieved` | INTEGER | ✓ | 0 |  |
| `retrieval_scores` | TEXT | ✓ | - |  |
| `output_token_count` | INTEGER | ✓ | 0 |  |

#### Foreign Keys:
- `golden_item_id` → `golden_items`.`id` (ON UPDATE: NO ACTION, ON DELETE: SET NULL)
- `run_id` → `runs`.`id` (ON UPDATE: NO ACTION, ON DELETE: CASCADE)

---

### Table: `evaluations`
- Rows: 0

#### Columns:
| Column | Type | Nullable | Default | PK |
|--------|------|----------|---------|-----|
| `id` | INTEGER | ✓ | - | ✓ |
| `result_id` | INTEGER | NOT NULL | - |  |
| `evaluator_model` | TEXT | NOT NULL | - |  |
| `answer_correctness` | INTEGER | ✓ | - |  |
| `context_relevance` | INTEGER | ✓ | - |  |
| `faithfulness` | INTEGER | ✓ | - |  |
| `answer_relevance` | INTEGER | ✓ | - |  |
| `evaluated_at` | TEXT | NOT NULL | strftime('%Y-%m-%dT%H:%M:%SZ','now') |  |

#### Foreign Keys:
- `result_id` → `run_results`.`id` (ON UPDATE: NO ACTION, ON DELETE: CASCADE)

#### Indexes:
- UNIQUE `sqlite_autoindex_evaluations_1` on (`result_id`)

---

### Table: `settings`
- Rows: 11

#### Columns:
| Column | Type | Nullable | Default | PK |
|--------|------|----------|---------|-----|
| `key` | TEXT | ✓ | - | ✓ |
| `value` | TEXT | NOT NULL | - |  |
| `updated_at` | TEXT | NOT NULL | strftime('%Y-%m-%dT%H:%M:%SZ','now') |  |

#### Indexes:
- UNIQUE `sqlite_autoindex_settings_1` on (`key`)

---


--- END OF FILE: data/rag_tester.db ---
----------------------------------------



--- END OF FILE: doc/RagTester-full.md ---
----------------------------------------

--- START OF FILE: doc/RagTester-light.md ---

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


--- END OF FILE: doc/RagTester-light.md ---
----------------------------------------

--- START OF FILE: doc/guidelines.md ---

# 🧭 RagTester — AI Agent Developer Guidelines

Questo documento contiene le regole architetturali e stilistiche del progetto RagTester. **Tutti gli AI Agent devono leggere e rispettare rigorosamente queste linee guida** prima di proporre o scrivere codice.

## 1. Stack Tecnologico & Architettura
- **Backend:** Python + Flask. Pattern a Blueprint (es. `app/routes/`).
- **Database:** SQLite3 puro. **Nessun ORM** (NO SQLAlchemy). Utilizziamo query SQL grezze e un context manager custom (`get_db()`). Lo schema si trova in fondo a `app/database.py`.
- **Frontend:** Vanilla JavaScript (ES6+), Vanilla CSS. **Nessun framework frontend** (NO React, Vue, Svelte, TailwindCSS). È un'architettura SPA (Single Page Application) gestita tramite manipolazione diretta del DOM.
- **Dipendenze:** Zero-dependency policy per il frontend. Nessun `npm install` o build step.

## 2. UI/UX & Stili CSS
Il progetto ha un tema scuro predefinito. L'Agent NON deve inventare nuovi colori esadecimali, ma **deve sempre usare le variabili CSS** definite in `main.css`:
- Sfondi: `var(--bg)`, `var(--bg-1)`, `var(--bg-2)`, `var(--bg-3)`
- Testi: `var(--text)`, `var(--text-2)`, `var(--text-3)`
- Colori semantici: `var(--accent)`, `var(--green)`, `var(--red)`, `var(--yellow)`
- Tipografia: `var(--sans)` per il testo normale, `var(--mono)` per dati tecnici, ID, o metriche.
- Componenti riutilizzabili: Usa le classi `.card`, `.btn-primary`, `.btn-secondary`, `.btn-danger`, `.data-table`, `.chip`.

## 3. Gestione Icone (Lucide Icons)
Il pacchetto ufficiale del progetto è **Lucide Icons**, ma **non deve mai essere importato tramite CDN o librerie esterne**.
- **Regola:** Le icone devono essere inserite come **SVG inline puri** (stringhe HTML) all'interno di helper JavaScript.
- Esempio corretto:
  ```javascript
  function getIconCheck() {
      return `<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="20 6 9 17 4 12"></polyline></svg>`;
  }
  ```

## 4. Componenti di Sistema (Modali e Toast)
L'Agent non deve creare codice per modali o alert personalizzati. Devono essere usate le funzioni globali presenti in `app/static/js/ui.js`:
- Notifiche: `toast("Messaggio", "success" | "error" | "info")`
- Modali: `openModal('<html string>')` e `closeModal()`

## 5. Chiamate API (Frontend)
Non usare `fetch()` direttamente nei file di view (es. `runs.js`, `dataset.js`). Aggiungere sempre i metodi al wrapper globale in `app/static/js/api.js`.

## 6. Gestione LLM (Backend)
- RagTester supporta più provider (Ollama, Gemini).
- Non inizializzare mai client LLM diretti. Utilizza sempre la factory `get_llm_client(settings, role)` da `app/services/llm_client.py`.
- Quando chiedi JSON a un LLM, utilizza sempre logiche robuste di estrazione tramite Regex (es. rimozione dei backtick Markdown ` ```json `), come presente in `_extract_json_array()`.

## 7. Formato delle Patch (Istruzioni per l'AI)
- Quando ti viene richiesto di modificare il codice, **non riscrivere l'intero file** a meno che non sia strettamente necessario (risparmia token).
- Fornisci blocchi di codice specificando chiaramente in quale file incollarli e quale funzione/riga sostituire.

## 8. Formato Export (JSON Compatibility)
Il formato di export JSON del sistema (`exporter.py`) deve essere trattato come una API pubblica ed essere strettamente retrocompatibile con gli script di legacy evaluation.
- La radice del JSON deve contenere esattamente due chiavi: `"run_metadata"` e `"results"`.
- `"run_metadata"` deve sempre includere il dizionario `"hardware_info"` autocompilato.
- L'array `"results"` contiene l'output del RAG.
- **Importante:** Le metriche di valutazione non devono MAI essere esportate come un array separato. Devono essere sempre nidificate all'interno del singolo oggetto risultato sotto la chiave `"evaluation": { ... }`.


--- END OF FILE: doc/guidelines.md ---
----------------------------------------

--- START OF FILE: doc/patch.md ---

# TASK: Fix Export JSON Format (Hardware Info)

## Obiettivo
Popolare l'oggetto `hardware_info` nell'esportazione JSON usando la libreria standard di Python, senza aggiungere dipendenze esterne.

### 1. `app/services/exporter.py`
Aggiungi le seguenti importazioni in cima al file, subito sotto `import json`:
```python
import os
import platform
import subprocess
import re
```

Aggiungi questa funzione helper subito prima di `def export_run_json`:
```python
def _get_hardware_info() -> dict:
    info = {
        "os": platform.system(),
        "kernel": platform.release(),
        "cpu_model": platform.processor() or "Unknown",
        "cpu_cores": os.cpu_count() or "Unknown",
        "ram_total": "Unknown",
        "gpu_model": "Unknown",
        "gpu_driver": "Unknown",
        "gpu_vram": "Unknown",
        "cuda_version": "Unknown"
    }

    if platform.system() == "Linux":
        try:
            with open("/etc/os-release") as f:
                lines = dict(l.strip().split("=", 1) for l in f if "=" in l)
                if "PRETTY_NAME" in lines:
                    info["os"] = lines["PRETTY_NAME"].strip('"')
            with open("/proc/meminfo") as f:
                for line in f:
                    if line.startswith("MemTotal:"):
                        kb = int(line.split()[1])
                        info["ram_total"] = f"{kb // 1024 // 1024}Gi"
                        break
            with open("/proc/cpuinfo") as f:
                for line in f:
                    if line.startswith("model name"):
                        info["cpu_model"] = line.split(":", 1)[1].strip()
                        break
        except Exception:
            pass

    # Try to fetch NVIDIA GPU data
    try:
        smi = subprocess.check_output(
            ["nvidia-smi", "--query-gpu=name,driver_version,memory.total", "--format=csv,noheader"],
            text=True, timeout=2
        ).strip().split(', ')
        info["gpu_model"], info["gpu_driver"], info["gpu_vram"] = smi[0], smi[1], smi[2]
        
        smi_full = subprocess.check_output(["nvidia-smi"], text=True, timeout=2)
        match = re.search(r"CUDA Version:\s*([\d\.]+)", smi_full)
        if match:
            info["cuda_version"] = match.group(1)
    except Exception:
        pass

    return info
```

Sostituisci la definizione della variabile `metadata` all'interno di `export_run_json` con:
```python
    metadata = {
        "timestamp": run_dict.get("started_at") or run_dict.get("created_at"),
        "rag_model": run_dict.get("rag_model", ""),
        "embedding_model": run_dict.get("embedding_model", ""),
        "retriever_config": {"top_k": run_dict.get("top_k", 8)},
        "evaluator_model": None,
        "hardware_info": _get_hardware_info(),
    }
```



--- END OF FILE: doc/patch.md ---
----------------------------------------

--- START OF FILE: doc/todos.md ---

# ToDos
- Fare in modo che nella schermata "runs", per ogni test run si controlli se tutte le domande del golden dataset sono state già fatte al rag. in caso contrario mostrare uno stato diverso da "completed" nella card della run, facendo capire che non tutte le domande sono state poste al rag.

---

### 1. Dashboard di Comparazione (Analisi Comparativa)
Il cuore scientifico non è la singola esecuzione, ma il confronto.
* **Obiettivo:** Creare una tab "Compare" per confrontare due o più Run (es. *Llama 3 vs Mistral* o *Top-K=3 vs Top-K=10*).
* **Output:** Generazione automatica di **Radar Charts** per le metriche e tabelle di **Win Rate** (Modello A vs Modello B). È il materiale visivo fondamentale per i risultati della tesi.

### 2. Red Teaming & Security (Il "Gancio" Pubblicazione)
La sicurezza dei RAG è un tema caldissimo e meno inflazionato della semplice accuratezza.
* **Obiettivo:** Inserire test per **Prompt Injection** (istruzioni malevole nella query) e **Context Poisoning** (dati corrotti nel database).
* **Valore:** Trasforma il tool in un framework di *Security Assessment*, aumentando drasticamente le chance di pubblicazione in ambito IEEE/ACM.

### 3. Meta-Evaluation (Validazione del Giudice)
Devi dimostrare scientificamente che il tuo "LLM-as-a-judge" è affidabile.
* **Obiettivo:** Implementare una modalità **Human-in-the-loop** dove l'utente valida o corregge il voto dell'IA.
* **Metrica:** Calcolare il **Coefficiente Kappa di Cohen** per misurare l'allineamento tra umano e IA. Senza questo dato, la metodologia della tesi è attaccabile.

### 4. Green AI & Efficienza Ingegneristica
Aggiungi una dimensione di sostenibilità e costi all'analisi.
* **Obiettivo:** Sfruttare i dati hardware per calcolare il **consumo energetico (Watt/ora)** e il **costo per 1k token**.
* **Analisi:** Studiare il trade-off: *"Vale la pena consumare il 400% di energia in più per un incremento di accuratezza del 5%?"*

### 5. RAG Multi-Turn (Sessioni Conversazionali)
Passa dal test a domanda singola alla valutazione della memoria.
* **Obiettivo:** Testare la capacità del sistema di gestire **coreferenze** (es. "Chi è il suo CEO?" riferito a un'azienda citata prima).
* **Valore:** Analizzare la degradazione del contesto nel tempo, un aspetto critico nei chatbot reali spesso ignorato dai benchmark standard.


--- END OF FILE: doc/todos.md ---
----------------------------------------

--- START OF FILE: doc/tree_structure.md ---

 Ora creo una struttura ad albero navigabile ottimizzata per agenti LLM, basata sulle best practices trovate:
Ho creato la struttura ad albero navigabile per agenti LLM. Ecco il contenuto completo:

---

# 🧭 RagTester — LLM Navigation Tree

> **Formato ottimizzato per agenti LLM** — Struttura gerarchica con metadati per ricerca rapida

---

## 📁 INDICE RAPIDO PER FEATURE

| Feature da Modificare | File Principali | File Secondari |
|----------------------|-----------------|------------------|
| **Gestione Progetti** | `app/routes/projects.py` | `app/static/js/views/projects.js`, `app/database.py` (tabella `projects`) |
| **Dataset Golden** | `app/routes/dataset.py` | `app/static/js/views/dataset.js`, `app/services/question_gen.py` |
| **Upload Documenti** | `app/services/doc_parser.py` | `app/routes/dataset.py` → `upload_document()` |
| **Generazione Domande** | `app/services/question_gen.py` | `app/routes/dataset.py` → `generate_questions()` |
| **Esecuzione Run** | `app/services/runner.py` | `app/routes/runs.py` → `execute_run()` |
| **Valutazione Risultati** | `app/services/evaluator.py` | `app/routes/runs.py` → `evaluate()` |
| **Configurazione LLM** | `app/services/llm_client.py` | `app/routes/settings.py` |
| **UI/UX Generale** | `app/static/js/ui.js` | `app/static/css/main.css` |
| **Database/Schema** | `app/database.py` | tutte le tabelle SQL |
| **Export Dati** | `app/services/exporter.py` | `app/routes/runs.py` → `export_run()` |

---

## 🌳 STRUTTURA AD ALBERO

```
RagTester/
├── 📄 ENTRY POINTS
│   ├── run.py                    # Avvio applicazione Flask
│   └── app/__init__.py           # Factory app, init DB, seed settings
│
├── 🗄️ DATABASE LAYER
│   └── app/database.py
│       ├── get_db()              # Context manager SQLite
│       ├── init_db()             # Creazione schema
│       └── SCHEMA_SQL            # DDL completo (8 tabelle)
│           ├── projects          # PK: id
│           ├── project_versions  # FK: project_id
│           ├── documents         # FK: project_id
│           ├── golden_items      # FK: project_id
│           ├── runs              # FK: project_id, version_id
│           ├── run_results       # FK: run_id, golden_item_id
│           ├── evaluations       # FK: result_id
│           └── settings          # KV store
│
├── 🌐 API ROUTES (app/routes/)
│   ├── projects.py               # CRUD Progetti + Versioni
│   │   ├── list_projects()
│   │   ├── create_project()
│   │   ├── get_project(id)
│   │   ├── update_project(id)
│   │   ├── delete_project(id)
│   │   └── add_version(pid)
│   │
│   ├── dataset.py                # Dataset + Documenti
│   │   ├── list_items(pid)
│   │   ├── create_item(pid)
│   │   ├── update_item(pid, iid)
│   │   ├── delete_item(pid, iid)
│   │   ├── list_documents(pid)
│   │   ├── upload_document(pid)     # ← usa doc_parser
│   │   ├── delete_document(pid, did)
│   │   ├── generate_questions(pid)  # ← usa question_gen (async job)
│   │   ├── generation_status(pid, job_key)
│   │   └── export_dataset(pid)
│   │
│   ├── runs.py                   # Esecuzione e Valutazione
│   │   ├── list_runs(pid)
│   │   ├── create_run(pid)
│   │   ├── execute_run(pid, rid)    # ← usa runner (async)
│   │   ├── evaluate(pid, rid)         # ← usa evaluator (async)
│   │   ├── run_progress(pid, rid)
│   │   ├── get_run(pid, rid)
│   │   ├── run_summary(pid, rid)
│   │   ├── export_run(pid, rid)
│   │   └── delete_run(pid, rid)
│   │
│   └── settings.py               # Configurazione LLM
│       ├── get_settings()
│       ├── update_settings()
│       ├── ollama_models()
│       └── ollama_status()
│
├── ⚙️ BUSINESS SERVICES (app/services/)
│   ├── doc_parser.py             # Parsing documenti
│   │   ├── parse_document(filename, bytes) → str
│   │   ├── _parse_text(bytes)
│   │   ├── _parse_markdown(bytes)
│   │   └── _parse_pdf(bytes)     # optional pypdf
│   │
│   ├── question_gen.py           # Generazione QA con LLM
│   │   ├── generate_questions_from_document(content, source_file, settings, n=5)
│   │   └── _extract_json_array(text)
│   │
│   ├── runner.py                 # Esecuzione test RAG
│   │   ├── _query_rag(endpoint, query, timeout=60) → (answer, contexts, latency)
│   │   ├── _extract_contexts_openai(data)
│   │   ├── _parse_retrieval_scores(contexts)
│   │   ├── run_tests_for_run(run_id, progress_callback)
│   │   ├── _set_run_status(run_id, status)
│   │   └── _mark_run_complete(run_id)
│   │
│   ├── evaluator.py              # Valutazione LLM-as-judge
│   │   ├── _extract_json(text) → dict
│   │   ├── _evaluate_single(item, settings) → dict
│   │   └── evaluate_run(run_id, settings, progress_callback)
│   │       # Metriche: answer_correctness, context_relevance, faithfulness, answer_relevance (0-100)
│   │
│   ├── llm_client.py             # Abstraction LLM
│   │   ├── class OllamaClient
│   │   │   ├── __init__(base_url, model)
│   │   │   ├── generate(prompt, temperature=0.7)
│   │   │   └── list_models()
│   │   ├── class GeminiClient
│   │   │   ├── __init__(api_key, model)
│   │   │   ├── generate(prompt, temperature=0.2)
│   │   │   └── list_models()
│   │   └── get_llm_client(settings, role='default')
│   │
│   └── exporter.py               # Export JSON
│       ├── export_run_json(run_id, include_evaluations=False)
│       └── export_golden_dataset_json(project_id)
│
├── 🎨 FRONTEND (app/static/)
│   ├── css/
│   │   └── main.css              # Variabili CSS, componenti UI
│   │
│   └── js/
│       ├── api.js                # (no exports - utility interne)
│       ├── app.js                # Router principale, gestione progetti
│       │   ├── openProject(pid)
│       │   ├── switchTab(tabName, pid)
│       │   ├── openEditProjectModal(pid)
│       │   ├── submitEditProject(pid)
│       │   ├── submitAddVersion(pid)
│       │   └── confirmDeleteProject(pid)
│       │
│       ├── ui.js                 # Componenti UI condivisi
│       │   ├── toast(msg, type, duration)
│       │   ├── openModal(html)
│       │   ├── closeModal()
│       │   ├── showView(id)
│       │   ├── scorePill(val)
│       │   ├── statusBadge(status)
│       │   ├── downloadJson(data, filename)
│       │   ├── esc(str)
│       │   └── poll(fn, intervalMs)
│       │
│       └── views/
│           ├── projects.js       # Lista progetti
│           │   ├── loadProjects()
│           │   ├── renderProjectList(projects)
│           │   ├── openNewProjectModal()
│           │   └── submitNewProject()
│           │
│           ├── dataset.js        # Gestione dataset
│           │   ├── renderDatasetTab(pid)
│           │   ├── refreshDocList(pid)
│           │   ├── uploadDocument(pid)
│           │   ├── deleteDocument(pid, did)
│           │   ├── startGeneration(pid)
│           │   ├── refreshDatasetTable(pid)
│           │   ├── openAddItemModal(pid)
│           │   ├── submitAddItem(pid)
│           │   ├── openEditItemModal(pid, iid)
│           │   ├── submitEditItem(pid, iid)
│           │   ├── deleteItem(pid, iid)
│           │   └── exportDataset(pid)
│           │
│           ├── runs.js           # Esecuzione run
│           │   ├── renderRunsTab(pid)
│           │   ├── refreshRunsList(pid)
│           │   ├── openNewRunModal(pid)
│           │   ├── submitNewRun(pid)
│           │   ├── executeRun(pid, rid)
│           │   ├── startEvaluation(pid, rid)
│           │   ├── deleteRun(pid, rid)
│           │   ├── _startRunPolling(pid, rid)
│           │   ├── _startEvalPolling(pid, rid)
│           │   ├── _updateProgressUI(rid, prog, type)
│           │   ├── openRunDetail(pid, rid)
│           │   ├── _renderSummaryMetrics(s)
│           │   ├── _renderResultsTable(results, hasEvals)
│           │   ├── _renderResultDetail(r, hasEvals)
│           │   ├── toggleResultDetail(resultId)
│           │   └── exportRunData(pid, rid, withEval)
│           │
│           └── settings.js       # Configurazione
│               ├── renderSettingsView()
│               ├── onProviderChange()
│               ├── checkOllamaStatus()
│               ├── refreshOllamaModels()
│               └── saveSettings()
│
└── 📄 TEMPLATES
    └── app/templates/index.html  # Single Page Application shell

```

---

## 🔗 FLUSSI DATI CHIAVE

### 1. Upload Documento → Generazione QA
```
[Browser] uploadDocument() 
    → POST /api/projects/{pid}/documents
    → dataset.py:upload_document()
    → doc_parser.py:parse_document()
    → DB:documents
    
[Browser] startGeneration()
    → POST /api/projects/{pid}/generate
    → dataset.py:generate_questions()
    → question_gen.py:generate_questions_from_document()
    → llm_client.py:get_llm_client()
    → DB:golden_items
```

### 2. Creazione Run → Esecuzione → Valutazione
```
[Browser] submitNewRun()
    → POST /api/projects/{pid}/runs
    → runs.py:create_run()
    → DB:runs

[Browser] executeRun()
    → POST /api/projects/{pid}/runs/{rid}/execute
    → runs.py:execute_run()
    → runner.py:run_tests_for_run()
    → _query_rag() per ogni golden_item
    → DB:run_results

[Browser] startEvaluation()
    → POST /api/projects/{pid}/runs/{rid}/evaluate
    → runs.py:evaluate()
    → evaluator.py:evaluate_run()
    → llm_client.py (LLM-as-judge)
    → DB:evaluations
```

---

## 🎯 QUICK REFERENCE: MODIFICHE COMUNI

### Aggiungere un nuovo formato documento
1. **File**: `app/services/doc_parser.py`
2. **Azione**: Aggiungere funzione `_parse_{format}()` e registrarla in `PARSERS`

### Aggiungere una metrica di valutazione
1. **File**: `app/services/evaluator.py`
2. **Azione**: Modificare `_evaluate_single()` e schema DB `evaluations`

### Modificare UI tab Dataset
1. **File**: `app/static/js/views/dataset.js`
2. **Stili**: `app/static/css/main.css`

### Aggiungere campo a Progetto
1. **DB**: `app/database.py` → SCHEMA_SQL → tabella `projects`
2. **API**: `app/routes/projects.py` → CRUD operations
3. **UI**: `app/static/js/views/projects.js`

### Cambiare provider LLM
1. **File**: `app/services/llm_client.py`
3. **Config**: `app/routes/settings.py`
4. **UI**: `app/static/js/views/settings.js`

---

## 📊 SCHEMA DATABASE (RIEPILOGO)

| Tabella | Scopo | Colonne Chiave |
|---------|-------|----------------|
| `projects` | Progetti RAG | id, name, endpoint, created_at |
| `project_versions` | Versioni progetto | id, project_id, version, notes |
| `documents` | Documenti caricati | id, project_id, filename, content |
| `golden_items` | QA di riferimento | id, project_id, query, expected_answer, source_file, category |
| `runs` | Esecuzioni test | id, project_id, version_id, name, status, endpoint, rag_model |
| `run_results` | Risultati singoli | id, run_id, query, expected_answer, generated_answer, retrieved_contexts, latency_sec |
| `evaluations` | Valutazioni LLM | id, result_id, answer_correctness, context_relevance, faithfulness, answer_relevance |
| `settings` | Configurazione | key, value, updated_at |

---

## 🔍 RICERCA SEMANTICA PER CONCETTI

| Concetto | Parole Chiave | File Correlati |
|----------|---------------|----------------|
| "progress bar" | poll, progress, status | `runs.js`, `ui.js` |
| "modal dialog" | openModal, closeModal, modal | `ui.js`, `dataset.js`, `runs.js` |
| "async job" | job_key, generation_status, status | `dataset.py`, `runs.py` |
| "LLM prompt" | generate, prompt, temperature | `question_gen.py`, `evaluator.py`, `llm_client.py` |
| "JSON export" | export, downloadJson | `exporter.py`, `runs.js`, `dataset.js` |
| "RAG endpoint" | endpoint, chat/completions, api/chat | `runner.py`, `projects.py` |
| "evaluation metrics" | correctness, relevance, faithfulness | `evaluator.py`, `runs.js` |

---

## 💡 CONSIGLI PER L'AGENT LLM

1. **Prima di modificare**: Controlla sempre `SCHEMA_SQL` in `database.py` per relazioni tra tabelle
2. **Frontend/Backend**: Le API REST seguono il pattern `/api/projects/{pid}/[resource]`
3. **Async operations**: Upload documenti e generazione domande usano job tracker in-memory
4. **Stato run**: I run hanno stati `pending` → `running` → `completed`/`failed`
5. **Client LLM**: Sempre usare `get_llm_client()` per supportare sia Ollama che Gemini

---

## 📥 Download

[Scarica RagTester-LLM-Navigation-Tree.md](sandbox:///mnt/kimi/output/RagTester-LLM-Navigation-Tree.md)

---

La struttura segue le best practices per l'indicizzazione di codebase per agenti LLM :

- **File Tree** gerarchico con metadati di navigazione
- **Indice rapido per feature** per trovare immediatamente i file rilevanti
- **Flussi dati** che mostrano le dipendenze tra componenti
- **Quick Reference** per modifiche comuni
- **Ricerca semantica** per concetti trasversali

--- END OF FILE: doc/tree_structure.md ---
----------------------------------------

--- START OF FILE: doc/where2find.md ---

Per orientarsi rapidamente nella codebase di **RagTester** e sapere esattamente dove intervenire per modificare una specifica funzionalità o interfaccia, è utile suddividere il sistema nelle sue componenti principali: **Frontend (UI)**, **API Client**, **Backend (Routes)** e **Logica di Business (Services)**.

Di seguito una tabella dettagliata che mappa ogni parte del software ai relativi file:

### 🗺️ Mappa del Codice di RagTester

| Componente del Sistema | Frontend (Vista UI) | Frontend (Chiamate API) | Backend (Route API) | Logica / Servizio (Python) | Database (Tabella) |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Gestione Progetti** (Sidebar e Modali) | `js/views/projects.js` | `js/api.js` (`listProjects`, `createProject`) | `routes/projects.py` | - | `projects` |
| **Versionamento RAG** (Chip v1, v2...) | `js/app.js` (`openEditProjectModal`) | `js/api.js` (`addVersion`) | `routes/projects.py` (`add_version`) | - | `project_versions` |
| **Knowledge Base Documents** (Card Upload/Lista) | `js/views/dataset.js` (`refreshDocList`, `uploadDocument`) | `js/api.js` (`listDocs`, `uploadDoc`) | `routes/dataset.py` (`list_documents`, `upload_document`) | `services/doc_parser.py` | `documents` |
| **Generazione Automatica Domande** | `js/views/dataset.js` (`startGeneration`) | `js/api.js` (`generateQs`) | `routes/dataset.py` (`generate_questions`) | `services/question_gen.py` | `golden_items` |
| **Golden Dataset** (Tabella Query/Risposte) | `js/views/dataset.js` (`refreshDatasetTable`, `openEditItemModal`) | `js/api.js` (`listItems`, `updateItem`) | `routes/dataset.py` (`list_items`, `update_item`) | - | `golden_items` |
| **Esecuzione Test (Runs)** | `js/views/runs.js` (`renderRunsTab`, `executeRun`) | `js/api.js` (`createRun`, `executeRun`) | `routes/runs.py` (`create_run`, `execute_run`) | `services/runner.py` | `runs`, `run_results` |
| **Valutazione (LLM-as-a-judge)** | `js/views/runs.js` (`startEvaluation`) | `js/api.js` (`evaluateRun`) | `routes/runs.py` (`evaluate`) | `services/evaluator.py` | `evaluations` |
| **Visualizzazione Risultati** (Metriche e Score) | `js/views/runs.js` (`_renderSummaryMetrics`, `_renderResultsTable`) | `js/api.js` (`getRun`, `getRunSummary`) | `routes/runs.py` (`get_run`, `run_summary`) | - | `run_results`, `evaluations` |
| **Esportazione Dati** (JSON) | `js/views/dataset.js` o `js/views/runs.js` | `js/api.js` (`exportDataset`, `exportRun`) | `routes/dataset.py` o `routes/runs.py` | `services/exporter.py` | - |
| **Impostazioni Globali** (API Key, Modelli) | `js/views/settings.js` | `js/api.js` (`getSettings`, `saveSettings`) | `routes/settings.py` | `services/llm_client.py` | `settings` |

---

### 🔍 Esempi di Casistiche comuni

*   **Modificare lo stile grafico (colori, font, layout):**
    *   Intervenire esclusivamente su `app/static/css/main.css`.
    *   Se bisogna modificare la struttura HTML della pagina principale: `app/templates/index.html`.

*   **Modificare il comportamento della card "Knowledge Base Documents":**
    *   **Per l'aspetto visivo/testi nella card**: Modifica il template string dentro `renderDatasetTab` in `app/static/js/views/dataset.js`.
    *   **Per cambiare i tipi di file supportati**: Modifica il dizionario `PARSERS` in `app/services/doc_parser.py` e aggiorna l'attributo `accept` nell'input HTML in `app/static/js/views/dataset.js`.

*   **Aggiungere un nuovo parametro di configurazione (es. una nuova API Key):**
    *   **Database**: Aggiungi il valore di default in `SCHEMA_SQL` dentro `app/database.py`.
    *   **Frontend**: Aggiungi il campo di input in `app/static/js/views/settings.js`.
    *   **Backend**: Gestisci la persistenza in `app/routes/settings.py`.

*   **Cambiare il prompt di valutazione dell'LLM:**
    *   Modifica la costante `_EVAL_PROMPT` nel file `app/services/evaluator.py`.

*   **Modificare come il sistema legge i PDF:**
    *   Intervieni sulla funzione `_parse_pdf` in `app/services/doc_parser.py`.

--- END OF FILE: doc/where2find.md ---
----------------------------------------

--- START OF FILE: 🗄️ data/rag_tester.db ---

# Database: rag_tester.db
## Overview
- Total Tables: 9
- Total Rows: 40
- File Size: 90,112 bytes (88.00 KB)

## Schema Details

### Table: `projects`
- Rows: 1

#### Columns:
| Column | Type | Nullable | Default | PK |
|--------|------|----------|---------|-----|
| `id` | INTEGER | ✓ | - | ✓ |
| `name` | TEXT | NOT NULL | - |  |
| `description` | TEXT | ✓ | - |  |
| `endpoint` | TEXT | NOT NULL | - |  |
| `created_at` | TEXT | NOT NULL | strftime('%Y-%m-%dT%H:%M:%SZ','now') |  |
| `updated_at` | TEXT | NOT NULL | strftime('%Y-%m-%dT%H:%M:%SZ','now') |  |

---

### Table: `project_versions`
- Rows: 1

#### Columns:
| Column | Type | Nullable | Default | PK |
|--------|------|----------|---------|-----|
| `id` | INTEGER | ✓ | - | ✓ |
| `project_id` | INTEGER | NOT NULL | - |  |
| `version` | TEXT | NOT NULL | 'v1' |  |
| `notes` | TEXT | ✓ | - |  |
| `created_at` | TEXT | NOT NULL | strftime('%Y-%m-%dT%H:%M:%SZ','now') |  |

#### Foreign Keys:
- `project_id` → `projects`.`id` (ON UPDATE: NO ACTION, ON DELETE: CASCADE)

#### Indexes:
- UNIQUE `sqlite_autoindex_project_versions_1` on (`project_id`, `version`)

---

### Table: `documents`
- Rows: 1

#### Columns:
| Column | Type | Nullable | Default | PK |
|--------|------|----------|---------|-----|
| `id` | INTEGER | ✓ | - | ✓ |
| `project_id` | INTEGER | NOT NULL | - |  |
| `filename` | TEXT | NOT NULL | - |  |
| `content` | TEXT | NOT NULL | - |  |
| `created_at` | TEXT | NOT NULL | strftime('%Y-%m-%dT%H:%M:%SZ','now') |  |

#### Foreign Keys:
- `project_id` → `projects`.`id` (ON UPDATE: NO ACTION, ON DELETE: CASCADE)

---

### Table: `golden_items`
- Rows: 7

#### Columns:
| Column | Type | Nullable | Default | PK |
|--------|------|----------|---------|-----|
| `id` | INTEGER | ✓ | - | ✓ |
| `project_id` | INTEGER | NOT NULL | - |  |
| `query` | TEXT | NOT NULL | - |  |
| `expected_answer` | TEXT | NOT NULL | - |  |
| `source_file` | TEXT | ✓ | - |  |
| `category` | TEXT | NOT NULL | 'standard' |  |
| `created_at` | TEXT | NOT NULL | strftime('%Y-%m-%dT%H:%M:%SZ','now') |  |
| `updated_at` | TEXT | NOT NULL | strftime('%Y-%m-%dT%H:%M:%SZ','now') |  |

#### Foreign Keys:
- `project_id` → `projects`.`id` (ON UPDATE: NO ACTION, ON DELETE: CASCADE)

---

### Table: `runs`
- Rows: 1

#### Columns:
| Column | Type | Nullable | Default | PK |
|--------|------|----------|---------|-----|
| `id` | INTEGER | ✓ | - | ✓ |
| `project_id` | INTEGER | NOT NULL | - |  |
| `version_id` | INTEGER | ✓ | - |  |
| `name` | TEXT | NOT NULL | - |  |
| `status` | TEXT | NOT NULL | 'pending' |  |
| `rag_model` | TEXT | ✓ | - |  |
| `embedding_model` | TEXT | ✓ | - |  |
| `top_k` | INTEGER | ✓ | - |  |
| `endpoint` | TEXT | NOT NULL | - |  |
| `started_at` | TEXT | ✓ | - |  |
| `completed_at` | TEXT | ✓ | - |  |
| `created_at` | TEXT | NOT NULL | strftime('%Y-%m-%dT%H:%M:%SZ','now') |  |

#### Foreign Keys:
- `version_id` → `project_versions`.`id` (ON UPDATE: NO ACTION, ON DELETE: SET NULL)
- `project_id` → `projects`.`id` (ON UPDATE: NO ACTION, ON DELETE: CASCADE)

---

### Table: `run_results`
- Rows: 7

#### Columns:
| Column | Type | Nullable | Default | PK |
|--------|------|----------|---------|-----|
| `id` | INTEGER | ✓ | - | ✓ |
| `run_id` | INTEGER | NOT NULL | - |  |
| `golden_item_id` | INTEGER | ✓ | - |  |
| `category` | TEXT | NOT NULL | 'standard' |  |
| `query` | TEXT | NOT NULL | - |  |
| `expected_answer` | TEXT | NOT NULL | - |  |
| `generated_answer` | TEXT | ✓ | - |  |
| `retrieved_contexts` | TEXT | ✓ | - |  |
| `latency_sec` | REAL | ✓ | - |  |
| `status` | TEXT | NOT NULL | 'pending' |  |
| `n_retrieved` | INTEGER | ✓ | 0 |  |
| `retrieval_scores` | TEXT | ✓ | - |  |
| `output_token_count` | INTEGER | ✓ | 0 |  |

#### Foreign Keys:
- `golden_item_id` → `golden_items`.`id` (ON UPDATE: NO ACTION, ON DELETE: SET NULL)
- `run_id` → `runs`.`id` (ON UPDATE: NO ACTION, ON DELETE: CASCADE)

---

### Table: `evaluations`
- Rows: 7

#### Columns:
| Column | Type | Nullable | Default | PK |
|--------|------|----------|---------|-----|
| `id` | INTEGER | ✓ | - | ✓ |
| `result_id` | INTEGER | NOT NULL | - |  |
| `evaluator_model` | TEXT | NOT NULL | - |  |
| `answer_correctness` | INTEGER | ✓ | - |  |
| `context_relevance` | INTEGER | ✓ | - |  |
| `faithfulness` | INTEGER | ✓ | - |  |
| `answer_relevance` | INTEGER | ✓ | - |  |
| `evaluated_at` | TEXT | NOT NULL | strftime('%Y-%m-%dT%H:%M:%SZ','now') |  |

#### Foreign Keys:
- `result_id` → `run_results`.`id` (ON UPDATE: NO ACTION, ON DELETE: CASCADE)

#### Indexes:
- UNIQUE `sqlite_autoindex_evaluations_1` on (`result_id`)

---

### Table: `settings`
- Rows: 11

#### Columns:
| Column | Type | Nullable | Default | PK |
|--------|------|----------|---------|-----|
| `key` | TEXT | ✓ | - | ✓ |
| `value` | TEXT | NOT NULL | - |  |
| `updated_at` | TEXT | NOT NULL | strftime('%Y-%m-%dT%H:%M:%SZ','now') |  |

#### Indexes:
- UNIQUE `sqlite_autoindex_settings_1` on (`key`)

---

### Table: `question_categories`
- Rows: 4

#### Columns:
| Column | Type | Nullable | Default | PK |
|--------|------|----------|---------|-----|
| `name` | TEXT | ✓ | - | ✓ |
| `description` | TEXT | NOT NULL | - |  |
| `prompt_template` | TEXT | NOT NULL | - |  |
| `is_builtin` | INTEGER | ✓ | 0 |  |

#### Indexes:
- UNIQUE `sqlite_autoindex_question_categories_1` on (`name`)

---


--- END OF FILE: data/rag_tester.db ---
----------------------------------------

