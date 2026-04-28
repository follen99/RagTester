# RagTester — Technical Reference Documentation

**Version:** inferred from codebase snapshot  
**Date:** 2026-04-21  
**Scope:** Complete architectural and implementation-level description of the RagTester platform. This document is intended as a technical lookup reference for developers maintaining or extending the system.

---

## 1. Overview & Technology Stack

RagTester is a single-tenant web application for benchmarking Retrieval-Augmented Generation (RAG) chatbot endpoints. It provides a closed-loop workflow: document ingestion → synthetic golden-question generation → automated RAG endpoint querying → LLM-as-judge evaluation → comparative HTML reporting.

| Layer | Technology | Notes |
|-------|-----------|-------|
| **Backend** | Python 3, Flask (Blueprint-based) | Zero-ORM SQLite access via raw `sqlite3` |
| **Database** | SQLite (`rag_tester.db`) | WAL mode enabled; foreign keys enforced; migrations embedded in `database.py` |
| **Async Execution** | `threading.Thread` (daemon) | Background jobs for generation, execution, evaluation; state persisted in `async_jobs` table |
| **HTTP Client** | `httpx.AsyncClient` | Async RAG endpoint queries in `runner.py` |
| **Frontend** | Vanilla JS (ES6+), CSS variables | No framework; tab-based SPA architecture |
| **Charts** | Chart.js 4.4.1 (CDN) | Used in benchmark reports (radar, bar, line, scatter) |
| **Report Engine** | Pure Python string templating | `benchmark_report.py` emits self-contained HTML with embedded JS/CSS |

---

## 2. Project Structure

```
RagTester/
├── app/
│   ├── database.py              # SQLite context manager, schema, migrations
│   ├── routes/
│   │   ├── compare.py           # Comparative reporting endpoints
│   │   ├── dataset.py           # Golden items, documents, question generation
│   │   └── runs.py              # Run lifecycle, execution, evaluation
│   ├── services/
│   │   ├── benchmark_report.py  # HTML report generator (standalone script + module)
│   │   ├── evaluator.py         # LLM-as-judge scoring (4 metrics, 0-100)
│   │   ├── job_manager.py       # SQLite-backed async job state machine
│   │   ├── question_gen.py      # Synthetic QA pair generation from documents
│   │   └── runner.py            # Async RAG endpoint querying
│   └── static/js/views/
│       ├── compare.js           # Run selection & iframe-embedded report
│       ├── dataset.js           # Document upload, generation UI, golden dataset CRUD
│       └── runs.js              # Run dashboard, progress polling, result inspection
└── test/
    └── test_patch_step1.py      # (empty in snapshot)
```

---

## 3. Database Layer (`app/database.py`)

### 3.1 Connection Management
- **Context manager:** `get_db()` yields a `sqlite3.Connection` with `row_factory = sqlite3.Row`.
- **Path resolution:** `DB_PATH = Path(__file__).parent.parent / "data" / "rag_tester.db"`.
- **PRAGMAs on every connection:**
  - `journal_mode=WAL` — enables concurrent readers during writes.
  - `foreign_keys=ON` — referential integrity enforced.
- **Transaction semantics:** `yield` inside `try`; explicit `commit()` on success, `rollback()` on exception.

### 3.2 Schema

#### `projects`
| Column | Type | Constraints |
|--------|------|-------------|
| `id` | INTEGER PK AUTOINCREMENT | |
| `name` | TEXT NOT NULL | |
| `description` | TEXT | |
| `endpoint` | TEXT NOT NULL | Default RAG endpoint URL |
| `created_at` | TEXT | ISO-8601 UTC via `strftime` |
| `updated_at` | TEXT | ISO-8601 UTC via `strftime` |

#### `project_versions`
| Column | Type | Constraints |
|--------|------|-------------|
| `id` | INTEGER PK AUTOINCREMENT | |
| `project_id` | INTEGER NOT NULL | FK → `projects(id)` ON DELETE CASCADE |
| `version` | TEXT NOT NULL DEFAULT 'v1' | |
| `notes` | TEXT | |
| `created_at` | TEXT | |
| UNIQUE(project_id, version) | | |

#### `documents`
| Column | Type | Constraints |
|--------|------|-------------|
| `id` | INTEGER PK AUTOINCREMENT | |
| `project_id` | INTEGER NOT NULL | FK → `projects(id)` ON DELETE CASCADE |
| `filename` | TEXT NOT NULL | |
| `content` | TEXT NOT NULL | Full extracted text |
| `created_at` | TEXT | |

#### `golden_items`
| Column | Type | Constraints |
|--------|------|-------------|
| `id` | INTEGER PK AUTOINCREMENT | |
| `project_id` | INTEGER NOT NULL | FK → `projects(id)` ON DELETE CASCADE |
| `query` | TEXT NOT NULL | |
| `expected_answer` | TEXT NOT NULL | |
| `source_file` | TEXT | |
| `category` | TEXT NOT NULL DEFAULT 'standard' | |
| `created_at` | TEXT | |
| `updated_at` | TEXT | |

#### `runs`
| Column | Type | Constraints |
|--------|------|-------------|
| `id` | INTEGER PK AUTOINCREMENT | |
| `project_id` | INTEGER NOT NULL | FK → `projects(id)` ON DELETE CASCADE |
| `version_id` | INTEGER | FK → `project_versions(id)` ON DELETE SET NULL |
| `name` | TEXT NOT NULL | |
| `status` | TEXT NOT NULL DEFAULT 'pending' | Enum: pending, running, completed, evaluated, cancelled, error |
| `rag_model` | TEXT | |
| `embedding_model` | TEXT | |
| `top_k` | INTEGER | |
| `endpoint` | TEXT NOT NULL | |
| `started_at` | TEXT | |
| `completed_at` | TEXT | |
| `created_at` | TEXT | |

#### `run_results`
| Column | Type | Constraints |
|--------|------|-------------|
| `id` | INTEGER PK AUTOINCREMENT | |
| `run_id` | INTEGER NOT NULL | FK → `runs(id)` ON DELETE CASCADE |
| `golden_item_id` | INTEGER | FK → `golden_items(id)` ON DELETE SET NULL |
| `is_selected` | INTEGER NOT NULL DEFAULT 1 | Boolean flag (0/1) |
| `category` | TEXT NOT NULL DEFAULT 'standard' | |
| `query` | TEXT NOT NULL | Denormalized from golden_items |
| `expected_answer` | TEXT NOT NULL | Denormalized from golden_items |
| `generated_answer` | TEXT | |
| `retrieved_contexts` | TEXT | JSON array string |
| `latency_sec` | REAL | |
| `status` | TEXT NOT NULL DEFAULT 'pending' | pending, success, error |
| `n_retrieved` | INTEGER DEFAULT 0 | |
| `retrieval_scores` | TEXT | JSON array of floats |
| `output_token_count` | INTEGER DEFAULT 0 | Estimated as `len(answer.split())` |

#### `evaluations`
| Column | Type | Constraints |
|--------|------|-------------|
| `id` | INTEGER PK AUTOINCREMENT | |
| `result_id` | INTEGER NOT NULL UNIQUE | FK → `run_results(id)` ON DELETE CASCADE |
| `evaluator_model` | TEXT NOT NULL | |
| `answer_correctness` | INTEGER | 0-100 |
| `context_relevance` | INTEGER | 0-100 |
| `faithfulness` | INTEGER | 0-100 |
| `answer_relevance` | INTEGER | 0-100 |
| `evaluated_at` | TEXT | |

#### `settings`
| Column | Type | Constraints |
|--------|------|-------------|
| `key` | TEXT PRIMARY KEY | |
| `value` | TEXT NOT NULL | |
| `updated_at` | TEXT | |

**Default settings inserted via `INSERT OR IGNORE`:**
- `llm_provider`: `ollama`
- `ollama_base_url`: `http://localhost:11434`
- `ollama_model`: `llama3.2`
- `ollama_embed_model`: `nomic-embed-text`
- `google_api_key`: `""`
- `google_model`: `gemini-2.0-flash`
- `question_gen_model`: `""`
- `evaluator_model`: `""`
- `default_top_k`: `"8"`
- `eval_temperature`: `"0.2"`
- `eval_top_p`: `"0.95"`

#### `question_categories`
| Column | Type | Constraints |
|--------|------|-------------|
| `name` | TEXT PRIMARY KEY | |
| `description` | TEXT NOT NULL | |
| `prompt_template` | TEXT NOT NULL | |
| `is_builtin` | INTEGER DEFAULT 0 | |

**Built-in categories:** `standard`, `edge_case`, `adversarial`, `factual`.

#### `async_jobs`
| Column | Type | Constraints |
|--------|------|-------------|
| `id` | INTEGER PK AUTOINCREMENT | |
| `job_key` | TEXT UNIQUE NOT NULL | Format: `{prefix}_{uuid4.hex[:12]}` |
| `job_type` | TEXT NOT NULL | `question_gen`, `run_execution`, `evaluation` |
| `project_id` | INTEGER | FK → `projects(id)` ON DELETE CASCADE |
| `run_id` | INTEGER | FK → `runs(id)` ON DELETE CASCADE |
| `status` | TEXT NOT NULL DEFAULT 'pending' | pending, running, done, error, cancelled |
| `progress` | INTEGER DEFAULT 0 | Done count |
| `total` | INTEGER DEFAULT 0 | |
| `current_item` | TEXT | Current query/filename |
| `result_data` | TEXT | JSON string (e.g., `{"added": 5}`) |
| `error_msg` | TEXT | Truncated to 500 chars |
| `cancel_requested` | INTEGER DEFAULT 0 | Boolean flag |
| `created_at` | TEXT | |
| `updated_at` | TEXT | |

**Indices:** `idx_async_jobs_key`, `idx_async_jobs_project`, `idx_async_jobs_run`.

### 3.3 Migrations
Additive migrations are applied post-init in `_run_post_init_migrations()`:
- Detects if `run_results.is_selected` exists via `PRAGMA table_info(run_results)`; if absent, adds it with `DEFAULT 1`.

---

## 4. Backend Services

### 4.1 Job Manager (`app/services/job_manager.py`)

Centralized state machine for background tasks. Replaces in-memory dictionaries.

**Key functions:**
- `generate_job_key(prefix)` → `{prefix[:3]}_{uuid4.hex[:12]}`
- `create_job(job_type, project_id, run_id=None)` → inserts `pending` row, returns key.
- `update_job_progress(job_key, done, total, current_item="")` → sets `status='running'`.
- `set_job_done(job_key, result_data)` → serializes result_data to JSON.
- `set_job_error(job_key, error_msg)` → truncates to 500 chars.
- `request_cancel(job_key)` → sets `cancel_requested=1`; returns `rowcount > 0`.
- `is_cancel_requested(job_key)` → polls flag.
- `set_job_cancelled(job_key)` → final state.
- `get_run_jobs(run_id, job_type=None)` → ordered `DESC` by `created_at`.
- `cleanup_old_jobs(max_age_hours=24)` → deletes `done|error|cancelled` older than threshold.

**Concurrency model:** Each background operation spawns a `threading.Thread(daemon=True)`. The main thread and worker threads coordinate exclusively through the SQLite `async_jobs` table. Cancellation is cooperative: workers poll `is_cancel_requested()` between iterations.

### 4.2 Question Generation (`app/services/question_gen.py`)

Generates synthetic QA pairs from document text using an LLM.

**Algorithm:**
1. **Truncation:** If document > 3000 words, keeps first 3000 words.
2. **Deduplication prompt injection:** If `existing_queries` provided, appends a "do not repeat" block to the prompt.
3. **LLM call:** Uses `get_llm_client(settings, role="question_gen")` with `temperature=0.7`.
4. **Extraction:** `_extract_json_array()` strips markdown fences, regex-searches for first `[...]` block, parses via `json.loads`.
5. **Validation:** Filters for dicts containing non-empty `query` and `expected_answer`. Falls back to `category` from LLM output, defaulting to `"standard"`.

**Prompt template (`_GENERATION_PROMPT`):**
- Italian-language system prompt.
- Injects `source_file`, `n`, `text`, `category_prompt`, `category_name`, `existing_queries_text`.
- Requires JSON array output with objects: `{query, expected_answer, category}`.

**Error behavior:** Raises `RuntimeError` on LLM failure; raises `ValueError` if zero valid questions extracted.

### 4.3 Runner (`app/services/runner.py`)

Executes pending `run_results` rows against a RAG endpoint asynchronously.

**Endpoint protocol (fallback chain):**
1. **OpenAI-compatible:** `POST {endpoint}/v1/chat/completions` with payload:
   ```json
   {"model": "rag", "messages": [{"role": "user", "content": query}], "stream": false}
   ```
   Extracts `choices[0].message.content` and contexts from `data.get("contexts")` / `choices[0].message.contexts`.
2. **Custom API:** `POST {endpoint}/api/chat` with payload `{"message": query}`.
   Extracts `response` or `message` field; contexts from `contexts` or `retrieved_contexts`.

**Retrieval score parsing (`_parse_retrieval_scores`):**
- Searches each context string for `"Score:"` substring, splits on `")"`, casts to float.
- Stores as JSON array in `run_results.retrieval_scores`.

**Token estimation:** `output_token_count = len(answer.split())` (word count proxy).

**Progress callback contract:** `progress_callback(done, total, query, status)` → returns `False` to cancel. Runner checks this return value after each DB write.

**Run state transitions:**
- `pending` → `running` (on start)
- `running` → `completed` (on finish)
- `running` → `cancelled` (if callback returns False)

**Resumability:** Only rows with `status='pending'` are fetched at startup, making execution inherently resumable.

### 4.4 Evaluator (`app/services/evaluator.py`)

LLM-as-judge scoring on 4 dimensions (0-100 integer scale).

**Metrics:**
- `answer_correctness`: factual alignment with expected answer.
- `context_relevance`: utility of retrieved contexts.
- `faithfulness`: grounding in contexts (anti-hallucination).
- `answer_relevance`: directness to user query.

**Prompt (`_EVAL_PROMPT`):**
- Injects `query`, `expected_answer`, `generated_answer`, `contexts` (joined with newlines).
- Demands JSON object with exactly the 4 keys.

**JSON extraction (`_extract_json`):**
- Strips markdown fences.
- Regex: `\{[^{}]*(?:\{[^{}]*\}[^{}]*)*\}` (nested-brace tolerant).
- Returns first valid dict.

**Scoring clamping:** `max(0, min(100, int(parsed.get(..., 0))))`.

**Execution flow (`evaluate_run`):**
1. Queries `run_results` LEFT JOIN `evaluations` for un-evaluated, selected, successful rows.
2. Resolves evaluator model: `settings.evaluator_model` → fallback to provider default.
3. Iterates rows; for each:
   - Calls `_evaluate_single()`.
   - `INSERT OR REPLACE INTO evaluations (...)`.
   - Invokes `progress_callback(done, total, query)`; aborts if returns `False`.
   - If provider is `google`, sleeps 0.5s to avoid rate limits.

### 4.5 Benchmark Report (`app/services/benchmark_report.py`)

Standalone HTML report generator. Can be executed as CLI script or imported as module.

**CLI interface:**
- `--folder PATH`: scan for `*_evaluated.json`.
- `--filelist TXT`: line-delimited paths.
- Default: auto-discover in CWD.

**Data enrichment (`enrich_run`):**
- Computes `tokens_per_sec = output_token_count / latency_sec`.
- Computes `avg_retrieval_score = mean(retrieval_scores)`.
- Computes `avg_quality = mean([answer_correctness, context_relevance, faithfulness, answer_relevance])`.

**Aggregation (`aggregate_run`):**
- `success_rate = successful / total * 100`
- `total_tokens_per_sec = total_tokens / total_latency`
- Per-metric averages across successful results.

**HTML output structure:**
1. **Run Configuration Cards:** Color-coded top border (`c0`–`c7` CSS vars); shows model, embedding, evaluator, top-k, HW info, timestamp.
2. **Aggregate Metrics Table:** Bold highlights best value per column. Columns: 4 quality metrics + avg_quality, avg_latency (↓), avg_tok/s (↑), avg_output_tokens, avg_retrieval_score, avg_n_retrieved.
3. **Quality Analysis (tabs):**
   - Radar chart (4 metrics per run).
   - Bar chart (grouped by metric).
   - Line chart (per-question avg quality).
   - Bar by category (conditional, if >1 category present).
4. **Performance (grid):**
   - Scatter: latency vs quality per question.
   - Line: tokens/s per question.
   - Bar: avg latency per run.
   - Bar: avg tok/s per run.
5. **Per-Question Detail Table:** Sticky header; color badges (green ≥80, yellow ≥50, red <50); shows quality + latency + tps per run.

**Chart.js integration:**
- Embedded CDN `<script src="https://cdnjs.cloudflare.com/ajax/libs/Chart.js/4.4.1/chart.umd.min.js">`.
- Palette: 8-color hex array mapped to CSS variables.
- Export PNG: creates temporary canvas with white background, draws original canvas, triggers download.

**Module usage (`compare.py`):**
- Receives list of run dicts (from `export_run_json`).
- Requires `_source_file` key for `run_label()` fallback.
- Calls `build_html(runs)` which internally runs `enrich_run()` and `aggregate_run()`.

---

## 5. API Layer (`app/routes/`)

### 5.1 Dataset Routes (`app/routes/dataset.py`)

Blueprint prefix: `/api/projects/<int:project_id>/dataset`

| Method | Route | Description |
|--------|-------|-------------|
| GET | `/` | List golden_items for project |
| POST | `/` | Create golden item (query + expected_answer required) |
| PUT | `/items/<int:item_id>` | Update item |
| DELETE | `/items/<int:item_id>` | Delete item |
| GET | `/documents` | List uploaded documents (id, filename, created_at) |
| POST | `/documents` | Multipart file upload; validates extension via `SUPPORTED_EXTENSIONS` (from `doc_parser`); parses content via `parse_document()` |
| DELETE | `/documents/<int:doc_id>` | Remove document |
| POST | `/generate` | Start async question generation job |
| POST | `/generate/cancel/<path:job_key>` | Request cancellation |
| GET | `/generate/status/<path:job_key>` | Poll job status; returns `{status, added, error}` |
| GET | `/export` | Export full golden dataset as JSON |

**Generation endpoint details:**
- Creates `async_jobs` row via `create_job('question_gen', project_id)`.
- Fetches category prompt template from `question_categories`.
- If `doc_id` provided, targets single document; otherwise iterates all project documents.
- Spawns daemon thread executing `_run()`:
  - Checks `is_cancel_requested()` per document.
  - Calls `generate_questions_from_document()` with deduplication list.
  - Inserts valid items into `golden_items`.
  - Updates progress per document.
  - Finalizes with `set_job_done` or `set_job_error`.

### 5.2 Runs Routes (`app/routes/runs.py`)

Blueprint prefix: `/api/projects/<int:project_id>/runs`

| Method | Route | Description |
|--------|-------|-------------|
| GET | `/` | List runs with aggregated counts (total_items, success_count, error_count, pending_count, evaluated_count) |
| POST | `/` | Create run; pre-populates `run_results` from current `golden_items` |
| POST | `/<int:run_id>/execute` | Start run execution job |
| POST | `/<int:run_id>/execute/cancel` | Cancel active execution |
| POST | `/<int:run_id>/evaluate` | Start evaluation job |
| POST | `/<int:run_id>/evaluate/cancel` | Cancel active evaluation |
| GET | `/<int:run_id>/progress` | Unified progress for run + eval jobs |
| GET | `/<int:run_id>` | Full run detail with results and joined evaluations |
| PUT | `/<int:run_id>/selection` | Bulk update `is_selected` (all or by result_ids) |
| POST | `/<int:run_id>/selection/select-unprocessed` | Set `is_selected=1` where status='pending' |
| POST | `/<int:run_id>/questions/sync` | Sync run_results with current golden_items; optional orphan removal |
| GET | `/<int:run_id>/summary` | Aggregated stats (success/error/pending counts, avg latency, avg eval metrics) |
| DELETE | `/<int:run_id>` | Delete run |
| GET | `/<int:run_id>/results/export` | Export run JSON (evaluations optional based on `include_evaluations` param inferred elsewhere) |

**Execution modes (`/execute`):**
- `resume` (default): executes only pending rows.
- `overwrite`: deletes evaluations, resets all results to pending, clears answers.
- `append`: inserts missing golden_items into run_results, preserves existing.

**Evaluation modes (`/evaluate`):**
- `resume`: evaluates only unevaluated successful selected results.
- `overwrite`: deletes existing evaluations for selected successful results, then re-evaluates all.

**Progress endpoint format:**
```json
{
  "run": {"total": 10, "done": 5, "current_query": "...", "status": "running", "error": null},
  "eval": {"total": 10, "done": 3, "current_query": "...", "status": "running", "error": null}
}
```

### 5.3 Compare Routes (`app/routes/compare.py`)

Blueprint prefix: `/api/projects/<int:pid>/compare`

| Method | Route | Description |
|--------|-------|-------------|
| GET | `/runs` | List runs with `status IN ('evaluated', 'completed')` and `eval_count > 0` |
| POST | `/report` | Generate comparative HTML report |

**Report generation:**
- Body: `{"run_ids": [1, 2, 3]}` (minimum 2).
- For each `run_id`, calls `export_run_json(rid, include_evaluations=True)`.
- Injects `_source_file = f"run_{rid}.json"` into each dict (required by `run_label()`).
- Calls `build_html(runs_data)` from `benchmark_report.py`.
- Returns `Response(html_content, mimetype='text/html')`.

---

## 6. Frontend Architecture (`app/static/js/views/`)

### 6.1 Common Patterns
- **No build step:** Pure ES6 modules loaded via `<script>` tags (implied by project structure).
- **API abstraction:** Global `API` object (not shown in snapshot) exposes async methods: `listDocs`, `uploadDoc`, `generateQs`, `genStatus`, `listRuns`, `getRun`, `createRun`, `executeRun`, etc.
- **Polling utility:** `poll(fn, interval)` returns a handle with `.stop()` method.
- **Modal system:** `openModal(html)`, `closeModal()` for overlays.
- **Utilities:** `esc()` for HTML escaping, `downloadJson()`, `toast()`.

### 6.2 Dataset View (`dataset.js`)

**State:**
- `_currentPid`: active project id.
- `_genPollHandle`: handle to generation poller.
- `_categories`: cached category list.

**Key flows:**
- **Upload:** Hidden file input triggers `uploadDocument()` → FormData POST → refresh doc list.
- **Generation UI:** Doc selector (optional single doc), category selector (with description), N questions input.
- **Generation polling:** 1500ms interval, max 120 attempts (~3 min). Status transitions: `done`, `error`, `unknown`, timeout.
- **Golden Dataset Table:** Columns: Query, Expected Answer, Source, Category. Inline Edit/Delete.
- **Category Management Modal:** CRUD for custom categories; built-ins marked with badge and protected from delete.

### 6.3 Runs View (`runs.js`)

**State per run:**
- `_runViewState`: `Map<run_id, {filter, sort, results, hasEvals}>`.
- `_runPollHandle`: single global poller (only one run polls at a time).

**Selection & filtering logic:**
- `_isSelectedResult(r)`: `Number(r.is_selected || 0) === 1`.
- `_isProcessedResult(r)`: `r.status !== "pending"`.
- `_getSelectedEvalState(results)`: computes `selectedAnswered`, `evaluatedAnswered`, `unevaluatedAnswered`, `hasMixedEvalSelection`.

**Filter/sort options:**
- Filter: `all`, `processed`, `unprocessed`.
- Sort: `default`, `processed_first`, `unprocessed_first`.

**Action modals (context-aware):**
- **Ask:** If run has existing results, prompts Resume / Process Unprocessed / Overwrite.
- **Evaluate:** If mixed eval state, prompts whether to overwrite existing evaluations. If all selected already evaluated, prompts Resume / Overwrite.

**Progress UI:**
- Two independent progress bars per run: `#progress-run-${rid}` and `#progress-eval-${rid}`.
- Shows current query (truncated), fraction, percentage bar, and Stop button.
- Auto-refreshes run list and opens detail on completion.

**Result detail expansion:**
- Toggleable row (`#detail-${resultId}`) showing Expected vs Generated answer, retrieved context count, evaluation bars (Correctness, Ctx Relevance, Faithfulness, Ans Relevance) with color-coded thresholds (≤40 red, ≤75 yellow, >75 green).

**Question sync:**
- `refreshRunQuestions()` calls `/questions/sync` with `remove_orphans=false`.
- If orphans detected, modal offers: "Delete from run" (re-sync with `remove_orphans=true`) or "Keep only in run" (close modal, keep orphans).

### 6.4 Compare View (`compare.js`)

**Flow:**
1. Fetches comparable runs via `/compare/runs`.
2. Renders checkbox list; enables "Genera Report" only when ≥2 selected.
3. On click: POST `/compare/report` with `run_ids`.
4. On success: creates sandboxed iframe (`sandbox="allow-scripts allow-same-origin"`) and writes HTML directly via `iframe.contentDocument.write(html)`.
5. Auto-resize: listens to `load` event, then `setTimeout(..., 600)` to read `scrollHeight` and set iframe height.

---

## 7. Data Flows

### 7.1 Document Ingestion
```
[User uploads file] 
  → POST /dataset/documents 
    → doc_parser.parse_document(filename, raw_bytes) 
      → INSERT INTO documents 
        → UI refresh
```

### 7.2 Question Generation
```
[User clicks Generate]
  → POST /dataset/generate {doc_id?, n_questions, category_name}
    → create_job('question_gen', pid)
      → Thread.start(_run)
        → For each doc:
          → question_gen.generate_questions_from_document()
            → LLM client generate()
              → INSERT INTO golden_items
        → set_job_done / set_job_error
  ← Response: {job_key}
[Client polls /generate/status/{job_key} every 1.5s]
```

### 7.3 Run Execution
```
[User creates run]
  → POST /runs {name, endpoint?, rag_model?, ...}
    → INSERT INTO runs
    → For each golden_item: INSERT INTO run_results (pending)
[User clicks Ask]
  → POST /runs/{rid}/execute {mode}
    → create_job('run_execution', pid, rid)
      → Thread.start(_run)
        → asyncio.run(run_tests_for_run())
          → For each pending result:
            → _query_rag(endpoint, query)
              → httpx POST /v1/chat/completions OR /api/chat
            → UPDATE run_results SET generated_answer=..., status=...
            → update_job_progress()
            → Check cancel flag
        → set_job_done / set_job_error
```

### 7.4 Evaluation
```
[User clicks Evaluate]
  → POST /runs/{rid}/evaluate {mode}
    → create_job('evaluation', pid, rid)
      → Thread.start(_run)
        → evaluate_run()
          → For each unevaluated success:
            → _evaluate_single() via LLM-as-judge
            → INSERT OR REPLACE INTO evaluations
            → update_job_progress()
        → set_job_done
```

### 7.5 Comparison Reporting
```
[User selects 2+ runs]
  → POST /compare/report {run_ids}
    → For each rid: export_run_json(rid, include_evaluations=True)
      → JOIN runs + run_results + evaluations
    → benchmark_report.build_html(runs_data)
      → enrich_run() + aggregate_run()
      → Template HTML with embedded Chart.js
    → Response: text/html
  → Client renders in iframe
```

---

## 8. Configuration & External Dependencies

### 8.1 LLM Client (`app/services/llm_client.py` — inferred)
The codebase imports `get_llm_client` from `.llm_client`. Based on usage:
- Accepts `settings` dict and optional `role` (`"question_gen"`, `"evaluator"`).
- Supports providers: `ollama` (local HTTP), `google` (Gemini API).
- Method: `client.generate(prompt, temperature=...) → str`.

### 8.2 Document Parser (`app/services/doc_parser.py` — inferred)
- `SUPPORTED_EXTENSIONS`: likely `.md`, `.txt`, `.pdf` (matches frontend `accept` attribute).
- `parse_document(filename, raw_bytes) → str`: extracts plain text.

### 8.3 Exporter (`app/services/exporter.py` — inferred)
- `export_run_json(run_id, include_evaluations=False) → dict`: constructs the JSON structure consumed by `benchmark_report.py` and frontend export buttons.
- `export_golden_dataset_json(project_id) → dict`: exports all golden items.

---

## 9. Notable Implementation Details

### 9.1 SQLite Concurrency Strategy
- **WAL mode** allows the main Flask thread to serve progress-polling requests while a background worker thread writes results.
- **No connection pooling:** Each function call opens/closes its own connection via `get_db()`. Given single-process deployment and WAL, this is sufficient.
- **Thread safety:** SQLite serialized mode is default in Python; combined with WAL, concurrent reads during writes are safe.

### 9.2 Cancellation Semantics
- Cancellation is **cooperative**, not preemptive.
- Workers check `is_cancel_requested()` between items (document or result).
- Upon detecting cancel, worker calls `set_job_cancelled()` and exits cleanly.
- No rollback of partially completed work; partial results remain in DB.

### 9.3 Resumability
- Run execution resumes automatically because `run_tests_for_run()` selects only `status='pending'` rows.
- Evaluation resumes because it selects successful results lacking an `evaluations` row.
- Overwrite modes explicitly reset state to enable full re-runs.

### 9.4 Token Count Approximation
- `output_token_count` is estimated as `len(answer.split())`, i.e., whitespace-separated words. This is a rough proxy, not a true tokenizer count.

### 9.5 JSON Serialization in SQLite
- Arrays (`retrieved_contexts`, `retrieval_scores`) are stored as JSON text strings via `json.dumps(..., ensure_ascii=False)`.
- Frontend and backend both implement `_parse_json_field()` helpers to deserialize.

### 9.6 Category Propagation
- `golden_items.category` is copied into `run_results.category` at run creation time.
- This denormalization allows per-category analysis in reports even if the golden item is later deleted.

### 9.7 HTML Report Self-Containment
- The benchmark report is a single `.html` file with no external dependencies except Chart.js CDN.
- CSS uses Google Fonts (DM Serif Display, DM Mono, Lato).
- Export PNG functionality works by creating an off-screen canvas with a white fillRect before drawing the chart canvas.

---

## 10. Extension Points

| Component | Extension Mechanism |
|-----------|---------------------|
| **New LLM provider** | Extend `llm_client.py` and add settings keys in `database.py` schema defaults. |
| **New file type** | Extend `doc_parser.SUPPORTED_EXTENSIONS` and `parse_document()`. |
| **New evaluation metric** | Add column to `evaluations`; update `_EVAL_PROMPT`, `benchmark_report.py` aggregations, and `runs.js` summary metrics. |
| **New question category** | Insert into `question_categories` (UI supports custom categories). |
| **New report chart** | Add canvas element in `benchmark_report.py` HTML template and corresponding Chart.js initialization block. |

---

*End of Technical Reference.*