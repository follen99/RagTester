# Project Context: RagTester

================================================================================
### PROJECT STRUCTURE ###
================================================================================

> Total Size: 56.69 KB | Est. Tokens: ~14,514
📁 RagTester/
├── 📁 app/ (100.0% | ~14.5k t)
│   ├── 📄 database.py (8.4% | ~1.2k t)
│   ├── 📁 routes/ (26.4% | ~3.8k t)
│   │   ├── 📄 dataset.py (13.0% | ~1.9k t)
│   │   └── 📄 runs.py (13.4% | ~2.0k t)
│   ├── 📁 services/ (24.2% | ~3.5k t)
│   │   ├── 📄 evaluator.py (8.9% | ~1.3k t)
│   │   ├── 📄 question_gen.py (5.6% | ~814t)
│   │   └── 📄 runner.py (9.7% | ~1.4k t)
│   └── 📁 static/ (41.0% | ~5.9k t)
│       └── 📁 js/ (41.0% | ~5.9k t)
│           └── 📁 views/ (41.0% | ~5.9k t)
│               ├── 📄 dataset.js (17.5% | ~2.5k t)
│               └── 📄 runs.js (23.5% | ~3.4k t)
└── 📁 doc/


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
"""


--- END OF FILE: app/database.py ---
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
    doc_scope = doc_id if doc_id is not None else "all"
    job_key = f"{project_id}_{doc_scope}_{uuid4().hex[:8]}"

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

