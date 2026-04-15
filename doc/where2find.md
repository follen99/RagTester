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