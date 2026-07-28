# ToDos

> **Nuova sessione?** Ordine di lettura: ① la sezione «🔴 LEGGI PRIMA» qui sotto →
> ② «🚀 RIPARTIRE DA QUI» (a metà file) per sapere da dove riprendere → ③ `doc/patch.md`
> per il dettaglio tecnico dell'item su cui stai lavorando.
>
> **Stato al 2026-07-27**: branch `fixes`, working tree pulito, **28 fix — Blocchi 0–4
> COMPLETATI**. Restano solo gli item mai assegnati a un blocco (`D2`, `D3`, `D4`, `H1-bis`),
> elencati in fondo alla sezione «🚀 RIPARTIRE DA QUI». ⚠️ `D2` ha impatto metodologico.
>
> **Se stai lavorando sul branch `multiple-judges` (Fase 3 — multi-giudice)**: vai
> direttamente alla sezione **«✅ FASE 3 — Provider multipli e multi-giudice»** subito sotto,
> che documenta un lavoro completo e separato da quello del branch `fixes` sopra.

---

# ✅ FASE 3 — Provider multipli e valutazione multi-giudice (branch `multiple-judges`)

> Completata il 2026-07-28. Specifica di riferimento:
> `~/Documents/uni-repos/tesi-magistrale/doc/context/sperimentazione.md` §7. Implementa la
> terza campagna sperimentale della tesi (Cap. 9 §9.4.4): confronto fra giudici diversi
> (LLM grandi e SLM locali) sulle stesse 1.400 risposte già archiviate, per stabilire se un
> SLM locale può sostituire un LLM come giudice.

## Cosa è stato costruito (7 blocchi, 7 commit)

| # | Blocco | Cosa | File principali |
|---|---|---|---|
| 1 | Modello dati + migrazione | `evaluation_versions` (una run → N giudizi indipendenti) e `llm_providers`; rebuild di `evaluations` (`UNIQUE(evaluation_version_id, result_id)` al posto di `result_id UNIQUE`); migrazione automatica all'avvio con backup, retrofit dei dati storici come "baseline" | `app/database.py`, `scripts/verify_multijudge_migration.py` |
| 2 | Lettura per versione | `app/services/evaluations.py` (`resolve_version_id`/`list_versions`/...); tutte le query di lettura qualificate per `evaluation_version_id`, default baseline | `routes/runs.py`, `services/exporter.py`, `routes/compare.py` |
| 3 | Registry provider | `OpenAICompatibleClient` (no forcing JSON, no troncamento — allineato al percorso Gemini, non a quello Ollama); CRUD + test connettività `/api/settings/providers` | `services/llm_client.py`, `routes/providers.py` |
| 4 | Evaluate multi-giudice | `evaluate_run` risolve client/temperatura dalla riga `evaluation_versions`; `POST .../evaluate` con `mode='new'` crea un giudice aggiuntivo senza toccare gli esistenti | `services/evaluator.py`, `routes/runs.py` |
| 5 | Motore di accordo | Bias, MAE, dev.std, % entro tolleranza, ρ di Spearman (senza dipendenze esterne); affidabilità operativa per giudice; `/judges/agreement`, `/judges/disagreements` | `services/judge_agreement.py`, `routes/judges.py` |
| 6 | UI | Sezione "Provider LLM" in Settings; selettore versione + modale "nuovo giudice" in Runs; selettore giudice in Compare; nuovo tab "Giudici" | `views/settings.js`, `views/runs.js`, `views/compare.js`, `views/judges.js` |
| 7 | Export | JSON multi-giudice, CSV long/tidy per item, CSV accordo, CSV affidabilità, digest Markdown | `services/judge_export.py` |

## Invarianti rispettati (verificati, non solo dichiarati)

- **`_EVAL_PROMPT` non toccato.** Nessuna riga modificata in `evaluator.py` che tocchi il
  prompt, `_scores_suspicious`, il secondo giudizio, `_extract_json`, `_coerce_score`.
- **Nessuna valutazione storica sovrascritta.** Le 2.700 righe pre-esistenti sono state
  ricopiate, mai riscritte — verificato con diff byte-per-byte dell'export (v. sotto).
- **Criterio di accettazione §7.4 soddisfatto**: `python scripts/verify_multijudge_migration.py`
  passa prima e dopo la migrazione, sulle 14 run storiche dei progetti 5 e 7 (tolleranza
  ±0.02 sull'Avg Quality, valori attesi hardcoded nello script dalla tabella della tesi).

## Verifiche effettuate (con LLM reali, non solo unit test)

- **Compatibilità export**: `export_run_json` fatto girare con il codice PRECEDENTE su una
  copia pristina del DB pre-migrazione, confrontato byte-per-byte con lo stesso export fatto
  col codice NUOVO sul DB migrato (run 50) → **identico**.
- **Tre giudici Ollama reali** (`llama3.2:1b`, `phi3.5:3.8b`, `llama3.2:3b`) valutati in
  sequenza sulla stessa run: tutte e tre le `evaluation_versions` coesistono con punteggi
  effettivamente divergenti.
- **Motore di accordo**: self-comparison (una versione contro sé stessa) → bias=0, MAE=0,
  ρ=1, n_pairs=n item, come atteso; confronto reale fra due giudici Ollama → rilevato un
  caso di disaccordo genuino (un giudice azzera `context_relevance`/`faithfulness` per
  contesti vuoti come da istruzione del prompt, l'altro no).
- **Selettore giudice in Compare**: verificato che passare `evaluation_version_ids` cambia
  realmente i punteggi restituiti da `/compare/export-data` e `/compare/export-ai-digest`.
- **Export multi-giudice**: CSV long testato su tutte le 7 run del progetto 7 (2800 righe =
  7 run × 100 item × 4 metriche, corrette); tutti gli export testati anche nel caso degenere
  (un solo giudice, nessuna coppia) senza crash.
- Tutti i test con LLM reali sono stati fatti in progetti/provider **usa-e-getta**, cancellati
  a fine test — nessun dato di test residuo nel DB (verificato: 6 progetti, 0 provider, 2700
  evaluations, 32 evaluation_versions, tutti riconducibili alla campagna storica).
- Nessun tool browser disponibile in sessione (l'utente ha rifiutato l'estensione Claude in
  Chrome): la UI è stata verificata strutturalmente via HTTP (tutti gli script 200, dati
  delle risposte coerenti), non con uno screenshot reale. Se qualcosa nel rendering HTML/CSS
  non torna, va controllato a vista alla prima occasione utile.

## 🐛 Trovato ma non introdotto: dato orfano pre-esistente

`evaluation_versions` con `run_id=39` non risolve a nessuna run in `runs` (query:
`SELECT * FROM evaluation_versions WHERE run_id NOT IN (SELECT id FROM runs)`). **Confermato
dal backup pre-migrazione (`data/backup/rag_tester.db.pre-multijudge-20260728T090618Z`) che
il problema è precedente a questo lavoro**: 5 righe di `run_results`/`evaluations` con
`run_id=39` erano già orfane prima di qualunque modifica — la run è stata cancellata in
passato senza cascata (`ON DELETE CASCADE` richiede `PRAGMA foreign_keys=ON`, evidentemente
non attivo in quella cancellazione). **Non è un problema per il lavoro fatto qui**: tutte le
query nuove (`list_project_judges`, `list_runs`, ecc.) usano `JOIN runs` (non `LEFT JOIN`),
quindi questa riga orfana è filtrata via automaticamente e invisibile alla UI. Segnalato,
non corretto: cancellarla sarebbe un'azione distruttiva su dati preesistenti non richiesta.

## Cosa manca (esplicitamente fuori scope, §7.6 della specifica)

- **α di Krippendorff, κ pesato**: scelte metodologiche non banali (peso quadratico, binning
  0-100), da calcolare fuori dal tool con gli export CSV (`judge_scores_csv` è il formato
  pensato apposta per `pandas.pivot` + `krippendorff`/`scipy`).
- Nessuna integrazione nativa per vendor oltre al client OpenAI-compatible generico
  (decisione esplicita dell'utente — copre comunque OpenRouter, Groq, vLLM/LM Studio locali).
- Nessun giudizio pairwise, nessuna nuova metrica, nessuna modifica al prompt del giudice o
  alla generazione del golden dataset oltre alla selezione del provider.

## Da riferire all'utente per aggiornare la tesi (§7.8)

1. **Gli SLM giudici partono avvantaggiati sul parsing**: il percorso Ollama forza
   `format:"json"` (grammatica vincolata dal runtime), il client OpenAI-compatible e Gemini
   no. Va dichiarato se si confrontano SLM Ollama con LLM cloud come giudici.
2. **`_scores_suspicious`** (secondo giudizio sui punteggi uniformi 0/1) resta attivo per
   tutti i giudici — l'accordo misurato è fra esiti di pipeline, non fra singole chiamate.
3. **`_coerce_score`** (`1.0`→100, `1`→1, difetto noto `D3` in `doc/patch.md`) non corretto
   per invarianza del prompt: con giudici nuovi meno prevedibili di Gemini il rischio che si
   manifesti è più alto — va tenuto d'occhio nei `raw_response`.
4. **BitNet b1.58** ridiventa potenzialmente testabile tramite il client OpenAI-compatible
   dietro il wrapper `bitnet.cpp` — da verificare empiricamente prima di aggiornare Cap. 7
   §7.4 e Cap. 9 §9.4.1 (oggi lo dichiarano non testabile).
5. **Dato orfano `run_id=39`** (vedi sopra) — se si vuole indagare la provenienza storica,
   va fatto ora: l'informazione (quale run/progetto fosse) non è più recuperabile dal DB.
6. **Pilota consigliato prima della campagna completa** (§7.7): una sola run da 100 item con
   un secondo giudice, per verificare formato dati e costo reale. Suggerito partire da un
   LLM grande di famiglia diversa da Gemini (riferimento "alto"), poi confrontare gli SLM
   contro entrambi — altrimenti un disaccordo SLM-vs-Gemini non è attribuibile a nessuno dei due.

---

# 🔴 LEGGI PRIMA — vincoli non negoziabili

> Chi apre questo repo per la prima volta deve leggere questa sezione **prima di toccare
> qualsiasi cosa che influenzi una run o una valutazione.**

RAG-Tester non è solo un tool: è lo strumento di misura di una **campagna sperimentale di tesi
magistrale** (repo `tesi-magistrale`, Cap. 7–8). Il design è **a variabile singola**: l'unica
cosa che può cambiare fra due run è il **modello generativo**. Tutto il resto va tenuto
rigorosamente costante, altrimenti le run smettono di essere confrontabili fra loro e i dati
già raccolti perdono validità.

**Da NON modificare mai senza una decisione esplicita dell'utente:**

| Elemento | Dove vive nel codice | Perché |
|---|---|---|
| **Prompt del giudice** | `_EVAL_PROMPT` in `app/services/evaluator.py` | Cambia la scala di giudizio: i punteggi non sarebbero più confrontabili con quelli già raccolti |
| **Modello giudice** | impostazione `evaluator_model` / `google_model` | Cap. 7 motiva Gemini Flash come giudice esterno per evitare self-enhancement bias |
| **Temperatura del giudice = 0.2** | impostazione `eval_temperature` | Parametro dichiarato nel protocollo |
| **Definizione delle 4 metriche** | `_EVAL_PROMPT` + schema `evaluations` | `answer_correctness`, `context_relevance`, `faithfulness`, `answer_relevance` (0–100). Aggiungerne o ridefinirne una rompe tutte le tabelle del Cap. 8 |
| **Golden dataset** | tabella `golden_items` | 100 domande × 5 categorie per corpus. Non rigenerare, non riordinare, non riscrivere le risposte oracolo |
| **`top_k` = 4** | `settings.default_top_k`, `runs.top_k` | Il retriever di RAG-Maker gira a 4 (Cap. 5 Step 4). Verificato empiricamente: 2750/2750 risposte con esattamente 4 contesti |

Costanti anche: modello di embedding, chunk size 1500 token, score threshold 0.25, hybrid
search, temperatura generativa 0.1 dei modelli sotto test, prompt di sistema.

**Se una modifica al codice può cambiare i punteggi o il retrieval, va segnalata all'utente
prima di applicarla**, anche se è una correzione di bug. È già successo: vedi `D1` più sotto,
un fix corretto che avrebbe silenziosamente portato le nuove run a top-K=8.

Contesto sperimentale completo (protocollo, modelli, corpora, decisioni già prese):
`~/Documents/uni-repos/tesi-magistrale/doc/context/sperimentazione.md` e `riassunto_tesi.md`.

---

## 🔧 Stato fix audit — branch `fixes` (avviato 2026-07-26)

Riferimento completo dei problemi: **`doc/patch.md`**. Qui si traccia solo l'avanzamento.
Ogni fix = un commit isolato, verificato prima di passare al successivo.

### Blocco 0 — Sbloccante ✅ completato

| # | ID | Descrizione | Stato |
|---|---|---|---|
| 1 | `H1` | `_seed_settings_from_env`: la scelta dei Settings da UI non deve essere sovrascritta da `.env` a ogni riavvio | ✅ **fatto** |
| 2 | `G1` | `total` del job scritto alla creazione → basta il sintomo "0/?" | ✅ **fatto** |
| 3 | `G2` | I 3 percorsi di reset devono segnalare lo `stop_event` (niente thread zombie) | ✅ **fatto** |
| 4 | `G4` | Leak di thread in `OllamaClient._watch_stop` (`Event.wait()` senza timeout) | ✅ **fatto** |
| 5 | `G3` | `RateLimiter`: logging dell'attesa, cap sul tempo massimo, telemetria | ✅ **fatto** |

### Blocco 1 — Correttezza dei dati ✅ completato

| # | ID | Descrizione | Stato |
|---|---|---|---|
| 6 | `A4` | Sentinella `-1` escluso anche dalle medie di UI e `/summary` | ✅ **fatto** |
| 7 | `D1` | `top_k` va davvero inviato al RAG | ✅ **fatto** |
| 8 | `A1` | Stato reale della run (no `completed` con errori/pending) | ✅ **fatto** |
| 9 | `A2` | Retry + circuit breaker nel runner | ✅ **fatto** |
| 10 | `A3` | Revisione di `_scores_suspicious` | ✅ **fatto** |
| 11 | `D1-bis` | `top_k` allineato a **4** (default, fallback, UI, etichette storiche) | ✅ **fatto** |

### Blocco 2 — Affidabilità dei job ✅ completato

| # | ID | Descrizione | Stato |
|---|---|---|---|
| 12 | `B5` | Ordinamento job deterministico (`ORDER BY id`, non `created_at`) | ✅ **fatto** |
| 13 | `B4` | `runs.status` riallineato se il worker muore | ✅ **fatto** |
| 14 | `B1` | Guard atomico anti-doppia-esecuzione (include `pending`) | ✅ **fatto** |
| 15 | `B2` | Stale-detection basata su heartbeat, non sui tick di progresso | ✅ **fatto** |
| 16 | `B3` | Stale-detection copre anche i job `pending` orfani | ✅ **fatto** |

### Blocco 3 — Tracciabilità ✅ completato

| # | ID | Descrizione | Stato |
|---|---|---|---|
| 17 | `C2` | Risposta grezza del giudice + tentativi + temperatura + hash del prompt | ✅ **fatto** |
| 18 | `C3` | Errore reale del RAG, non solo quello del fallback | ✅ **fatto** |
| 19 | `C5` | Storico per-item (`attempt_count`, `last_error`, `answered_at`) | ✅ **fatto** |
| 20 | `C1` | `async_jobs` registra cosa doveva fare e cosa ha fatto | ✅ **fatto** |
| 21 | `C4` | Il progresso avanza anche sugli item falliti | ✅ **fatto** |

---

# 🚀 RIPARTIRE DA QUI — handoff per la prossima sessione

> Aggiornato: 2026-07-27. Stato: **Blocchi 0, 1, 2, 3, 4 tutti completati — 28 fix**
> sul branch `fixes`, working tree pulito.
>
> **Non resta nulla nei blocchi.** Il lavoro residuo è solo l'elenco «Dopo il Blocco 4 — resta
> scoperto» in fondo a questa sezione: `D2`, `D3`, `D4`, `H1-bis`.

## Contesto minimo per capire cosa stai facendo
1. Leggi la sezione **«LEGGI PRIMA — vincoli non negoziabili»** in cima a questo file. Non è
   burocrazia: RAG-Tester è lo strumento di misura di una campagna di tesi, e una correzione di
   bug corretta può invalidare i dati in silenzio (è già successo due volte, vedi `D1` e la
   regressione dentro `C3`).
2. `doc/patch.md` è l'audit completo: ogni item ha un ID (`A1`, `B2`, `E4`…) con file:riga,
   sintomo e causa. **È il riferimento per capire *cosa* va fatto.**
3. Questo file traccia *cosa è già stato fatto* e con quali verifiche.

## Metodo di lavoro da mantenere
- **Un fix per volta, un commit per fix** (o per gruppo di fix accoppiati, come `B1+B2+B3`).
- **Verificare prima di committare**, con uno script che dimostri il comportamento — non basta
  che il codice "sembri giusto". Diversi bug reali sono emersi solo dai test.
- **Dopo ogni fix**: aggiornare questo file (tabella di stato + paragrafo di dettaglio) e
  committare.
- **Controllare l'integrità dei dati** a fine blocco contro il backup (vedi sotto).
- Messaggi di commit in italiano, con `Rif: doc/patch.md sezione XX`.

## Ambiente
```bash
cd /home/follen/Documents/github/RagTester
./venv/bin/python …          # python 3.10, dipendenze già installate
python run.py                # avvia l'app su :5000 (NON ricarica a caldo: serve riavvio)
```
- **Backup del DB pre-audit**: `data/rag_tester.db.bak-pre-audit-2026-07-26` (78 MB, gitignorato).
  Serve per verificare che nessun fix abbia toccato i dati reali:
  ```bash
  for t in runs run_results evaluations golden_items projects; do
    echo "$t: $(sqlite3 data/rag_tester.db.bak-pre-audit-2026-07-26 "SELECT COUNT(*) FROM $t") -> $(sqlite3 data/rag_tester.db "SELECT COUNT(*) FROM $t")"
  done
  ```
  Attesi: `runs 32`, `run_results 2805`, `golden_items 497`, `projects 6`,
  `evaluations 2488 -> 2491` (+3 sono valutazioni reali dell'utente su run 50, non residui).
- **Controllo di non-regressione sui numeri della tesi** (devono restare identici):
  ```sql
  SELECT r.id, ROUND(AVG((e.answer_correctness+e.context_relevance+e.faithfulness+e.answer_relevance)/4.0),1)
  FROM runs r JOIN run_results rr ON rr.run_id=r.id JOIN evaluations e ON e.result_id=rr.id
  WHERE r.id IN (25,26,27,29,30,31) GROUP BY r.id;
  -- atteso: 78.6 · 71.3 · 94.9 · 94.1 · 94.5 · 97.8
  ```
- ⚠️ **Per cancellare dati usa sempre `get_db()`**, mai la CLI `sqlite3`: quest'ultima non
  attiva `PRAGMA foreign_keys` e lascia righe orfane.
- Se crei run temporanee per i test, **eliminale a fine test** e verifica i conteggi.

---

## ✅ BLOCCO 4 — UI e performance (completato)

Obiettivo: chiudere i problemi di **visibilità e reattività** dell'interfaccia. Nessuno di questi
tocca i punteggi, quindi il rischio metodologico è basso — ma `E1`/`E2` risolvono la frustrazione
concreta segnalata dall'utente («l'evaluate non si vede più dopo un reload»).

| ID | Cosa fare | File |
|---|---|---|
| ✅ `E1` | **FATTO** — `openRunDetail` legge anche `/progress` e riaggancia i poller dei job attivi (run *e* eval) | `runs.js` |
| ✅ `E2` | **FATTO** — `isComplete` è ora `run.status !== "running"`: valutabile qualunque run chiusa, incluse `cancelled` ed `error` |
| ✅ `E3` | **FATTO** — `list_runs` espone `eval_job_status`/`run_job_status`, la lista mostra i badge «▶ ask» / «▶ eval» | `runs.js`, `routes/runs.py` |
| ✅ `E4` | **FATTO** — `poll()` ricontrolla `stopped` dopo l'`await` e non muore più su eccezione | `ui.js` |
| ✅ `E5` | **FATTO** — `cancelJob` attende lo stato REALE del job via `/progress` (fino a ~60s) invece di un timer fisso |
| ✅ `F-indici` | **FATTO** — 3 indici. Misurato: `/progress` **3.0x**, query pending del runner **401x**, `list_runs` **103x**. Aggiunto anche `busy_timeout=15000` | `database.py` |
| ✅ `F-varie` | **FATTO** — rimossi `loop` inutilizzato in `_race_or_stop` e la doppia assegnazione di `cpu_model` |
| ✅ `F-guidelines` | **FATTO** — **0 `fetch()` diretti** in `runs.js` (erano 9); 10 nuovi metodi in `api.js` |
| ⏸️ `G5` | **Non fatto, e probabilmente non serve più**: `G3` logga già l'attesa nel terminale in-app e `C1` registra i parametri del job. Un campo `waiting_reason` aggiungerebbe poco. Valutare con l'utente |
| ✅ `G7` | **FATTO** — `OllamaClient` usa client asincrono + `task.cancel()`. Misurato: Stop da **30.21s → 1.08s**, con **0 thread residui** su 25 chiamate |

**Blocco 4 chiuso.** Il risultato più tangibile: `F-indici` (`/progress` **3.0x**, query pending
del runner **401x**, `list_runs` **103x**) e `G7` (Stop da **30.21s a 1.08s**).

`G7` merita una nota: `client.close()` non sblocca una lettura HTTP già in corso, quindi lo Stop
attendeva la risposta del server o il timeout. Ora `OllamaClient` usa un client **asincrono** con
`task.cancel()` — lo stesso pattern che `runner._race_or_stop` già usava correttamente.
Verificato che non reintroduce il leak di thread corretto in `G4`: 0 residui su 25 chiamate.

## Dopo il Blocco 4 — resta scoperto
Item presenti in `doc/patch.md` e **mai assegnati a un blocco**:
- **`D2`** — `output_token_count` è un **conteggio di parole** (`len(answer.split())`), non di
  token, e alimenta la metrica «Avg Tok/s» del Digest AI. La risposta OpenAI-compatible espone
  `usage.completion_tokens` in `raw_response` ed è ignorata. ⚠️ **Ha impatto metodologico**:
  è una metrica che finisce nella tesi — discutere con l'utente prima di cambiarla, perché
  cambierebbe numeri già prodotti.
- **`D3`** — `_coerce_score`: `1.0` (float) → 100, `1` (int) → 1. Stesso significato, esiti
  opposti.
- **`D4`** — `status = "error" if answer.startswith("ERROR")`: una risposta legittima che inizia
  con "ERROR" viene marcata errore; una risposta vuota viene marcata `success`.
- **`H1-bis`** — semantica esplicita `.env` vs UI tramite flag `settings.seeded` (vedi Fix 1).
- **`B2`-nota** — la soglia di staleness è 15 minuti: ora è *corretta* perché basata su
  heartbeat, ma andrebbe rivista se cambia il modello di esecuzione.

## Cosa NON fare
- Non rieseguire le run del Cap. 8 (25–31) — vedi «Cosa rieseguire» sopra.
- Non modificare prompt/modello/temperatura del giudice, golden dataset, definizione delle
  metriche, `top_k=4`.
- Non riproporre all'utente di documentare nella tesi il cambio di regola di valutazione:
  decisione già presa (rieseguirà tutto con le regole finali).

---

## 📊 Stato delle campagne sperimentali — mappa del DB (2026-07-26)

> Ricostruito dai dati reali, non dalla documentazione. Serve a sapere **quali run sono
> utilizzabili, quali no e cosa manca**, senza doverlo ri-dedurre da capo.

### I tre progetti "ufficiali" (gli altri sono test da ignorare)

**La discriminante è la base di conoscenza** (confermato dall'utente, 2026-07-26):
`*-oracle` = KB **completa** del sito; l'altro = **solo il contenuto scrappato** dalla pipeline
RAG-Maker.

| Progetto | ID | Corpus | KB | Note |
|---|---|---|---|---|
| `follen99-rag_maker` | **4** | **Corpus 1** — portfolio statico (domande su DeepBase) | **scraped** | **È la campagna del Cap. 8**: run 25–31 riproducono esattamente i numeri pubblicati |
| `follen99 oracle` | **7** | **Corpus 1** — stesse identiche 100 domande del progetto 4 | **completa** | Braccio "oracle" del confronto con il progetto 4. **Incompleto** |
| `localhost-oracle` | **5** | **Corpus 2** — TestSite Pro (domande su API/token) | **completa** | Golden dataset diverso: 0 domande in comune con 4 e 7. **Nessun braccio scraped esistente** |

> ⚠️ **Il progetto 7 NON è un doppione**: 4 e 7 formano un confronto **scraped vs KB completa a
> parità di corpus, dataset e modelli** — cioè una misura dell'effetto della *qualità del
> retrieval* sulla qualità delle risposte, a modello generativo costante. È l'analisi descritta
> in `sperimentazione.md` §"piano a due fasi (scraped → completa)", lì prevista per TestSite Pro
> e in pratica realizzata sul corpus 1. **Completarlo ha valore scientifico**, non è lavoro
> duplicato.
>
> Nota: `sperimentazione.md` diceva «non rifare il sito statico, scraping già al 96.3%, nessuna
> differenza misurabile attesa». Nei fatti il braccio oracle sul corpus 1 è stato eseguito lo
> stesso — quel passaggio del piano è **superato dai fatti**. Su corpus 2, viceversa, esiste
> solo il braccio oracle: il confronto scraped/completa **non è disponibile lì**.

Progetti `test` (1), `follen99` (2), `cagliari faq` (3): dataset da 37/80 domande con le
categorie builtin — **non fanno parte della sperimentazione**, ignorare.

### Corrispondenza col Cap. 8 (verificata)
Progetto 4, run **25, 26, 27, 29, 30, 31** → 78.6 · 71.3 · 94.9 · 94.1 · 94.5 · 97.8.
Coincidono esattamente con i valori pubblicati. **Zero righe `-1`, zero errori.**

### Matrice di completezza

| Modello | Prog. 4 (corpus 1) | Prog. 5 (corpus 2) | Prog. 7 (corpus 1 bis) |
|---|---|---|---|
| gemma-4-31b (cloud) | ✅ 97.8 | ✅ 96.8 | ❌ **manca** |
| nemotron-3-super | ✅ 94.5 | 🔴 **rotta** (47 errori, 0 valutazioni) | ❌ **manca** |
| gpt-oss-120b | ✅ 94.1 | ✅ 94.6 | ❌ **manca** |
| qwen3.5:4b | ✅ 94.9 | ✅ 95.1 | ⚠️ **duplicata** (92.7 e 91.2) |
| qwen3.5:0.8b | ✅ 71.3 | ✅ 78.3 | ✅ 76.1 |
| gemma4-uncensored | ✅ 78.6 | ❓ «Gemma 4 ollama» 87.2 — **da confermare se è lui** | ❌ **manca** |
| phi3.5:3.8b *(Fase 2)* | ✅ 91.1 | ✅ 91.3 | 🟡 solo **27/100** valutati |
| llama3.2:3b *(Fase 2)* | ✅ 81.0 | ✅ 86.9 | 🟡 solo **61/100** valutati |
| llama3.2:1b *(Fase 2)* | ✅ 55.9 | ✅ 60.3 | 🔴 solo **3/100** valutati, e i 3 punteggi sono identici (`0/100/0/0`) → media 25.0 contro 55.9/60.3 altrove: **giudizio da buttare** |

### ❓ Domande aperte
1. ~~Cosa distingue il progetto 7 dal 4?~~ **Risolto (2026-07-26)**: la KB — vedi tabella sopra.
2. ~~Il progetto 5 usa KB scrappata o completa?~~ **Risolto**: completa (`oracle`).
3. **La run «Gemma 4 ollama» (prog. 5) è `gemma4-uncensored`?** ⬜ ancora aperta. Il nome non lo
   dice e il punteggio (87.2) è lontano dal 78.6 dello stesso modello sul corpus 1 — ma con KB
   diversa uno scarto è atteso, quindi non è un indizio dirimente.
4. **Serve un braccio "scraped" per il corpus 2 (TestSite Pro)?** ⬜ nuova. Oggi esiste solo la
   KB completa: il confronto scraped-vs-completa è possibile solo sul corpus 1.

---

## 🎯 Cosa rieseguire — piano consigliato

Principio guida: **rieseguire il meno possibile**. Ogni ri-esecuzione con giudice a temperatura
0.2 sposta i numeri anche a parità di codice, quindi ri-eseguire ciò che non serve significa
solo doversi riscrivere le tabelle.

### Priorità 1 — completare, non rieseguire (costo basso, sblocca dati già pagati)
| Cosa | Azione | Costo |
|---|---|---|
| Prog. 7: `phi3.5` (27/100), `llama3.2:3b` (61/100) | **Solo Evaluate**, le risposte del RAG ci sono già | basso — solo giudice |
| Prog. 7: `llama3.2:1b` | Cancellare le 3 valutazioni anomale, poi Evaluate da zero | basso |
| Prog. 5: `nemotron` (run 46) | **Ri-eseguire da zero** (Ask + Evaluate): 47 errori e nessuna valutazione | 1 run intera |
| Prog. 7: `qwen3.5:4b` duplicata | Decidere quale tenere, eliminare l'altra | nullo |

> La run 46 è il caso che i fix `A2` (retry + circuit breaker) ora prevengono: un endpoint che
> cade non brucia più 47 item, si ferma dopo 3 e lascia il resto `pending` e riprendibile.

### Priorità 2 — riallineare le 10 righe `-1` (solo rivalutazione, NON ri-ask)
Il fix `A3` riguarda **solo il giudizio**, non le risposte del RAG: basta rivalutare gli item
interessati, non rifare le run.

| Run | Progetto | Righe `-1` |
|---|---|---|
| 44 `llama3.2:3b` | 4 | 1 |
| 45 `phi3.5` | 4 | 2 |
| 33 `Gemma 4 ollama` | 5 | 2 |
| 34 `qwen 0.8 local` | 5 | 2 |
| 36 `gemma 4 31b` | 5 | 1 |
| 48 `llama3.2:3b` | 7 | 2 |

Procedura: dettaglio run → **«Rivaluta metriche sospette (0/1/-1)»** → conferma la selezione.

### Priorità 3 — completare il progetto 7 (**ha valore scientifico**)
Mancano 4 modelli su 9: **gemma-4-31b, nemotron, gpt-oss-120b, gemma4-uncensored**.

Chiarito che 4 e 7 differiscono per la KB (scraped vs completa), completare il progetto 7
produce un confronto **a 9 modelli × 2 condizioni di retrieval** sullo stesso corpus e stesso
golden dataset — cioè isola l'effetto della qualità del retrieval a modello costante. È
un'analisi non prevista nel Cap. 8 originale e va oltre il semplice "estendere la tabella".

Ordine consigliato: prima i 3 cloud (gemma-4-31b, nemotron, gpt-oss-120b) perché completano il
cluster superiore già presente nel progetto 4; poi `gemma4-uncensored`, che nel Cap. 8 è il caso
di controllo sulle alterazioni post-training e il cui comportamento su KB completa è
particolarmente interessante (la sua debolezza su *negation*, 52.5, potrebbe dipendere dal
retrieval oltre che dal modello).

### ⛔ Cosa NON rieseguire: il Cap. 8 (progetto 4, run 25–31)
Nessun motivo tecnico per rifarle:
- hanno **zero righe `-1`** → il fix `A3` non le tocca in alcun modo;
- `top-K` era ed è **4** → il fix `D1`/`top_k` non cambia il retrieval;
- hanno **zero errori** → il fix `A2` (retry) sarebbe stato un no-op;
- `A4` e `A1` toccano solo visualizzazione ed etichette, non i punteggi.

Ri-eseguirle sposterebbe i numeri **solo** per la non-determinatezza del giudice, obbligando ad
aggiornare Cap. 1, Cap. 8, Cap. 9 e i file di contesto per zero guadagno metodologico.

> **Se invece si sceglie di rifare tutto da zero con il codice finale** (scelta legittima: dà
> garanzia di uniformità totale del tool su tutte le run), allora vanno rifatte **anche** le run
> 25–31, e va messo in conto l'aggiornamento di *ogni* numero citato nella tesi — incluso il
> `63.0` / `97.6` sul multi-hop citato già nell'Introduzione. Decisione dell'utente, non del
> codice: in quel caso questa sezione va riscritta.

---

### Note operative
- **2026-07-26** — Backup del DB pre-fix salvato in scratchpad di sessione (`rag_tester.db.bak`,
  più `rag_tester.db.pre-topk` prima dell'allineamento `top_k`). Da rifare se si toccano
  schema o dati.
- **5 righe orfane** in `run_results` che puntano alla run 39 (cancellata). **Preesistenti**,
  presenti anche nel backup, innocue: ogni query per-run fa join su `runs` e le esclude.
  Non rimosse per non toccare dati senza necessità.
- ⚠️ **Trappola da ricordare**: la CLI `sqlite3` **non attiva `PRAGMA foreign_keys`**, quindi un
  `DELETE FROM runs` fatto da lì **non fa cascade** e lascia orfani in `run_results` /
  `evaluations`. Usare sempre `get_db()` (che lo attiva) per cancellare dati. È così che sono
  nate le 5 righe orfane della run 39, ed è successo di nuovo durante il Blocco 3 (poi ripulito).
- ~~Job `eva_c95015f2b578` (run 51) orfano in `pending`~~ → ripulito dal fix `G2`.
  Resta `eva_aae4cd5f7081` (run 38), in attesa di `B3`.
- **Integrità dati verificata** a fine Blocco 0: `runs`, `run_results`, `evaluations`,
  `golden_items`, `projects` **identici al backup**. L'unica tabella cambiata è `async_jobs`
  (job orfani chiusi + purge normale di `cleanup_old_jobs` a ogni avvio).
  ⚠️ Le righe storiche usate come evidenza forense in `patch.md` sono state purgate da
  `cleanup_old_jobs`: la ricostruzione resta documentata solo in `doc/patch.md`.

### ⚠️ Riavvio necessario dopo il Blocco 1
L'app non gira in `FLASK_DEBUG`, quindi **non ricarica il codice a caldo**. Il processo avviato
alle ~20:54 esegue il codice fino al fix 5: i fix 6–10 (`A4`, `D1`, `A1`, `A2`, `A3`) entrano in
vigore solo dopo un riavvio.

### ✅ Blocco 0 completato — come verificare
1. Avvia l'app: `source venv/bin/activate && python run.py`
2. **`H1`** — la scelta del provider in Impostazioni sopravvive al riavvio, anche se `.env` dice
   altro. (Nota: `.env` ha ancora `LLM_PROVIDER=ollama`, il DB `google`, e ora vince il DB.)
3. **`G1`** — avvia un Evaluate: la barra mostra subito **`0/N`**, mai più `0/?`, con Stop
   disponibile fin dal primo istante.
4. **`G3`** — se il budget è saturo, il job fallisce in pochi secondi con un messaggio che dice
   cosa è saturo e cosa fare; il terminale in-app mostra l'attesa mentre avviene.
5. **`G2`** — "Emergency Reset Jobs" ferma davvero il worker (verificato: 0.09s).

Test di integrazione finale eseguito su una run temporanea: 5 item valutati, progressione
`(0,5,pending) → (1,5,running) → … → (5,5,done)`, summary coerente.

#### Fix 1 — `H1` (commit dedicato)
`app/__init__.py`, `_seed_settings_from_env()`. Due difetti corretti insieme:
- la guardia usava `defaults.get(db_key, current)`: con fallback `current` il confronto
  `current != current` era **sempre falso**, quindi `.env` vinceva su tutto a ogni avvio;
- `defaults` conteneva **solo** `google_model`: rimuovendo il fallback senza completarlo, `.env`
  non sarebbe più stato applicato *nemmeno al primo avvio* (SCHEMA_SQL pre-popola già le chiavi).

Ora `defaults` rispecchia i valori di fabbrica di `SCHEMA_SQL` per tutte e 9 le chiavi mappate.
Verificato con boot reale: `.env=ollama` + DB=`google` → il DB resta **`google`**; una chiave
ancora al valore di fabbrica viene invece correttamente seedata da `.env`.

> Residuo noto (`H1-bis`, vedi `patch.md`): se da UI si sceglie un valore *identico* al default
> di fabbrica mentre `.env` ne indica un altro, al riavvio vince `.env`. Risolvibile con un flag
> `settings.seeded`; non incluso qui per non cambiare la semantica documentata di `.env`.

#### Fix 2 — `G1` (commit dedicato)
Il job ora dichiara subito quanto lavoro ha, e resta sempre fermabile. Tre interventi:
- `create_job()` accetta `total`; `execute_run` lo calcola **dopo** le mutazioni di `mode` con la
  stessa query di `run_tests_for_run`, `evaluate` riusa il conteggio `eligible` che aveva già;
- `evaluate_run` e `run_tests_for_run` emettono un tick `(0, total)` **prima** del primo item:
  pubblica il totale autorevole e porta il job da `pending` a `running`. Se l'utente ha già
  annullato, i servizi escono subito senza processare nulla;
- `runs.js` mostra il pulsante Stop anche in stato `pending` — è esattamente la finestra in cui
  il job si bloccava, e prima lì il pulsante non c'era.

Verificato con Flask test client simulando il caso reale (primo item che non finisce mai):
la UI mostra **`0/73`** invece di `0/?`, con Stop disponibile. Verificato anche il tick iniziale
di entrambi i servizi e l'uscita pulita se il callback annulla.

> Nota: il sintomo "0/?" era *assenza di informazione*, non la causa del blocco. La causa
> (thread zombie + rate limiter) è nei fix 3–5.

#### Fix 3 — `G2` (commit dedicato)
Nuova `job_manager.force_error_jobs(where, params, error_msg)`: marca i job come `error`,
imposta `cancel_requested=1` **e segnala gli `stop_event`**, fuori dalla transazione DB.
Tutti e tre i percorsi che terminano un job dall'esterno ora la usano:
`_mark_stale_jobs`, `/health-check/reset-stale`, `/jobs/reset`.

Prima marcavano solo le righe: il worker restava vivo, continuava a chiamare l'LLM e a scrivere
risultati, competendo con il job che lo sostituiva. È il motivo per cui ogni nuovo tentativo
peggiorava la situazione.

Verificato: con un worker attivo, `POST /jobs/reset` lo ferma in **0.09s**; la riga risulta
`error` + `cancel_requested=1`; i tre percorsi passano tutti dalla nuova funzione.

> Effetto collaterale positivo: il reset ha ripulito anche il job orfano `eva_c95015f2b578`
> (run 51) segnalato nelle note operative. Resta `eva_aae4cd5f7081` (run 38), che verrà
> ripulito dal proprio reset o da `B3` quando la stale-detection coprirà anche `pending`.

#### Fix 4 — `G4` (commit dedicato)
`OllamaClient._watch_stop` attendeva su `stop_event.wait()` **senza timeout**: in una chiamata
andata a buon fine lo stop non scatta mai, quindi il thread restava parcheggiato per sempre —
un thread perso (più un client httpx trattenuto) per ogni chiamata LLM. Riscontro: 220 thread
nel processo, 214 in `futex_do_wait`.

Ora il watcher attende su **entrambi** gli eventi (`stop_event` con timeout 100ms in un ciclo su
`call_finished`), e il `finally` rilascia il watcher e fa `join(timeout=1.0)`.

Verificato: **30 chiamate → 0 thread residui** (prima: +30). Cancellazione pre-chiamata intatta.

> ⚠️ **Scoperta collaterale — nuovo item `G7` in `patch.md`**: confrontando pre/post fix con un
> server lento ho misurato che `client.close()` **non interrompe** una richiesta HTTP già in
> volo (30.13s pre-fix vs 30.20s post-fix: identico). Lo Stop quindi non abortisce davvero una
> chiamata LLM in corso, contrariamente a quanto affermano i commenti nel codice: si può
> attendere fino a 120s. È un difetto **preesistente**, non introdotto qui. `runner.py` ha già
> il pattern corretto (`_race_or_stop` + `task.cancel()`); va portato in `OllamaClient`.

#### Fix 5 — `G3` (commit dedicato)
Era l'**unico percorso dell'intero flusso Evaluate capace di bloccare in silenzio per ore**, ed
è la causa più probabile del blocco osservato. Quattro correzioni in `RateLimiter`:

1. **Attesa limitata** — nuova `RateLimitTimeout` + `LLM_MAX_WAIT_SEC` (env, default 300s):
   se l'attesa necessaria supera il tetto, la chiamata fallisce con un messaggio che dice
   *cosa* è saturo e *cosa fare*, invece di appendersi.
2. **Finestra giornaliera ancorata alla mezzanotte UTC**, non a `time.monotonic()` dell'avvio
   processo: l'attesa RPD ora corrisponde al reset reale della quota (3.3h) e non a 24h
   contate da un istante arbitrario.
3. **Loop infinito su prompt sovradimensionato**: se un singolo prompt supera da solo il budget
   TPM, `_minute_tokens + tokens > tpm_limit` resta vero anche dopo il reset → attesa eterna.
   Ora viene rilevato, loggato come ERROR e il controllo TPM viene saltato per quella chiamata.
4. **Logging completo**: warning all'ingresso in attesa (con causa e stima), progress ogni 15s,
   info allo sblocco. `evaluate_run` logga anche lo stato del budget in apertura.

`RateLimitTimeout` è **non ritentabile** in `_evaluate_single`: riprovare 3 volte × 3 item
avrebbe moltiplicato l'attesa fino a 45 minuti prima di arrendersi.

Verificato su 5 scenari unitari + end-to-end con budget saturo:
il job passa a `error` in **0.28s** con `total=73` e messaggio azionabile.

#### Fix 6 — `A4` (commit dedicato)
Il fix `-1` del 2026-07-24 dichiarava il sentinella escluso "OVUNQUE", ma tre punti erano
rimasti fuori — tutti e tre lato **visualizzazione**, per questo la UI mostrava numeri diversi
dagli export: `list_runs`, `get_run_summary`, e il ricalcolo lato client
(`_computeSummaryFromResults` + `_refreshRunListRowFromResults`).

Scarti reali sanati (6 run interessate):

| run | prima (sbagliata) | ora | scarto |
|---|---|---|---|
| 33 | 74.98 | 76.53 | +1.55 |
| 34 | 67.73 | 69.13 | +1.40 |
| 36 | 95.49 | 96.46 | +0.97 |
| 44 | 71.59 | 72.32 | +0.73 |
| 45 | 86.03 | 87.81 | +1.78 |
| 48 | 74.72 | 77.29 | **+2.57** |

Scelta semantica: **"Evaluated" continua a contare anche le valutazioni fallite** (sono state
tentate, non sono pending), mentre le medie le escludono. Per non lasciare la differenza
inspiegata, il riquadro metriche ora mostra un avviso *"N valutazioni non riuscite (−1):
escluse dalle medie"* con rimando a «Rivaluta metriche sospette». Nuovo campo
`invalid_eval_count` in `/summary`, coerente con la colonna «Eval invalide» del Digest AI.

Verificato: UI, `/summary` ed export coincidono ora su **tutte e 4 le metriche** per tutte e 6
le run (tolleranza pari all'arrotondamento a 3 decimali dell'export).

> ⚠️ I numeri già pubblicati nel Cap. 8 **non cambiano**: le 6 run della prima campagna hanno
> zero `-1`. Le run qui sopra sono successive.

#### Fix 11 — `D1-bis`: `top_k` allineato a 4 (commit dedicato)
Conseguenza diretta del fix `D1`. Ora che il parametro viene davvero trasmesso, il valore
dichiarato **deve** combaciare con la configurazione del retriever, altrimenti le nuove run
girerebbero a una profondità diversa da tutte le precedenti.

Verifica empirica prima di decidere: **2750 risposte riuscite su 31 run hanno tutte esattamente
4 contesti**, zero eccezioni, con doppia conferma dal conteggio delle `sources` nel
`raw_response`. Il RAG gira a top-K=4, coerentemente con la tesi (Cap. 5 Step 4, Cap. 7).

- `settings.default_top_k`: 8 → **4** (in `SCHEMA_SQL` e nella riga esistente del DB);
- fallback in `create_run`: 8 → 4;
- il modal «New Run» legge il default dalle impostazioni invece di un letterale hardcoded —
  proprio quel letterale aveva fatto divergere il valore dichiarato da quello reale;
- campo vuoto → decide il backend, niente default duplicato lato client.

**Etichette storiche allineate**: 31 run su 32 avevano evidenza empirica univoca (min = max = 4
contesti) e sono state corrette a `top_k=4`. Unica esclusa la run 24 (progetto di test, nessun
risultato riuscito → nessuna evidenza). Nessun `run_result` toccato: è solo un'etichetta che
ora dice il vero.

Verificato end-to-end: una nuova run nasce con `top_k=4` e invia `top_k=4` in entrambe le forme
di payload.

#### Fix 7 — `D1` (commit dedicato)
`top_k` veniva letto da `runs` e **mai trasmesso**: nessuno dei due payload lo conteneva.
Ora è incluso in entrambe le forme (`top_k` a root per l'OpenAI-compatible,
`{"message": ..., "top_k": N}` per la custom); se non impostato il payload resta identico a
prima, quindi nessuna regressione per endpoint esistenti.

**Prova del bug nei dati attuali** — tutte le run recenti dichiarano `top_k=8`, ma il RAG ha
restituito **sempre esattamente 4** contesti:

| run | top_k dichiarato | contesti restituiti (min/max/media) |
|---|---|---|
| 45–53 | 8 | 4 / 4 / 4.00 |

Nuovo `_check_top_k_honoured()` a fine run: inviare il parametro non dimostra che abbia avuto
effetto (un server con profondità fissa lo accetta e lo ignora, e la run resterebbe comunque
etichettata "top_k=N"). Confrontando i conteggi effettivi, ora il log dice esplicitamente se il
server lo ha ignorato. Verificato su 3 casi: server che ignora → **warning**; server che onora
→ info; conteggi variabili per corpus scarso → nessun falso allarme.

> ⚠️ **Da verificare alla prossima run reale**: se compare il warning, il tuo RAG non supporta
> `top_k` sul payload e va adeguato lato server — altrimenti i confronti su top_k restano
> non validi anche dopo questo fix. **Le run già esistenti in DB sono tutte etichettate
> `top_k=8` ma eseguite di fatto a profondità 4**: quel campo, negli export già prodotti, non
> è attendibile.

#### Fix 8 — `A1` (commit dedicato)
`_mark_run_complete()` scriveva `completed` incondizionatamente. Ora lo stato è **derivato** da
`run_results` tramite `resolve_run_completion_status()`:

| condizione | stato |
|---|---|
| qualche item `pending` (anche **deselezionato**) | `partial` |
| tutti posti, ma qualcuno in `error` | `completed_with_errors` |
| tutti posti e riusciti | `completed` |

Chiude anche il primo ToDo storico ("mostrare uno stato diverso da completed se non tutte le
domande sono state poste al RAG").

Contorno necessario, senza il quale il fix avrebbe peggiorato le cose:
- `runs.js` — il pulsante **Evaluate** era vincolato a `status === "completed"`: le run che ora
  diventano `partial`/`completed_with_errors` sarebbero rimaste **non valutabili**. Ora accetta
  tutti e tre gli stati chiusi (risolve anche metà di `E2`);
- `ui.js` — etichette leggibili («con errori», «parziale») con tooltip, invece della stringa
  grezza del DB;
- `main.css` — badge gialli via `--yellow-dim`/`--yellow` (nessun hex hardcoded, da guidelines),
  più `.status-cancelled` che mancava del tutto.

Verificato su 5 casi, incluso quello che aveva prodotto il bug di run 24 (pending deselezionati).

**Backfill storico eseguito** (approvato dall'utente): lo stato è un valore derivato, ricalcolarlo
non perde informazione e nessun `run_result` è stato toccato.
- run 24: `completed` → `partial` (3 domande mai poste)
- run 46: `completed` → `completed_with_errors` (47 errori su 100)

Run esaminate 32, corrette 2, residue etichettate male: **0**.

> ⚠️ Eventuali export già prodotti riportano ancora `"status": "completed"` per queste due run.

#### Fix 9 — `A2` (commit dedicato)
Il runner faceva **un solo tentativo** per domanda, mentre l'evaluator ne aveva già 3 più un
circuit breaker. È così che run 46 ha perso 47 item su 100 per dei 502 transitori.

- `_query_rag_with_retry()`: fino a 3 tentativi con backoff 2s/5s, interrompibile dallo Stop
  (`_interruptible_sleep`, niente attese non annullabili);
- `_is_retryable_error()`: i 4xx permanenti (404, 400…) **non** vengono ritentati — inutile
  aspettare 7s per un endpoint sbagliato. 408 e 429 sì, sono transitori;
- **circuit breaker**: dopo 3 domande consecutive fallite anche dopo i retry, l'esecuzione si
  ferma con un messaggio azionabile invece di macinare tutte le restanti a 60s di timeout.

Gli item non processati restano `pending`, quindi la run risulta `partial` (fix `A1`) ed è
**riprendibile** appena l'endpoint torna: nessun lavoro perso.

Verificato end-to-end (20 domande contro un endpoint sempre 502):

| | prima | ora |
|---|---|---|
| durata | fino a ~20 min | **1.6s** |
| item bruciati | 20 | **3** |
| item recuperabili | 0 | **17** (restano `pending`) |
| stato run | `completed` | `partial` |

Più 4 test sulla classificazione degli errori e 3 sul recupero da guasto transitorio.

#### Fix 10 — `A3` (commit dedicato)
`_scores_suspicious` trattava qualsiasi punteggio uniforme 0 o 1 come invalido e lo convertiva
in `-1`. Ma «tutti 0» è un esito **legittimo** (risposta sbagliata, contesti inutili): le 14
righe tutte-zero di maggio in DB lo dimostrano. Il codice scambiava un esito valido per un
errore di parsing e cancellava il dato.

Ridisegnata la separazione delle responsabilità:
- **`_evaluate_single`** restituisce ora *sempre* il punteggio realmente prodotto dal giudice.
  Fabbrica un `-1` **solo** quando il JSON è illeggibile dopo tutti i tentativi — che è il vero
  significato del sentinella;
- **`evaluate_run`** decide se fidarsi: davanti a un punteggio uniforme chiede un **secondo
  giudizio**. Se i due concordano è un esito reale e viene **accettato**; se differiscono vince
  il secondo. Prima il dato veniva buttato in entrambi i casi;
- `_scores_suspicious` è ora **consapevole del contesto**: quando i contesti non hanno testo,
  `_EVAL_PROMPT` *impone* `context_relevance=0` e `faithfulness=0`, quindi includerle rendeva
  sospetto proprio l'esito richiesto. In quel caso si guardano solo le due metriche libere.

Effetto collaterale: un `-1` non innesca più un secondo giro inutile (**3 chiamate LLM
risparmiate** per ogni item illeggibile), e il log non lo definisce più «accettato come valido».

Verificato: 9 casi unitari + 5 end-to-end che controllano *cosa finisce davvero nel DB* e
*quante chiamate LLM* costa ciascuno scenario.

> Le **10 righe `-1` già in DB** restano invariate: non le tocco d'ufficio. Se vuoi recuperarle,
> usa «Rivaluta metriche sospette» dalla UI — con la nuova logica molte torneranno a essere
> punteggi validi. Elenco per run nella sezione «Cosa rieseguire — Priorità 2».

#### Fix 12–13 — `B5` + `B4` (un commit)
**`B5`** — `get_run_jobs` ordinava per `created_at`, che ha granularità **al secondo**: due job
creati nello stesso secondo avevano ordine indefinito. I chiamanti si fidano che `jobs[0]` sia
il più recente (`run_progress` lo mostra, le route di cancel agiscono sul primo
running/pending), quindi l'ordine ambiguo mostrava o annullava **il job sbagliato**.
Ora `ORDER BY id`. Verificato: 5 job creati nello stesso secondo → 1 solo timestamp distinto,
ma l'ordine restituito è corretto.

**`B4`** — se il worker moriva con un'eccezione, la route chiamava `set_job_error` ma non
toccava `runs`: la run restava **`running` per sempre**, la UI nascondeva il pulsante Ask e il
poller ripartiva a ogni apertura, senza alcun percorso automatico di sblocco.
Nuova `runner.reconcile_run_status()`: riallinea usando il resolver di `A1`, e agisce **solo**
su run ancora `running` — uno stato deliberato come `cancelled` non va toccato. Il *perché* del
fallimento resta nell'`error_msg` del job; lo stato della run descrive **i dati**.
Usata nel gestore di eccezione di `execute_run` e nel reset di boot, che prima marcava
genericamente `error` senza guardare quante domande fossero riuscite.

#### Fix 14–16 — `B1` + `B2` + `B3` (un commit, sono accoppiati)
Vanno insieme per forza: includere `pending` nel guard **senza** sistemare la stale-detection
avrebbe bloccato per sempre le run con job orfani (es. `eva_aae4cd5f7081` su run 38, fermo in
`pending` dal 23/07).

**`B1`** — il guard era `any(status == 'running')`, sbagliato due volte: ignorava la finestra
`pending` (dal POST fino al primo item completato — fino a 60s) lasciando partire un **secondo
worker sulla stessa run**, ed essendo una lettura separata dalla scrittura era comunque soggetto
a race fra richieste simultanee.
Nuova `create_job_if_none_active()`: `INSERT ... SELECT ... WHERE NOT EXISTS` in **una sola
istruzione**, quindi SQLite serializza e ne passa esattamente uno.
Verificato: 2ª richiesta nella finestra `pending` → **409** (prima partivano 2 worker);
**5 richieste simultanee → 1×202 + 4×409**, un solo worker avviato.

**`B2`** — la staleness era dedotta dall'ultimo tick di *progresso*, quindi un job il cui singolo
item durava legittimamente più della soglia (attesa rate limiter, modello lento) veniva ucciso
da sano. È già successo: `eva_a472fd09d4c7` marcato «stale job» con `cancel_requested=0`.
Nuovi `touch_job()` / `start_job_heartbeat()` / `job_heartbeat()`: un thread batte ogni 30s
finché il worker vive, quindi la staleness misura **la liveness del worker, non la sua
velocità**. `touch_job` aggiorna solo job `pending`/`running`, così un battito tardivo non può
resuscitare un job già chiuso o annullato.
Applicato a esecuzione, valutazione **e** generazione domande.

**`B3`** — `_mark_stale_jobs` guardava solo `running`: un job il cui thread moriva prima del
primo tick restava `pending` **per sempre**, invisibile all'health-check e non rimosso da
`cleanup_old_jobs`. Ora copre anche `pending`, e il guard di `B1` chiama la stale-detection
prima di rifiutare, così un orfano non può bloccare la run.
Verificato: con un orfano dal 23/07 la nuova richiesta passa (**202**) e l'orfano viene chiuso.

#### Fix 17 — `C2`: ogni giudizio porta con sé la propria prova
Quattro colonne su `evaluations` (migrazione additiva; righe esistenti a `NULL`, per loro
l'informazione non è recuperabile): `raw_response`, `attempts`, `judge_temperature`,
`prompt_hash`.

`prompt_hash` merita una nota: il protocollo vieta di modificare `_EVAL_PROMPT` fra le run.
Registrarne l'impronta rende il vincolo **verificabile** invece che solo dichiarato — due run
con hash diversi non sono confrontabili, e ora si vede. Hash corrente: `f753d91c2da1`.

Introdotto il dataclass `Judgement`, che tiene i punteggi separati dai metadati di processo:
il confronto fra primo e secondo giudizio (`A3`) deve guardare **i punteggi**, non il testo
grezzo o il numero di tentativi, che differiscono sempre. Quando i due giudizi concordano
vengono conservate **entrambe** le risposte: la concordanza è la giustificazione del punteggio.

#### Fix 18 — `C3` + `C5`: causa reale dell'errore e storico per-item
**`C3`** — il tentativo OpenAI-compatible era in `except Exception: pass`, quindi l'errore
memorizzato era **sempre** quello del fallback `/api/chat`. Ora il messaggio riporta entrambe le
cause e `raw_response` contiene i due tentativi separati.

> ⚠️ **Regressione intercettata durante la verifica** — vale la pena ricordarla: includendo
> l'errore OpenAI nel messaggio, `_is_retryable_error` vedeva il `404` del path inesistente e
> classificava tutto come «errore client permanente», **disattivando i retry proprio sui 502
> transitori** che il fix `A2` deve intercettare. Sul RAG dell'utente — che espone solo
> `/api/chat` e risponde 404 sul path OpenAI — `A2` sarebbe stato **completamente
> neutralizzato**. Nuova `_decisive_error()`: la classificazione guarda l'errore del fallback
> custom, che è quello che determina davvero l'esito.

**`C5`** — tre colonne su `run_results`: `attempt_count`, `last_error`, `answered_at`.
`last_error` viene registrato **anche quando l'item alla fine riesce**: è l'unica prova che
quella risposta è costata dei retry, cioè che l'endpoint stava traballando.

#### Fix 19 — `C1` + `C4`: consuntivo del job e progresso onesto
**`C1`** — nuova colonna `async_jobs.params` (JSON) con **cosa il job doveva fare**: `mode`,
endpoint e `top_k` per l'esecuzione; `mode`, modello giudice, provider, temperatura e
`prompt_hash` per la valutazione. E `result_data` non contiene più solo `{"run_id": N}` ma il
**consuntivo reale**: `total`, `evaluated`, `skipped`, `failed_judgements`, `second_opinions`,
`cancelled`. Una run ripresa quattro volte con modalità diverse ora è ricostruibile.

**`C4`** — il `continue` sui fallimenti stava **prima** del `progress_callback`, quindi un job
che finiva con qualche item fallito restava a «8/10» pur essendo `done`, senza che da nessuna
parte risultasse il perché. Ora il progresso avanza sempre, e gli item saltati finiscono nel
consuntivo.

Verificato end-to-end su 5 item (1 normale, 1 uniforme confermato, 1 illeggibile, 2 normali):
progressione `(0,5,pending) → … → (5,5,done)` e
`result_data = {total:5, evaluated:5, skipped:0, failed_judgements:1, second_opinions:1}`.

**Decisione utente (2026-07-26)**: il cambio di regola di valutazione fra le due campagne
**non va documentato nella tesi**, perché le run verranno rieseguite con le regole finali.
Non riproporre la cosa in sessioni future — la nota metodologica nel Cap. 7 è stata
esplicitamente scartata.

---

## ToDos originali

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
