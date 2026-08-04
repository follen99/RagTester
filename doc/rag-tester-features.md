# RagTester — inventario delle feature

Traccia delle funzionalità di RagTester in vista della stesura della tesi
(cap. `cap:ragtester` per l'artefatto, cap. `cap:risultati_sperimentali` per i
risultati che ne derivano).

**Stato del documento:** prima stesura. Copre le aree su cui ho lavorato
direttamente e quelle descritte in `CLAUDE.md`. Le aree non ancora ispezionate
sono elencate in fondo (§12) invece di essere descritte a intuito.

Convenzione: ogni feature riporta il file che la implementa, così da poterla
citare nel capitolo senza doverla ricercare.

---

## 1. Inquadramento come artefatto

Nei termini della DSR (cap. 4 §4.4), RagTester è simultaneamente:

- una **istanziazione** — l'applicazione web funzionante;
- un **metodo** — il protocollo di misura che incorpora (prompt di
  valutazione, metriche, trattamento dei dati mancanti, versionamento dei
  giudizi, disegno della campagna di meta-valutazione).

La distinzione conta nel capitolo: la parte riutilizzabile del contributo è il
metodo, non il codice Flask che lo esegue.

**Stack:** Flask (blueprint) + `sqlite3` grezzo (nessun ORM) + SPA in Vanilla
JS/CSS. Nessun build step, nessuna dipendenza npm. È una scelta con una
motivazione metodologica, non solo di comodità: l'intero artefatto è
ispezionabile e riproducibile senza toolchain, coerentemente col vincolo di
esecuzione locale che il *relevance cycle* impone.

---

## 2. Pipeline sperimentale

### 2.1 Modello dei dati (`app/database.py`)

`projects` → `project_versions` (v1, v2… per tracciare l'evoluzione del RAG)
→ `documents` → `golden_items` (coppie query/risposta attesa, con `category`)
→ `runs` (una configurazione: modello, embedding, top-k, endpoint, snapshot
hardware) → `run_results` (una riga per item per run) → `evaluations`
(punteggi del giudice).

`database.py` è l'unica fonte di verità dello schema. Non c'è un framework di
migrazione: le migrazioni additive sono `ALTER TABLE … ADD COLUMN` protette da
un controllo `PRAGMA table_info`, in `_run_post_init_migrations()`.

### 2.2 Generazione del golden dataset

Documenti caricati → parsing (`app/services/doc_parser.py`, registro `PARSERS`
per formato) → generazione automatica di coppie domanda/risposta attesa
(`app/services/question_gen.py`), etichettate per **categoria di domanda**
(`question_categories`: standard, edge_case, adversarial, factual, più
eventuali personalizzate).

Le categorie non sono decorative: sono l'asse della disaggregazione più
diagnostica prevista dal protocollo (cap. 4 §4.12), quella che verifica se
l'affidabilità del giudizio dipenda dal tipo di compito.

### 2.3 Esecuzione delle run (`app/services/runner.py`)

`_query_rag()` tenta prima un endpoint OpenAI-compatible
(`POST {endpoint}/v1/chat/completions`) e ricade su un formato custom
(`POST {endpoint}/api/chat`) se fallisce, estraendo i `retrieved_contexts` da
entrambe le forme. Cattura una volta per run le informazioni hardware
(CPU/RAM/GPU via `psutil`/`GPUtil`).

Lo snapshot hardware è parte del contratto di riproducibilità: un tempo di
risposta senza la macchina su cui è stato misurato non è un dato.

---

## 3. Astrazione LLM e registro dei provider

### 3.1 Client unificati (`app/services/llm_client.py`)

Tre provider — `OllamaClient`, `GeminiClient`, `OpenAICompatibleClient` —
costruiti **esclusivamente** da `_build_client()`, punto unico di costruzione.
Due strade di accesso, che non possono divergere perché passano entrambe di lì:

- `get_llm_client(settings, role)` — dalle impostazioni globali;
  `role ∈ {question_gen, evaluator, default}`, con override per ruolo.
- `get_llm_client_for_version(conn, version_row, settings)` — dalla **riga**
  di una `evaluation_versions`, non dalle impostazioni: ogni versione è un
  giudice indipendente e può differire dal default configurato.

### 3.2 Registro dei provider (`llm_providers`)

Provider registrati con nome, tipo, base URL, API key ed elenco modelli
dichiarati. Affianca (non sostituisce) la configurazione globale: le
credenziali del provider hanno la precedenza, ma se vuote si ricade su quelle
di Impostazioni.

Test di connettività (`POST /api/providers/<id>/test`) e — distinto — test del
**modello esatto** (`POST /api/providers/test-model`), che esegue una
`generate()` reale. La distinzione nasce da un difetto osservato: il test a
livello di provider poteva risultare positivo testando un modello diverso da
quello poi realmente usato come giudice.

### 3.3 Adattamento alla finestra di contesto (Ollama)

`_fit_prompt()` calcola il `num_ctx` minimo necessario e, se il prompt eccede
il budget utilizzabile (`OLLAMA_MAX_CTX` meno una percentuale di headroom),
tronca **per prima** la sezione `RETRIEVED CONTEXTS:` — query, risposta attesa
e risposta generata non vengono mai tagliate.

Rilevante per la tesi: è una fonte di variabilità controllata che va dichiarata,
perché un giudice che riceve contesti troncati non sta valutando lo stesso
input di uno che li riceve interi.

### 3.4 Rate limiting per scope

`generate_with_limits()` applica limiti token/minuto, richieste/minuto e
richieste/giorno (`llm_tpm`, `llm_rpm`, `llm_rpd`), con **scope** attaccato al
client dal punto unico di costruzione: `p<provider_id>::<modello>` per un
provider del registro, `default:<kind>::<modello>` altrimenti. Due giudici
diversi non si consumano il budget a vicenda.

Il superamento del budget solleva `RateLimitTimeout`, gestito come *pausa*
della campagna e non come errore (§5.3).

**Rotazione multi-chiave** (agosto 2026, `llm_providers.api_keys`): un
provider può registrare più chiavi, con round-robin fra quelle con budget
libero prima di consumare. Il limite configurato resta quello **per chiave**
— l'aggregato (RPM/TPM/RPD effettivi × n chiavi) emerge dal contare per
chiave, non da un tetto alzato a mano che perderebbe la contabilità che il
provider stesso applica. Vedi §11.

### 3.5 Validazione dell'identificativo di modello

`_validate_model_name()` fallisce subito su identificativi palesemente
invalidi, invece di lasciare che l'errore emerga dal provider una volta per
ciascun tentativo di ciascun item. Casi coperti:

- modello vuoto;
- nome descrittivo al posto dell'ID API (es. `"Gemma 4"`, con spazi);
- **nome del provider usato come prefisso** (es.
  `ollama/tripolskypetr/gemma4-…`): è la convenzione LiteLLM/OpenRouter, ma
  Ollama e Google rispondono `404 model not found`. Aggiunto ad agosto 2026
  dopo che questo errore aveva mandato in errore tutte e 7 le celle di un
  giudice in una campagna (§11).

---

## 4. Valutazione LLM-as-judge

### 4.1 Protocollo di misura (`app/services/evaluator.py`)

`evaluate_run()` valuta ogni `run_results` con `status='success'` e privo di
valutazione **sotto la versione indicata**. Il prompt `_EVAL_PROMPT` chiede
quattro punteggi interi 0–100 come JSON nudo:

| Metrica | Cosa misura |
|---|---|
| `answer_correctness` | correttezza rispetto alla risposta oracolo |
| `context_relevance` | pertinenza dei contesti recuperati |
| `faithfulness` | ancoraggio della risposta ai contesti |
| `answer_relevance` | pertinenza della risposta alla domanda |

### 4.2 Difese sull'output del modello

- `_extract_json()` — tollera JSON in blocco markdown o annegato nella prosa.
  È la funzione che decide se un output è interpretabile: la sua tolleranza è
  una variabile del metodo, non un dettaglio implementativo (cap. 4 §4.14.2,
  *normalizzazione dei punteggi*).
- `_scores_suspicious()` — rileva esiti degeneri (tutti 0, tutti 1, o presenza
  della sentinella `-1`) e attiva **un** secondo tentativo automatico. Il
  numero di interventi è contato e riportato (`n_second_opinions`): ciò che si
  misura è l'accordo fra *esiti di pipeline*, non fra modelli nudi, e la
  frequenza dell'intervento va dichiarata.
- `_contexts_have_text()` — se i contesti recuperati contengono solo metadati e
  nessun testo, `context_relevance` e `faithfulness` sono forzati a 0 perché
  non valutabili in modo attendibile.

### 4.3 Sentinella dei dati mancanti

Il valore `-1` denota **assenza di giudizio** (⊥ nella notazione del cap. 4
§4.8), distinto dal punteggio `0` che è un giudizio («risposta del tutto
errata»). La distinzione è preservata lungo tutta la catena, export compresi:
confonderli produrrebbe una sottostima sistematica a carico dei giudici meno
capaci, cioè esattamente dove la misura deve discriminare.

### 4.4 Impronta del prompt

Ogni versione di valutazione conserva un hash del prompt (`prompt_hash`), che
**dimostra** l'invarianza del prompt fra giudici anziché limitarsi a
dichiararla (cap. 4 §4.13).

---

## 5. Multi-giudice (Fase 3)

### 5.1 Valutazioni versionate (`evaluation_versions`, `app/services/evaluations.py`)

Ogni applicazione di un giudice a una run è una **versione distinta e
immutabile**: i giudizi storici non vengono mai sovrascritti da quelli nuovi.
Ogni versione registra giudice, tipo di provider, provider del registro,
temperatura, `prompt_hash`, stato e consuntivo (`n_evaluated`, `n_skipped`,
`n_failed_judgements`, `n_second_opinions`).

`is_baseline` marca le valutazioni storiche già pubblicate nella tesi,
assegnata una sola volta dalla migrazione: è ciò che rende lo studio
multi-giudice **non distruttivo** rispetto ai risultati già acquisiti.

### 5.2 Identità dei modelli (`app/services/model_identity.py`)

Normalizza un nome grezzo (es. `tripolskypetr/gemma4-uncensored-aggressive:latest`)
in `{family, base_id, size_b, quant, variant}` con un'euristica su lignaggi noti
(Llama, Qwen, Phi, Gemma, Gemini, Mistral). Due proprietà volute:

- il prefisso di organizzazione (`tripolskypetr/`, `hf.co/…`) non contribuisce
  all'identità;
- `base_id` è famiglia + taglia + variante, **mai** la quantizzazione: due run
  dello stesso checkpoint a quantizzazioni diverse restano «lo stesso modello»
  ai fini dell'affinità.

Da qui l'**affinità** giudice/generatore — `self` / `family` / `hetero` — che è
il solo punto di verità da cui dipendono tutte le esclusioni automatiche
(accordo, modello additivo, self-enhancement; cap. 4 §4.10).

Dove l'euristica sbaglia, un **override manuale** in `model_aliases`
(Impostazioni → Identità modelli) la sostituisce senza toccare il codice.

### 5.3 Campagna di meta-valutazione (`app/services/judge_campaign.py`)

Reticolo completo giudice × generatore su risposte già archiviate.

**Preflight.** Non modifica nulla: calcola cosa la campagna farebbe, separando
*bloccanti* (impediscono l'avvio) da *avvisi*. Include la matrice delle
affinità derivate — è il punto in cui correggere un'euristica sbagliata con un
override **prima** che conti per davvero. Da agosto 2026 interroga anche
davvero ciascun giudice con una `generate()` minima (§11).

**Substrato congelato.** Alla creazione, l'elenco esatto degli item viene
fotografato in `judge_campaign_items`. Il bilanciamento richiesto dal disegno
(cap. 4 §4.10.2 — tutti i giudici sugli stessi item) è così garantito *per
costruzione* e non dalla disciplina di chi usa l'app: una deselezione fatta a
campagna avviata non lo altera più.

**Estensione del substrato.** Aggiunge alla fotografia gli item selezionati in
seguito, riaprendo le celle interessate **su tutte le ripetizioni**. Additiva
per costruzione: nessun item viene mai rimosso — un item congelato e poi
deselezionato resta, segnalato ma non tolto, perché rimuoverlo invaliderebbe a
posteriori valutazioni già acquisite. Le celle riaperte mantengono la loro
versione, quindi si paga solo il costo degli item nuovi. L'operazione è
registrata in `judge_campaigns.params → substrate_extensions` (data, run, item
aggiunti, celle riaperte): un substrato modificato dopo l'avvio va dichiarato
in sede di rendicontazione, e la traccia deve stare nel dato.

**Celle.** Una cella = (giudice, run, ripetizione), con l'affinità già
calcolata e persistita. Esecuzione **sequenziale, mai in parallelo**: con
giudici locali la concorrenza si accoderebbe comunque sullo stesso motore di
inferenza, e con quelli cloud saturerebbe due volte più in fretta lo stesso
rate limit.

**Riprendibilità.** Una cella interrotta (stop, errore, rate limit) mantiene la
sua `evaluation_version_id`, e riprenderla riusa la stessa versione:
`evaluate_run` salta gli item già valutati, quindi nessun lavoro va perso o
duplicato. I conteggi mostrati sono ricalcolati dalla tabella `evaluations`
(`_version_counts`), non dal delta dell'ultima chiamata — altrimenti una cella
ripresa mostrerebbe solo quanto fatto nell'ultimo tratto.

**Gestione degli esiti anomali**, distinti per natura:

| Esito | Trattamento |
|---|---|
| Config del giudice inutilizzabile | cella `error`, resta tale finché l'utente non corregge e riaccoda |
| Rate limit saturo | cella torna `pending`, **l'intera campagna** va in pausa con `pause_reason` |
| Errore genuino persistente | cella `error`, isolata; le altre proseguono |
| Interruzione manuale | cella `pending`, riprende dallo stesso punto |

**Ripetizioni.** `repetition_diagnostics()` segnala per quali coppie (giudice,
run) esistono meno di 2 ripetizioni concluse, cioè dove la stabilità
test-retest (L2) non è stimabile. Segnalato, non colmato in automatico:
`queue_repetitions()` accoda una ripetizione in più sullo **stesso** substrato,
su decisione dell'utente.

---

## 6. Statistica della meta-valutazione

Copertura dei quattro livelli di evidenza del cap. 4 §4.9.

### L1 — affidabilità operativa
`judge_agreement.version_reliability()` / `aggregate_reliability()`:
`n_eligible`, `n_scored`, `n_failed`, `n_second_opinions`, `mean_attempts`,
`coverage_pct`.

### L2 — stabilità test-retest
`judge_agreement.compute_self_consistency()`: deviazione standard per item,
quota di giudizi identici, **e** la deviazione standard dell'Avg Quality fra
ripetizioni — quest'ultima è la variabilità del numero che finisce nelle
tabelle della tesi. `judge_stats.mae_intra()` per l'errore intra-rater.

### L3 — concordanza
- `judge_agreement.compute_agreement()` / `_pair_stats()`: bias medio, MAE,
  deviazione standard degli scarti, ρ di Spearman, quota di item entro 10 e
  entro 20 punti.
- `judge_stats.krippendorff_alpha_interval()` — α con **metrica di differenza a
  intervalli**, non nominale: su una scala 0–100 uno scarto di 5 e uno di 90
  non sono ugualmente gravi.
- `judge_stats.eta_ratio()` — rapporto di disaccordo netto η (eq. 4.1): il
  disaccordo fra due giudici diviso quello che ciascuno ha con sé stesso.
- `judge_agreement.top_disagreements()` — gli item su cui due giudici divergono
  di più, per l'ispezione qualitativa.

### Bias di auto-valutazione
- `judge_stats.additive_model()` — modello additivo a due vie
  `q̄(j,g) = μ + α_j + β_g + ε`, stimato **sulle sole celle eterologhe**.
- `judge_stats.self_enhancement()` — residui di **ogni** cella, non solo della
  diagonale: è il controllo di falsificazione del §4.10.5. Restituisce Δ_self,
  Δ_family e la dispersione dei residui eterologhi, cioè il termine di paragone
  contro cui decidere se un self-enhancement sia stato dimostrato o solo
  osservato come rumore.

### L4 — invarianza delle conclusioni
- `judge_stats.corrected_ranking()` — graduatoria grezza vs graduatoria sui
  β̂ corretti, con τ di Kendall fra le due.
- `judge_stats.clustered_bootstrap_pair()` — intervalli di confidenza per
  ricampionamento **a grappoli sulla domanda**, non sull'item: la stessa
  domanda ricorre in tutte le configurazioni, e trattarne le occorrenze come
  indipendenti sottostimerebbe l'incertezza.
- `judge_stats.tost_equivalence()` + `epsilon_from_noise_floor()` — test di
  equivalenza TOST con margine ε ancorato per default a `2·σ_agg`, cioè al
  pavimento di rumore misurato, non a una soglia assoluta arbitraria.

---

## 7. Export e riproducibilità

### 7.1 Formato di export delle run (`app/services/exporter.py`) — API pubblica
`export_run_json()` deve restare retrocompatibile con gli script di valutazione
storici: radice con esattamente due chiavi (`run_metadata`, `results`),
`hardware_info` sempre presente, punteggi annidati sotto `evaluation` dentro
ciascun risultato — mai come array separato di primo livello.

### 7.2 Export multi-giudice (`app/services/judge_export.py`)

| Export | Contenuto |
|---|---|
| `export_run_multi_judge_json` | tutte le versioni di giudizio di una run |
| `export_judge_scores_csv` | **CSV long/tidy**: una riga per (run, item, giudice, ripetizione, metrica), con `prompt_hash`, `judge_temperature`, `attempts`, flag `failed` |
| `export_judge_agreement_csv` | matrice di accordo a coppie |
| `export_judge_reliability_csv` | L1: una riga per (giudice × run) |
| `export_judge_stability_csv` | L2: per metrica, più una riga `__aggregate__` con σ_agg |
| `export_judge_digest_md` | digest Markdown: affidabilità → accordo → categorie → top disaccordi |

Il formato long è quello richiesto dal §4.13: i dati vanno esportati in forma
tidy e non già aggregata, perché le scelte metodologiche che governano il
calcolo dei coefficienti restino esplicite e rifacibili da chi legge.

### 7.3 Report comparativo (`app/services/benchmark_report.py`)
`build_html()` genera un report HTML autoconsistente (Chart.js: radar, barre,
scatter, tabelle per domanda) a partire da uno o più export di run.

---

## 8. Robustezza operativa

### 8.1 Job asincroni (`app/services/job_manager.py`)
Il lavoro lungo (generazione domande, esecuzione run, valutazione) gira in
thread di background, con stato tracciato nella tabella `async_jobs` **e non**
in un dizionario in-process: il progresso sopravvive ai riavvii e alle
richieste separate. Il frontend interroga un endpoint di progresso.

### 8.2 Cancellazione cooperativa
Un `threading.Event` (`stop_event`) attraversa `runner` / `evaluator` /
`llm_client` ed è verificato fra le richieste e **durante** di esse: nel client
Ollama la POST è un task asincrono che viene realmente cancellato, perché
chiudere il pool di connessioni non sblocca una lettura già in corso.

### 8.3 Riprendibilità
`run_tests_for_run` elabora solo le righe `status='pending'`, quindi
ritriggerare l'esecuzione riprende da dove si era fermata. Stessa proprietà per
`evaluate_run` rispetto alla versione di valutazione, ed è ciò che rende
riprendibili le celle di campagna.

### 8.4 Terminale in-app
`app/services/log_buffer.py` è un ring buffer in memoria agganciato al logger
root; `app/static/js/terminal.js` è un visualizzatore fluttuante che lo
interroga via `/api/logs/`. Serve a vedere cosa sta facendo un giudice mentre
lo fa, senza uscire dall'applicazione.

---

## 9. Interfaccia

SPA senza router: `index.html` è il guscio, `app.js` gestisce il cambio vista.
Convenzioni imposte da `doc/guidelines.md`:

- nessuna `fetch()` nelle viste — tutto passa dai wrapper di `api.js`;
- nessun modale/toast custom — si usano i globali di `ui.js`;
- icone Lucide inlined come stringhe SVG, mai da CDN;
- nessun colore esadecimale hardcoded — solo le custom property CSS di
  `main.css`.

Viste rilevanti per la tesi: **Run** (esecuzione, selezione item, valutazione
manuale con un giudice arbitrario), **Giudici** (accordo, affidabilità,
campagna di meta-valutazione), **Impostazioni** (provider, modelli per ruolo,
limiti di rate, identità modelli).

---

## 10. Vincoli progettuali che valgono come contributo

Da riprendere nel capitolo come *design principle* e non come dettagli:

1. **Il substrato si congela, non si assume.** Il bilanciamento del reticolo è
   garantito da una struttura dati, non dalla disciplina dell'operatore.
2. **Nessuna sovrascrittura.** Le valutazioni sono versionate e immutabili; i
   dati già pubblicati non sono mai a rischio.
3. **⊥ ≠ 0.** L'assenza di giudizio è un dato, e resta distinguibile ovunque.
4. **Punto unico di costruzione dei client.** Due strade di configurazione che
   non possono divergere, perché passano dalla stessa funzione.
5. **Fallire presto e con un messaggio leggibile.** Una configurazione
   sbagliata deve emergere al preflight, non dopo centinaia di chiamate già
   spese.
6. **Conteggi dal dato, non dall'ultima chiamata.** Ogni consuntivo è
   ricalcolato dalle tabelle, così una ripresa non falsifica il totale.
7. **Ciò che modifica le condizioni della misura viene registrato** (hash del
   prompt, temperatura, tentativi, estensioni del substrato).

---

## 11. Interventi recenti (agosto 2026)

- **Correzione del nome di modello prefissato dal provider.** Un giudice
  registrato come `ollama/tripolskypetr/gemma4-uncensored-aggressive:latest`
  riceveva `404 model not found` a ogni item, mandando in errore tutte e 7 le
  sue celle mentre gli altri giudici concludevano regolarmente. Corretti i dati
  (7 celle e 7 versioni, senza perdita: nessuna valutazione era stata
  acquisita) tramite `scripts/fix_judge_model_prefix.py`, e aggiunto il
  controllo preventivo in `_validate_model_name()`.
- **Preflight che interroga davvero i giudici.** Il preflight ora esegue una
  `generate("ping")` per ciascun giudice: errori definitivi (404, credenziali
  non valide, configurazione inutilizzabile) sono **bloccanti**, un mancato
  responso non definitivo è un avviso. Era l'unico buco: un giudice non
  funzionante si scopriva cella per cella a campagna avviata.
- **Estensione del substrato congelato** (§5.3), con preview non distruttivo,
  propagazione a tutte le ripetizioni e registrazione dell'operazione nei
  parametri della campagna.
- **Client LLM in grado di leggere il canale di ragionamento**
  (`llm_client.py::_coalesce_reasoning`). Un giudice *thinking* (locale via
  Ollama, o cloud dietro Gemini/OpenAI-compatible) può emettere il JSON
  richiesto nel campo di ragionamento invece che in quello di risposta
  primaria — osservato su `qwen3.5:4b-q4_K_M`/`qwen3.5:0.8b-q8_0`: 1400/1400
  valutazioni a `-1` in una campagna reale. Il fix ricade sul canale di
  ragionamento quando il primario è vuoto, su tutti e tre i client, senza
  match sul nome del modello; il budget di output sale solo sui tentativi di
  retry dopo un JSON non interpretabile, così un giudice non-thinking resta
  byte-identico a prima.
- **Allineamento della matrice ripetizioni**
  (`judge_campaign.py::repetition_plan`/`align_campaign_to_repetition`). Un
  solo primitivo porta ogni coppia (giudice, run) alla ripetizione bersaglio,
  colmando prima i buchi (un giudice aggiunto dopo, o rimasto indietro) prima
  di aprire un livello nuovo — non avvia l'esecuzione, quindi una ripetizione
  lunga si spezza in più blocchi con Avvia/Interrompi/Riprendi. Corretto
  anche il recupero delle celle `running` orfane se il processo muore a metà
  cella.
- **Aggiunta di un giudice a campagna già congelata**
  (`judge_campaign.py::judges_preflight`/`add_judges_to_campaign`). Sonda per
  davvero il candidato prima di scrivere e calcola l'affinità per ogni run
  sul substrato esistente (mai toccato) — copre il valutatore esterno di
  §4.10.5, la cui riga risulta priva di diagonale per costruzione.
- **Ripulitura delle celle bloccate su `-1`**
  (`judge_campaign.py::purge_cell_evaluations`). Cancella solo le righe con
  tutti e quattro i punteggi a `-1` e riporta la cella a `pending` — senza,
  la rivalutazione dopo un fix del client si limiterebbe a saltare gli item
  già "valutati" sotto quella versione.
- **Rotazione multi-chiave per provider** (`llm_client.py::generate_with_limits`,
  `routes/providers.py`, schema `llm_providers.api_keys`). Nata dal tetto di
  500 richieste/giorno per chiave del giudice esterno (§4.10.5) contro un
  substrato di 700 item: con ≥2 chiavi abilitate, ogni chiamata sceglie in
  round-robin quella con budget libero (`RateLimiter.has_room`), e se il
  provider stesso rifiuta per quota la chiave viene marcata esaurita
  (`mark_exhausted`, persistita) e si riprova con la successiva. Il limite
  configurato resta quello **per chiave**; l'aggregato (× n chiavi) è
  calcolato, mai impostato a mano, per non perdere la contabilità che il
  provider applica lui stesso. Con 0/1 chiave il percorso resta
  byte-identico a prima della rotazione. Corretto anche un difetto latente
  in `GeminiClient`: la chiave passava per `os.environ`, globale al
  processo — due chiamate concorrenti a chiavi diverse si sarebbero
  sovrascritte a vicenda.

---

## 12. Da documentare

Aree non ancora ispezionate in dettaglio, da compilare quando ci si lavorerà:

- `question_gen.py` — strategia di generazione, prompt, controllo qualità delle
  coppie generate, gestione delle categorie;
- `doc_parser.py` — formati supportati e limiti di ciascun parser;
- `runner.py` — dettaglio dell'estrazione dei contesti, gestione dei timeout,
  raccolta di latenze e token;
- `compare.py` / viste di confronto fra run;
- gestione delle `project_versions` (a cosa è agganciato il versionamento del
  progetto);
- endpoint `utils.py` (verifica raggiungibilità endpoint) e `logs_route.py`;
- migrazione multi-giudice dei dati storici (`_run_post_init_migrations`,
  assegnazione di `is_baseline`, backup pre-DDL).
