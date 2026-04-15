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

Esempio di json prodotto dopo aver sottoposto le domande al rag:
```json
{
  "run_metadata": {
    "timestamp": "2026-04-14T13:02:19.954252Z",
    "rag_model": "tripolskypetr/gemma4-uncensored-aggressive:latest",
    "embedding_model": "qwen3-embedding:0.6b-q8_0",
    "retriever_config": {
      "top_k": 8
    },
    "evaluator_model": null,
    "hardware_info": {
      "os": "Pop!_OS 22.04 LTS",
      "kernel": "6.17.9-76061709-generic",
      "cpu_model": "AMD Ryzen 7 4800H with Radeon Graphics",
      "cpu_cores": 16,
      "ram_total": "14Gi",
      "gpu_model": "NVIDIA GeForce RTX 2060",
      "gpu_driver": "580.119.02",
      "gpu_vram": "6144 MiB",
      "cuda_version": "13.0"
    }
  },
  "results": [
    {
      "id": 1,
      "category": "standard",
      "query": "Quali sono i colori corretti dei contenitori per la raccolta differenziata secondo l'Ecobolario?",
      "expected_answer": "Giallo per la carta, blu per la plastica, verde per il vetro/lattine, marrone per l'umido organico, grigio per il secco indifferenziato",
      "generated_answer": "I colori corretti dei contenitori per la raccolta differenziata secondo l'Ecobolario sono:\n\n*   **Giallo** per la carta.\n*   **Blu** per la plastica.\n*   **Verde** per il vetro/lattine.\n*   **Marrone** per l'umido organico/grigio per il secco indifferenziato.",
      "retrieved_contexts": [
        "Documento (URL: https://cagliariportaaporta.it/faq, Score: 100.0)"
      ],
      "latency_sec": 4.298381567001343,
      "status": "success",
      "n_retrieved": 1,
      "retrieval_scores": [
        100.0
      ],
      "output_token_count": 36
    },
    ...
```

Esempio di json prodotto dopo aver sottoposto le domande al rag:
```json
{
  "run_metadata": {
    "timestamp": "2026-04-14T13:57:25.660589Z",
    "rag_model": "tripolskypetr/gemma4-uncensored-aggressive:latest",
    "embedding_model": "qwen3-embedding:0.6b-q8_0",
    "retriever_config": {
      "top_k": 8
    },
    "evaluator_model": "models/gemma-4-31b-it",
    "hardware_info": {
      "os": "Pop!_OS 22.04 LTS",
      "kernel": "6.17.9-76061709-generic",
      "cpu_model": "AMD Ryzen 7 4800H with Radeon Graphics",
      "cpu_cores": 16,
      "ram_total": "14Gi",
      "gpu_model": "NVIDIA GeForce RTX 2060",
      "gpu_driver": "580.119.02",
      "gpu_vram": "6144 MiB",
      "cuda_version": "13.0"
    }
  },
  "results": [
    {
      "id": 1,
      "category": "standard",
      "query": "Quali sono i colori corretti dei contenitori per la raccolta differenziata secondo l'Ecobolario?",
      "expected_answer": "Giallo per la carta, blu per la plastica, verde per il vetro/lattine, marrone per l'umido organico, grigio per il secco indifferenziato",
      "generated_answer": "I colori corretti dei contenitori per la raccolta differenziata secondo l'Ecobolario sono:\n\n*   **Giallo** per la carta.\n*   **Blu** per la plastica.\n*   **Verde** per il vetro/lattine.\n*   **Marrone** per l'umido organico/grigio per il secco indifferenziato.",
      "retrieved_contexts": [
        "Documento (URL: https://cagliariportaaporta.it/faq, Score: 100.0)"
      ],
      "latency_sec": 4.298381567001343,
      "status": "success",
      "n_retrieved": 1,
      "retrieval_scores": [
        100.0
      ],
      "output_token_count": 36,
      "evaluation": {
        "model": "models/gemma-4-31b-it",
        "answer_correctness": 100,
        "context_relevance": 100,
        "faithfulness": 100,
        "answer_relevance": 100
      }
    }
  ]
}
```