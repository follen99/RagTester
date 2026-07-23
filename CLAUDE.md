# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project

RagTester is a Flask web app for benchmarking RAG (Retrieval-Augmented Generation) systems methodically and reproducibly: upload source documents, auto-generate a "golden dataset" of QA pairs, run them against a RAG endpoint, score the results with an LLM-as-judge, and compare runs. UI strings, docs, and commit messages are largely in Italian.

## Commands

```bash
# Setup (venv already exists at ./venv, python 3.10)
source venv/bin/activate
pip install -r requirements.txt      # add pypdf manually for PDF doc support

# Configure
cp .env.example .env                 # then edit LLM_PROVIDER, OLLAMA_*/GOOGLE_* values

# Run (dev server, auto-creates data/rag_tester.db on first launch)
python run.py                        # → http://localhost:5000
FLASK_DEBUG=true python run.py       # with auto-reload
```

There is no configured test runner (`test/test_patch_step1.py` is currently empty, no pytest.ini/conftest). Verify changes by running the app and exercising the flow in the browser, or by checking against `app/database.py`'s schema directly with `sqlite3 data/rag_tester.db`.

No frontend build step — the frontend is Vanilla JS/CSS served directly by Flask, no npm/webpack/bundler involved.

## Architecture

**Stack:** Flask (Blueprint pattern) + raw `sqlite3` (zero ORM, no SQLAlchemy) + Vanilla JS/CSS SPA. No frontend framework, no build step, no npm dependency.

### Backend layout
- `run.py` — entry point, starts Flask.
- `app/__init__.py` — app factory: initializes DB, seeds `settings` table from `.env` (only if DB values are empty/default), registers all blueprints.
- `app/database.py` — the single source of truth for schema. `get_db()` is a context manager yielding a `sqlite3.Connection` (WAL mode, foreign keys on, commits/rollbacks automatically). `SCHEMA_SQL` at the bottom defines all tables; `_run_post_init_migrations()` handles additive column migrations for existing local DBs (there is no migration framework — new columns get an `ALTER TABLE ... ADD COLUMN` guarded by a `PRAGMA table_info` check).
- `app/routes/*.py` — one Blueprint per resource, all mounted under `/api/projects/<int:project_id>/...` except `settings.py` (`/api/settings`), `utils.py` (`/api/utils`, endpoint reachability check), and `logs_route.py` (`/api/logs`, backs the in-app terminal).
- `app/services/*.py` — business logic, called from routes; routes stay thin.

### Data model (`app/database.py`)
`projects` → `project_versions` (v1, v2... to track RAG evolution) → `documents` (uploaded source files) → `golden_items` (query/expected_answer pairs, tagged with a `category`) → `runs` (one execution config: rag_model, embedding_model, top_k, endpoint, hardware_info snapshot) → `run_results` (one row per golden item per run: generated_answer, retrieved_contexts, latency, tokens) → `evaluations` (4 LLM-judge scores per result_id). `settings` is a flat key/value config store. `question_categories` holds the 4 built-in question categories (standard, edge_case, adversarial, factual) plus any custom ones. `async_jobs` tracks background job state (see below) in SQLite instead of an in-process dict, so progress survives across requests.

### Async job pattern
Long-running work (question generation, run execution, evaluation) runs in a background thread, tracked via `app/services/job_manager.py` (`create_job`, `update_job_progress`, `set_job_done/error/cancelled`) against the `async_jobs` table. The frontend polls a `/progress` or `/generate/status/<job_key>` endpoint. Cancellation is cooperative: a `threading.Event` (`stop_event`) is threaded through `runner.py`/`evaluator.py`/`llm_client.py` and checked between/during requests — routes register the event via `_register_stop_event(job_key, event)` in `runs.py` so a `/cancel` call can signal it. Jobs are resumable: `run_tests_for_run` only processes `run_results` rows with `status = 'pending'`, so re-triggering execution picks up where it left off.

### RAG querying (`app/services/runner.py`)
`_query_rag()` tries an OpenAI-compatible endpoint first (`POST {endpoint}/v1/chat/completions`), falling back to a custom `POST {endpoint}/api/chat` (`{"message": query}` → `{"response"|"message": ...}`) if that fails. It extracts `retrieved_contexts` from either shape and captures raw hardware info (CPU/RAM/GPU via `psutil`/`GPUtil`) once per run.

### LLM abstraction (`app/services/llm_client.py`)
Two providers, `OllamaClient` and `GeminiClient`, both selected via `get_llm_client(settings, role)` — **never instantiate a client directly**. `role` is `'question_gen' | 'evaluator' | 'default'`; if `{role}_model` is set in settings it overrides the provider's base model. Also handles:
- **Context-window fitting** for Ollama: `_fit_prompt()` computes/truncates prompts to stay within `OLLAMA_MAX_CTX` (env, default 32768) minus a headroom percentage, truncating the `RETRIEVED CONTEXTS:` section first since query/answers must never be cut.
- **Rate limiting**: `generate_with_limits()` applies a token/request-per-minute/per-day limiter (`llm_tpm`/`llm_rpm`/`llm_rpd` settings) shared across calls — relevant for cloud providers like Gemini free tier.

### Evaluation (`app/services/evaluator.py`)
`evaluate_run()` LLM-judges every `run_results` row with `status='success'` and no existing `evaluations` row. `_EVAL_PROMPT` asks for 4 integer 0-100 scores (`answer_correctness`, `context_relevance`, `faithfulness`, `answer_relevance`) as bare JSON. `_extract_json()` handles markdown-fenced/prose-embedded JSON responses defensively. `_scores_suspicious()` detects degenerate results (all-0, all-1, or any `-1` sentinel) and triggers a single automatic retry. If retrieved contexts contain only metadata (no actual text), `context_relevance`/`faithfulness` are forced to 0 since they can't be reliably assessed — see `_contexts_have_text()`.

### Export format (`app/services/exporter.py`) — treat as a public API
`export_run_json()` output must stay backward-compatible with legacy evaluation scripts:
- Root JSON has exactly two keys: `"run_metadata"` and `"results"`.
- `"run_metadata"` always includes a `"hardware_info"` dict.
- Per-result evaluation scores are nested under `"evaluation": {...}` inside each result object — **never** exported as a separate top-level array.

`app/services/benchmark_report.py` (`build_html()`) generates a self-contained comparison HTML report (Chart.js, radar/bar/scatter charts, per-question tables) from one or more exported run dicts; used by the `/compare` routes.

### Frontend (`app/static/`)
Single Page Application, no router library — `app/templates/index.html` is the shell, `app/static/js/app.js` handles view switching (`switchTab`, `openProject`). Conventions enforced by `doc/guidelines.md`:
- **No raw `fetch()` in view files.** All API calls go through the wrapper methods in `app/static/js/api.js`.
- **No custom modal/alert/toast code.** Use the globals in `app/static/js/ui.js`: `toast(msg, type)`, `openModal(html)` / `closeModal()`.
- **Icons** are Lucide, inlined as literal SVG strings in JS helper functions — never loaded from a CDN.
- **Colors**: never hardcode hex values in JS or new CSS; use the CSS custom properties defined in `app/static/css/main.css` (dark theme: `--bg`/`--bg-1..3`, `--text`/`--text-2/3`, `--accent`, `--green`, `--red`, `--yellow`), and typography vars `--sans`/`--mono`. Reuse `.card`, `.btn-primary/secondary/danger`, `.data-table`, `.chip` component classes.
- `app/static/js/terminal.js` is a self-initializing floating log viewer that polls `/api/logs/` (backed by `app/services/log_buffer.py`, an in-memory ring buffer attached to the root Python logger).

### Where to make common changes
| Change | Files |
|---|---|
| New document format for upload | `app/services/doc_parser.py`: add `_parse_{format}()`, register in `PARSERS` dict; update `accept` attribute in `dataset.js` upload input |
| New LLM provider | `app/services/llm_client.py`: new client class + wire into `get_llm_client()` |
| Change eval prompt/metrics | `_EVAL_PROMPT` and `_evaluate_single()` in `app/services/evaluator.py`, plus `evaluations` schema in `database.py` if adding a metric |
| New settings field | default in `SCHEMA_SQL` (`database.py`) → persistence in `routes/settings.py` → input in `views/settings.js` |
| New project field | `SCHEMA_SQL` → `routes/projects.py` CRUD → `views/projects.js` |
| Run comparison report | `app/services/benchmark_report.py` (HTML/Chart.js generation), wired via `app/routes/compare.py` |

Full endpoint-by-endpoint and function-by-function index (may drift slightly from current code — verify against source): `doc/where2find.md`, `doc/tree_structure.md`. Full AI-agent style guide (source for the rules above): `doc/guidelines.md`.
