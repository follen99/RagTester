# Graph Report - .  (2026-08-11)

## Corpus Check
- 59 files · ~203,171 words
- Verdict: corpus is large enough that graph structure adds value.

## Summary
- 1126 nodes · 2349 edges · 50 communities (49 shown, 1 thin omitted)
- Extraction: 99% EXTRACTED · 1% INFERRED · 0% AMBIGUOUS · INFERRED: 23 edges (avg confidence: 0.6)
- Token cost: 218,581 input · 0 output

## Community Hubs (Navigation)
- Runs Frontend View
- Evaluation Versions Backend
- Judges Campaign Frontend
- Run Comparison Export
- Judge Agreement Statistics
- Settings Frontend View
- Judges Campaign Backend
- Runs API Routes
- Projects CRUD Backend
- Golden Dataset Backend
- RAG Runner Execution
- Judge Statistics Modeling
- LLM Rate Limiter
- Judge Reliability Methodology
- Dataset Frontend View
- Three-Tier Architecture Diagram
- LLM Client Abstraction
- LLM Providers Backend
- Run Export Service
- Judges Frontend View
- LLM-as-Judge Evaluator
- App Shell & Conventions
- Rate Limits Backend
- Terminal Log Viewer
- Compare Frontend View
- Document Parsing Service
- Ollama/OpenAI Client Probing
- Campaign Analysis Script
- SQLite Schema & Migrations
- App Factory & Settings Seed
- Campaign Export Routes
- Log Buffer Backend
- Model Identity Normalization
- UI Modal/Toast Helpers
- Campaign #2 Results Data
- Gemini/Ollama Generation Calls
- SPA Project Navigation
- Gemini Client Construction
- Campaign Run Priority API
- Projects Frontend View
- Judge Pair Agreement API
- Substrate Extension Logic
- Prompt Context-Window Fitting
- Multi-Judge Migration Verifier
- Log Ring Buffer Handler
- Judge Model Prefix Fix Script
- Campaign Deletion Route
- Endpoint Reachability Test
- Judge Stats Verifier Script

## God Nodes (most connected - your core abstractions)
1. `get_db()` - 153 edges
2. `RagTester — inventario delle feature` - 52 edges
3. `CLAUDE.md — Project Guidance` - 33 edges
4. `openRunDetail()` - 26 edges
5. `Campagna giudici — guida operativa (cap. 8 briefing)` - 22 edges
6. `refreshRunsList()` - 19 edges
7. `README.md — RAG Tester Setup Guide` - 19 edges
8. `RAG-Tester Digest confronto fra giudici (Campagna #2)` - 19 edges
9. `_getRunViewState()` - 17 edges
10. `evaluate_run()` - 16 edges

## Surprising Connections (you probably didn't know these)
- `RagTester — inventario delle feature` --semantically_similar_to--> `CLAUDE.md — Project Guidance`  [INFERRED] [semantically similar]
  doc/rag-tester-features.md → CLAUDE.md
- `DeepBase CLI help output` --references--> `RagTester (RAG benchmarking artifact & method)`  [AMBIGUOUS]
  deepbase.txt → CLAUDE.md
- `RagTester — inventario delle feature` --references--> `Async job pattern (state in async_jobs table, not in-process dict)`  [EXTRACTED]
  doc/rag-tester-features.md → CLAUDE.md
- `RagTester — inventario delle feature` --references--> `Context-window fitting for Ollama prompts (_fit_prompt, truncate contexts first)`  [EXTRACTED]
  doc/rag-tester-features.md → CLAUDE.md
- `RagTester — inventario delle feature` --references--> `Token/request rate limiting (generate_with_limits, tpm/rpm/rpd)`  [EXTRACTED]
  doc/rag-tester-features.md → CLAUDE.md

## Import Cycles
- None detected.

## Hyperedges (group relationships)
- **Campagna #2 — 8-judge panel evaluating 7 RAG configurations** — concept_campaign_2, judge_gemini_3_1_flash_lite_preview, judge_gemma_4_31b_it, judge_llama3_2_1b, judge_llama3_2_3b, judge_phi3_5_3_8b, judge_qwen3_5_0_8b_q8_0, judge_qwen3_5_4b_q4_k_m, judge_tripolskypetr_gemma4_uncensored_aggressive [EXTRACTED 1.00]
- **L1-L4 hierarchical evidence framework for judge substitutability** — concept_l1_reliability, concept_l2_noise_floor, concept_l3_agreement, concept_l4_invariance, doc_judges_analysis [EXTRACTED 1.00]
- **RagTester's seven design principles worth citing as contributions (§10)** — concept_substrate_freezing, concept_versioned_evaluations, concept_missing_judgment_sentinel, concept_single_client_construction_point, concept_fail_fast, concept_counts_from_data, concept_measurement_condition_logging [EXTRACTED 1.00]
- **Monolithic Three-Tier Architecture Flow** — doc_architettura_presentation_tier, doc_architettura_logic_tier, doc_architettura_data_tier [EXTRACTED 1.00]
- **Routes (Blueprints) group** — doc_architettura_routes_dataset, doc_architettura_routes_projects, doc_architettura_routes_runs, doc_architettura_routes_settings [INFERRED 0.85]
- **Services (Business Logic) group** — doc_architettura_doc_parser_py, doc_architettura_llm_client_py, doc_architettura_question_gen_py, doc_architettura_runner_py [INFERRED 0.85]

## Communities (50 total, 1 thin omitted)

### Community 0 - "Runs Frontend View"
Cohesion: 0.05
Nodes (85): cancelJob(), _checkBootHealth(), _chipHtml(), clearResultEvaluation(), clearResultGeneratedAnswer(), _computeSummaryFromResults(), confirmDeleteEvalVersion(), confirmNewJudgeEvaluation() (+77 more)

### Community 1 - "Evaluation Versions Backend"
Cohesion: 0.05
Nodes (64): create_version(), get_version(), Connection, Fase 3 — gestione delle versioni di valutazione (evaluation_versions). Una run…, Consuntivo del job persistito sulla riga: sopravvive al riavvio del processo., Crea una nuova evaluation_versions in stato 'pending'. Non viene mai marcata…, update_version_stats(), Mark job as completed. (+56 more)

### Community 2 - "Judges Campaign Frontend"
Cohesion: 0.06
Nodes (56): _addJudgeCollapsedGroups, _addJudgeSpecs, _affinityChip(), _bumpRunPriority(), _campaignCollapsedGroups, _campaignState, _campaignStatusBadge(), confirmAddJudges() (+48 more)

### Community 3 - "Run Comparison Export"
Cohesion: 0.06
Nodes (59): export_aggregate_csv(), export_ai_digest(), export_compare_data(), export_metrics(), export_single_run_metrics(), generate_report(), list_comparable_runs(), _parse_version_map() (+51 more)

### Community 4 - "Judge Agreement Statistics"
Cohesion: 0.08
Nodes (50): _fmt(), Formatta un numero per la tabella markdown, '—' se assente., aggregate_reliability(), _build_judges(), campaign_eligible_by_run(), _clean(), compute_agreement(), compute_self_consistency() (+42 more)

### Community 5 - "Settings Frontend View"
Cohesion: 0.07
Nodes (43): _addPfApiKey(), addRatePreset(), checkOllamaStatus(), confirmAddModelAlias(), deleteModelAliasConfirm(), deleteProviderConfirm(), editRatePreset(), _formatRateLimits() (+35 more)

### Community 6 - "Judges Campaign Backend"
Cohesion: 0.07
Nodes (49): campaign_add_judges(), campaign_bootstrap(), campaign_deletion_preview(), campaign_judges_preflight(), campaign_noise_floor(), campaign_preflight(), campaign_repetition_diagnostics(), campaign_repetition_plan() (+41 more)

### Community 7 - "Runs API Routes"
Cohesion: 0.08
Nodes (40): cancel_evaluate(), cancel_run(), clear_evaluation(), clear_generated_answer(), create_run(), delete_result(), delete_run(), delete_run_evaluation_version() (+32 more)

### Community 8 - "Projects CRUD Backend"
Cohesion: 0.10
Nodes (35): get_db(), delete_document(), delete_item(), delete, put, update_item(), add_version(), create_project() (+27 more)

### Community 9 - "Golden Dataset Backend"
Cohesion: 0.11
Nodes (31): cancel_generation(), create_item(), export_dataset(), generate_questions(), generation_status(), _get_settings(), import_dataset(), list_documents() (+23 more)

### Community 10 - "RAG Runner Execution"
Cohesion: 0.10
Nodes (30): _check_top_k_honoured(), _decisive_error(), _extract_answer_and_sources(), _extract_contexts_openai(), _get_hardware_info(), _interruptible_sleep(), _is_retryable_error(), _mark_run_complete() (+22 more)

### Community 11 - "Judge Statistics Modeling"
Cohesion: 0.10
Nodes (29): additive_model(), _clean(), clustered_bootstrap_pair(), corrected_ranking(), epsilon_from_noise_floor(), eta_ratio(), _kendall_tau(), krippendorff_alpha_for_campaign() (+21 more)

### Community 12 - "LLM Rate Limiter"
Cohesion: 0.09
Nodes (17): _load_day_usage(), _persist_day_usage(), RateLimiter, Seconds until the next UTC midnight, when a per-day quota really resets., Stato in memoria di un singolo scope (provider, modello, o singola chiave in…, Consumo già persistito per (scope, giorno) — letto una volta per scope per…, Scrittura write-through del consumo odierno: è ciò che rende RPD/TPM resistenti…, Token/request budget PER scope (provider, modello) — Fase 3 introduce N giudici… (+9 more)

### Community 13 - "Judge Reliability Methodology"
Cohesion: 0.10
Nodes (27): Collegio: median-of-6-local-judges synthetic judge (§4.12.1, exploratory), Counts recomputed from the data tables, never from the last call's delta, Design Science Research framing: RagTester as both instantiation and method, η disagreement ratio (inter- vs intra-judge disagreement, eq. 4.1), Fail fast with a readable message (preflight validation before hundreds of calls), L1 — Operational reliability (coverage, φ, second opinions), L2 — Noise floor (test-retest stability, σ_agg, ε margin), L3 — Inter-judge agreement (α, bias, MAE, ρ, η) (+19 more)

### Community 14 - "Dataset Frontend View"
Cohesion: 0.14
Nodes (22): _categories, _chipHtml(), deleteDocument(), deleteItem(), handleDeleteCategory(), _hueForString(), importDatasetJson(), _itemModalHtml() (+14 more)

### Community 15 - "Three-Tier Architecture Diagram"
Cohesion: 0.10
Nodes (26): api.js (Async API Wrapper), Context Manager (Zero-ORM), CSS3, Data Tier (Persistence), Dataset View (tab), RagTester Monolithic Three-Tier Architecture (diagram), doc_parser.py (Document Parsing), evaluations table (evaluation ID, metric, score) (+18 more)

### Community 16 - "LLM Client Abstraction"
Cohesion: 0.12
Nodes (21): _estimate_tokens(), _first_provider_model(), generate_with_limits(), _GenerationCancelled, get_llm_client(), has_capacity_now(), _is_quota_error(), LLM client abstraction. Supports: Ollama (local) and Google Gemini (cloud).… (+13 more)

### Community 17 - "LLM Providers Backend"
Cohesion: 0.14
Nodes (21): _build_probe_client(), create_provider(), delete_provider(), _first_enabled_key(), list_providers(), _mask_key(), _merge_api_keys(), _parse_api_keys() (+13 more)

### Community 18 - "Run Export Service"
Cohesion: 0.13
Nodes (22): export_run(), export_run_multi_judge(), get_run(), get_run_evaluations(), get_run_result(), get_run_summary(), jobs_health_check(), list_runs() (+14 more)

### Community 19 - "Judges Frontend View"
Cohesion: 0.17
Nodes (21): _allJudgedRunIds(), _buildPairsForJudges(), exportJudgeAgreementCsv(), exportJudgeDigestMd(), exportJudgeReliabilityCsv(), exportJudgeScoresCsv(), exportJudgeStabilityCsv(), _exportScope() (+13 more)

### Community 20 - "LLM-as-Judge Evaluator"
Cohesion: 0.17
Nodes (19): _coerce_score(), _contexts_have_text(), evaluate_run(), _evaluate_single(), _extract_context_texts(), _extract_json(), Judgement, _parse_contexts() (+11 more)

### Community 21 - "App Shell & Conventions"
Cohesion: 0.14
Nodes (18): app/static/css/main.css — CSS custom properties/theme, API, app/templates/index.html — SPA Shell, CLAUDE.md — Project Guidance, Async job pattern (state in async_jobs table, not in-process dict), Flask Blueprint pattern (one per resource), Context-window fitting for Ollama prompts (_fit_prompt, truncate contexts first), Export JSON format treated as backward-compatible public API (+10 more)

### Community 22 - "Rate Limits Backend"
Cohesion: 0.15
Nodes (16): _list_judge_usable_scopes(), list_rate_limits(), get, post, put, Rate limits per singolo modello-giudice (Fase 3, multi-giudice): affianca e…, Ogni (provider, modello) selezionabile come giudice (o come generatore del…, reset_rate_limit_usage() (+8 more)

### Community 23 - "Terminal Log Viewer"
Cohesion: 0.27
Nodes (16): _appendEntries(), _applyFilter(), _buildLine(), _clear(), _close(), _init(), _injectStyles(), _mount() (+8 more)

### Community 24 - "Compare Frontend View"
Cohesion: 0.21
Nodes (14): _compareJudges, _currentCompareVersionMap(), _downloadCompareFile(), exportAggregateCsv(), exportAiDigest(), exportCompareData(), generateCompareReport(), _loadCompareJudges() (+6 more)

### Community 25 - "Document Parsing Service"
Cohesion: 0.15
Nodes (14): app/__init__.py — Flask app factory, parse_document(), _parse_pdf(), _parse_text(), Document parser. Currently supports Markdown and plain text. Easy to extend:…, Extract plain text from uploaded document bytes. Dispatches by file extension., PDF support via pypdf (optional dependency)., 4-metric LLM-as-judge evaluation protocol (correctness/context/faithfulness/relevance) (+6 more)

### Community 26 - "Ollama/OpenAI Client Probing"
Cohesion: 0.15
Nodes (7): OllamaClient, OpenAICompatibleClient, Come list_models(), ma solleva invece di inghiottire l'errore — usata dal test…, Solleva se il provider non è raggiungibile; ritorna l'elenco modelli se ok., list_models() è statico (nessuna chiamata di rete): la verifica reale di…, Client generico per endpoint OpenAI-compatible: OpenRouter, Groq, Together,…, Solleva se il provider non è raggiungibile; ritorna l'elenco modelli se ok.

### Community 27 - "Campaign Analysis Script"
Cohesion: 0.26
Nodes (15): build_report(), _fmt(), load_context(), main(), _mean(), _parse_ts(), L'app calcola il modello additivo e la graduatoria su una metrica alla volta;…, Accordo e severità disaggregati per categoria: è dove ci si aspetta che i… (+7 more)

### Community 28 - "SQLite Schema & Migrations"
Cohesion: 0.22
Nodes (13): _guess_provider_kind(), init_db(), _migrate_evaluations_to_multijudge(), _migrate_global_rate_limits_to_scoped(), Connection, SQLite database layer — zero-ORM, just sqlite3 + a thin context manager. All…, Stessa risoluzione di `get_llm_client`/`_build_client` in llm_client.py, ma…, I vecchi `llm_tpm`/`llm_rpm`/`llm_rpd` in `settings` erano un budget unico… (+5 more)

### Community 29 - "App Factory & Settings Seed"
Cohesion: 0.21
Nodes (10): create_app(), Write .env values into the settings table, but ONLY while the DB value is still…, _seed_settings_from_env(), list_golden(), get, cleanup_old_jobs(), Remove completed jobs older than specified hours. Returns count deleted., Call once at app startup to attach the buffer handler. (+2 more)

### Community 30 - "Campaign Export Routes"
Cohesion: 0.19
Nodes (14): _campaign_id_for_project(), export_agreement_csv_route(), export_digest_md_route(), export_reliability_csv_route(), export_scores_csv(), export_stability_csv_route(), _export_suffix(), Estrae e valida campaign_id dal body: deve appartenere a questo progetto. (+6 more)

### Community 31 - "Log Buffer Backend"
Cohesion: 0.24
Nodes (11): last_seq(), list_logs(), get, /api/logs — exposes the in-memory log buffer to the frontend terminal., GET /api/logs/?since=<seq>&limit=<n> Returns log entries with seq > since…, get_last_seq(), get_recent_logs(), LogEntry (+3 more)

### Community 32 - "Model Identity Normalization"
Cohesion: 0.27
Nodes (12): affinity(), delete_alias(), _load_aliases(), normalize(), Connection, Identità dei modelli: normalizza un nome grezzo (rag_model o judge_model, es.…, Come normalize(), ma applica prima un eventuale override manuale registrato in…, 'self' — il giudice è (a meno di quantizzazione) lo stesso modello che ha… (+4 more)

### Community 33 - "UI Modal/Toast Helpers"
Cohesion: 0.18
Nodes (5): esc(), _STATUS_LABELS, statusBadge(), testEndpoint(), toast()

### Community 34 - "Campaign #2 Results Data"
Cohesion: 0.32
Nodes (12): Campagna #2 — 8 giudici × 7 run × 3 ripetizioni, project_id=7, substrato 700 item, Krippendorff's α (interval metric, diagonal excluded), Campagna #2 — disaggregazioni §4.12, RAG-Tester Digest confronto fra giudici (Campagna #2), gemini-3.1-flash-lite-preview (external reference judge, google), gemma-4-31b-it (google), llama3.2:1b (ollama), llama3.2:3b (ollama) (+4 more)

### Community 35 - "Gemini/Ollama Generation Calls"
Cohesion: 0.22
Nodes (7): _coalesce_reasoning(), Event, Alcuni modelli 'thinking' — locali via Ollama o cloud dietro un endpoint…, Generate a response from Ollama. Automatically fits the prompt into the context…, The google-genai SDK call is fully blocking with no cancellation hook, so it's…, POST {base_url}/chat/completions, payload OpenAI-compatible standard.…, _strip_reasoning()

### Community 36 - "SPA Project Navigation"
Cohesion: 0.24
Nodes (4): openProject(), submitAddVersion(), submitEditProject(), TABS

### Community 37 - "Gemini Client Construction"
Cohesion: 0.25
Nodes (7): _build_client(), GeminiClient, get_llm_client_for_version(), Fallisce SUBITO su un identificativo di modello palesemente invalido. Senza…, **Unico punto** di costruzione dei client LLM: lo usano sia il percorso…, Costruisce il client per una `evaluation_versions` specifica: legge provider e…, _validate_model_name()

### Community 38 - "Campaign Run Priority API"
Cohesion: 0.29
Nodes (7): campaign_set_run_enabled(), campaign_set_run_priority(), put, Body: {"name": "..."} — l'unico campo modificabile: il disegno è congelato., Body: {"priority": int} — valori più bassi eseguono prima. Applicabile anche a…, Body: {"enabled": bool} — una run disattivata non viene MAI selezionata da…, rename_campaign_route()

### Community 39 - "Projects Frontend View"
Cohesion: 0.38
Nodes (3): loadProjects(), renderProjectList(), submitNewProject()

### Community 40 - "Judge Pair Agreement API"
Cohesion: 0.33
Nodes (6): agreement(), disagreements(), _parse_pairs(), Body: pairs = [{run_id, version_a, version_b}, ...] — una tripla per run., Body: {"pairs": [{"run_id":.., "version_a":.., "version_b":..}, ...],…, Body: {"pairs": [...], "metric": "avg_quality"|"answer_correctness"|...,…

### Community 41 - "Substrate Extension Logic"
Cohesion: 0.40
Nodes (6): extend_substrate(), Confronto fra la fotografia congelata di una run e ciò che oggi sarebbe…, Calcola cosa farebbe extend_substrate() senza scrivere nulla: quanti item…, Aggiunge al substrato congelato gli item oggi eleggibili e non ancora presenti,…, substrate_preview(), _substrate_rows()

### Community 42 - "Prompt Context-Window Fitting"
Cohesion: 0.33
Nodes (6): _char_budget(), _fit_prompt(), If prompt fits within budget: return (prompt, num_ctx_needed). Otherwise:…, Maximum characters we can put in the prompt (input-only, excl. headroom)., Rough token estimate from character count., _tokens_for_chars()

### Community 43 - "Multi-Judge Migration Verifier"
Cohesion: 0.70
Nodes (4): compute_avg_quality(), _has_column(), main(), Connection

### Community 44 - "Log Ring Buffer Handler"
Cohesion: 0.50
Nodes (3): _BufferHandler, Appends formatted records to the ring buffer., LogRecord

### Community 45 - "Judge Model Prefix Fix Script"
Cohesion: 0.83
Nodes (3): main(), _provider_for(), _strip_prefix()

### Community 46 - "Campaign Deletion Route"
Cohesion: 0.67
Nodes (3): delete_campaign_route(), delete, Query: ?purge_evaluations=1 per cancellare anche le valutazioni prodotte dalla…

### Community 47 - "Endpoint Reachability Test"
Cohesion: 0.67
Nodes (3): route, Testa la raggiungibilità di un endpoint generico (senza protocollo specifico)., test_rag_endpoint()

## Ambiguous Edges - Review These
- `DeepBase CLI help output` → `RagTester (RAG benchmarking artifact & method)`  [AMBIGUOUS]
  deepbase.txt · relation: references
- `Context Manager (Zero-ORM)` → `table labeled "ncws" / column "rewailed" (illegible/garbled text in diagram, likely a rendering artifact - AMBIGUOUS reading, possibly intended as documents or run_results)`  [AMBIGUOUS]
  doc/architettura.png · relation: shares_data_with

## Knowledge Gaps
- **41 isolated node(s):** `API`, `TABS`, `_STATUS_LABELS`, `_compareJudges`, `_categories` (+36 more)
  These have ≤1 connection - possible missing edges or undocumented components.
- **1 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **What is the exact relationship between `DeepBase CLI help output` and `RagTester (RAG benchmarking artifact & method)`?**
  _Edge tagged AMBIGUOUS (relation: references) - confidence is low._
- **What is the exact relationship between `Context Manager (Zero-ORM)` and `table labeled "ncws" / column "rewailed" (illegible/garbled text in diagram, likely a rendering artifact - AMBIGUOUS reading, possibly intended as documents or run_results)`?**
  _Edge tagged AMBIGUOUS (relation: shares_data_with) - confidence is low._
- **Why does `app/templates/index.html — SPA Shell` connect `App Shell & Conventions` to `Runs Frontend View`, `UI Modal/Toast Helpers`, `Judges Campaign Frontend`, `SPA Project Navigation`, `Settings Frontend View`, `Projects Frontend View`, `Dataset Frontend View`, `Judges Frontend View`, `Terminal Log Viewer`, `Compare Frontend View`?**
  _High betweenness centrality (0.404) - this node is a cross-community bridge._
- **Why does `CLAUDE.md — Project Guidance` connect `App Shell & Conventions` to `UI Modal/Toast Helpers`, `Run Comparison Export`, `SPA Project Navigation`, `Runs API Routes`, `Projects CRUD Backend`, `Golden Dataset Backend`, `RAG Runner Execution`, `Judge Reliability Methodology`, `LLM Client Abstraction`, `LLM-as-Judge Evaluator`, `Terminal Log Viewer`, `Document Parsing Service`, `SQLite Schema & Migrations`, `App Factory & Settings Seed`, `Log Buffer Backend`?**
  _High betweenness centrality (0.328) - this node is a cross-community bridge._
- **Why does `get_db()` connect `Projects CRUD Backend` to `Evaluation Versions Backend`, `Run Comparison Export`, `Judge Agreement Statistics`, `Judges Campaign Backend`, `Runs API Routes`, `Golden Dataset Backend`, `RAG Runner Execution`, `LLM Rate Limiter`, `LLM Client Abstraction`, `LLM Providers Backend`, `Run Export Service`, `LLM-as-Judge Evaluator`, `Rate Limits Backend`, `Campaign Analysis Script`, `SQLite Schema & Migrations`, `App Factory & Settings Seed`, `Campaign Export Routes`, `Campaign Run Priority API`, `Judge Pair Agreement API`, `Judge Model Prefix Fix Script`, `Campaign Deletion Route`?**
  _High betweenness centrality (0.259) - this node is a cross-community bridge._
- **What connects `API`, `TABS`, `_STATUS_LABELS` to the rest of the system?**
  _41 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `Runs Frontend View` be split into smaller, more focused modules?**
  _Cohesion score 0.054212454212454214 - nodes in this community are weakly interconnected._