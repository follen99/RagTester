# ToDos

## 🔧 Stato fix audit — branch `fixes` (avviato 2026-07-26)

Riferimento completo dei problemi: **`doc/patch.md`**. Qui si traccia solo l'avanzamento.
Ogni fix = un commit isolato, verificato prima di passare al successivo.

### Blocco 0 — Sbloccante

| # | ID | Descrizione | Stato |
|---|---|---|---|
| 1 | `H1` | `_seed_settings_from_env`: la scelta dei Settings da UI non deve essere sovrascritta da `.env` a ogni riavvio | ✅ **fatto** |
| 2 | `G1` | `total` del job scritto alla creazione → basta il sintomo "0/?" | ✅ **fatto** |
| 3 | `G2` | I 3 percorsi di reset devono segnalare lo `stop_event` (niente thread zombie) | ✅ **fatto** |
| 4 | `G4` | Leak di thread in `OllamaClient._watch_stop` (`Event.wait()` senza timeout) | ✅ **fatto** |
| 5 | `G3` | `RateLimiter`: logging dell'attesa, cap sul tempo massimo, telemetria | ✅ **fatto** |

### Blocco 1 — Correttezza dei dati (in corso)

| # | ID | Descrizione | Stato |
|---|---|---|---|
| 6 | `A4` | Sentinella `-1` escluso anche dalle medie di UI e `/summary` | ✅ **fatto** |
| 7 | `D1` | `top_k` va davvero inviato al RAG | ✅ **fatto** |
| 8 | `A1` | Stato reale della run (no `completed` con errori/pending) | ✅ **fatto** |
| 9 | `A2` | Retry + circuit breaker nel runner | ✅ **fatto** |
| 10 | `A3` | Revisione di `_scores_suspicious` | ✅ **fatto** |

### Blocchi successivi (non ancora iniziati)
- **Blocco 2 — Affidabilità job**: `B1` · `B2` · `B3` · `B4` · `B5`
- **Blocco 3 — Tracciabilità**: `C1` · `C2` · `C3` · `C4` · `C5`
- **Blocco 4 — UI e performance**: `E1`–`E5` · `F` indici · `G5` · `H2`
- **Nuovo da audit in corso**: `G7` lo Stop non interrompe la chiamata LLM in volo
  (portare il pattern `_race_or_stop` del runner dentro `OllamaClient`) — va con `E5`

### Note operative
- **2026-07-26** — Backup del DB pre-fix salvato in scratchpad di sessione (`rag_tester.db.bak`).
  Da rifare se si toccano schema o dati.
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
> punteggi validi.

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
