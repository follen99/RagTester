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