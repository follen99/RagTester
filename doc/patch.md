# modifiche

## runs.js

### ui
- in "test runs" la colonna "Evaluated" non si aggiorna man mano che gli elementi vengono valutati. la colonna "Avg Score" non mostra mai alcun valore, va fixato.
- deve essere possibile modificare le informazioni di ogni run (nome, modello etc), va aggiunto un tasto per modificare la run affianco al tasto "view" e prima di quello per eliminarla
- vanno rimossi i tasti "ask" e "evaluate", sono presenti all'interno della vista "view" di ogni run.
- scrolling, click, aperture di menu etc è molto lento e scattoso, può essere ottimizzato?

### logica
- durante l'evaluation, se una domanda appena valutata ha score "sospetti" (come ad esempio tutti 1, o tutti zero, etc), eseguire nuovamente la valutazione e utilizzare quindi il secondo valore come quello definitivo. questo perche potrebbe accadere che l'llm ritorna un formato non riconosciuto delle metriche di valutazione.

---

## Export "Digest AI" per valutazioni quantitative (FATTO — 2026-07-24)

Contesto: serviva un modo di esportare le run dalla schermata **Compare** pensato per far
fare valutazioni quantitative a un'AI. Gli export esistenti erano inadatti (dump grezzo enorme)
o poco chiari. Obiettivo: un export compatto, sole metriche numeriche (niente testo di
domande/risposte), pre-aggregato alla granularità che conta per la tesi (**run × categoria**),
incollabile in una chat.

### Cosa è stato aggiunto

**1. Nuovo export "Digest AI" (Markdown)** — `export_ai_digest_md(run_ids)` in
`app/services/exporter.py`. Solo metriche numeriche, 3 livelli:
  - **Livello 1 — Aggregato**: una riga per run con le 10 metriche
    (Correctness, Context Rel., Faithfulness, Answer Rel., Avg Quality, Success %,
    Avg Latency, Avg Tok/s, Avg Tokens, Avg Ret.Score, Avg N Retrieved).
  - **Livello 2 — Per categoria**: tabella `modello × 4 metriche qualità + Avg Quality`
    per ogni categoria (standard/factual/reformulation/multi_hop/negation). È il pezzo che
    nessun export produceva ed è il cuore analitico del Cap. 8.
  - **Livello 3 — Distribuzione inter-domanda**: media/mediana/std/min/max per ogni metrica
    di qualità (varianza tra le domande → robustezza; unica varianza disponibile, single-run).
  - Verificato sui dati reali: i numeri combaciano col Cap. 8 (gemma 97.8, qwen4b 94.9,
    qwen0.8 71.3).
  - Endpoint: `POST /api/projects/<pid>/compare/export-ai-digest` (`compare.py`).
  - Bottone UI: **Digest AI (.md)** in `compare.js`.

**2. Fix del sentinella `-1` (valutazione fallita) — escluso OVUNQUE come valore mancante.**
Decisione presa con l'utente: il `-1` (giudice fallito, vedi `evaluator.py` `_scores_suspicious`)
non è un punteggio su scala 0–100 ma un dato mancante; includerlo nelle medie/min/std le falsa.
Ora è escluso in **tutti** gli export aggregati, uniformati tra loro:
  - `exporter.py`: nuovo helper `_clean_score()` (None se `< 0`). Applicato in
    `export_ai_digest_md` (sanitizza alla sorgente in `_load_run_digest_rows`),
    `export_run_metrics` (SQL `AVG(CASE WHEN col >= 0 …)` + per-query), 
    `export_aggregate_metrics_csv` (SQL CASE WHEN), `export_per_question_csv` (cella vuota + quality).
  - `benchmark_report.py`: sanitizzazione in `enrich_run()` (muta `evaluation` in place → copre
    aggregati Python, dati per-domanda embeddati e ri-aggregazione lato JS in un colpo solo).
  - **Eccezione voluta**: `export_run_json()` (bottone "Dati grezzi .json") mantiene il `-1`
    grezzo, perché è API pubblica retrocompatibile con gli script legacy (vedi CLAUDE.md).
  - Il digest mostra un banner ⚠️ + colonna «Eval invalide» per trasparenza.
  - Impatto reale: nel DB solo 2 run recenti hanno `-1` (phi3.5 run 45: 2, llama3.2:3b run 44: 1);
    le 6 run della prima campagna (Cap. 8) ne hanno ZERO → i numeri già pubblicati NON cambiano.
    Es. verificato: phi3.5 correctness 86.0→87.81 coerente su digest/CSV/report; gemma 96.75 invariata.

**3. Chiarezza UI schermata Compare** (`compare.js` + `.compare-group-title` in `main.css`).
Bottoni riorganizzati in due gruppi con etichette sullo *scopo*:
  - **Report visuale**: Genera Report · Scarica PDF · Scarica HTML
  - **Export dati**: Digest AI (.md) [analisi AI] · Metriche (.csv) [foglio calcolo/pandas] ·
    Dati grezzi (.json) [dump completo per script]
  - Rimosso il vecchio bottone "Export Metrics (JSON/CSV)" che sceglieva il formato con un
    `confirm()` (UX scadente). La funzione `exportCompareMetrics` è stata sostituita da
    `exportAiDigest`/`exportAggregateCsv` (+ helper `_downloadCompareFile`).
  - Collegato `export_aggregate_metrics_csv` (le 10 metriche complete) al bottone CSV: prima
    era **codice morto** (definita in exporter.py ma mai esposta da nessuna route).
  - Nuovo endpoint CSV: `POST /api/projects/<pid>/compare/export-aggregate-csv`.

### Note / da decidere
- Gli endpoint backend `/compare/export-metrics` e `/compare/export-single-metrics/<run_id>`
  NON sono più usati dal frontend (orfani ma innocui). Lasciati per non rompere eventuali
  chiamate esterne. **Da decidere con l'utente se rimuoverli** per pulizia.
- Anche `export_per_question_csv` resta definita in exporter.py ma non è esposta da nessuna
  route (era già così prima; il fix `-1` è stato comunque applicato per coerenza).

### File toccati
- `app/services/exporter.py` (nuova `export_ai_digest_md` + helper `_clean_score`, fix `-1`)
- `app/services/benchmark_report.py` (fix `-1` in `enrich_run`)
- `app/routes/compare.py` (endpoint `export-ai-digest`, `export-aggregate-csv`)
- `app/static/js/views/compare.js` (riorganizzazione bottoni, nuove funzioni export)
- `app/static/css/main.css` (`.compare-group-title`)