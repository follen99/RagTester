# Audit dei meccanismi "Ask" ed "Evaluate" — 2026-07-26

> Analisi approfondita dei processi di esecuzione run (**Ask**) e valutazione LLM-as-judge
> (**Evaluate**), con focus su controllo, tracciabilità e comportamento in caso di
> interruzione/ripresa. Nessuna modifica applicata: questo documento è solo l'audit.
>
> File analizzati: `app/services/runner.py`, `app/services/evaluator.py`,
> `app/services/job_manager.py`, `app/routes/runs.py`, `app/database.py`,
> `app/services/llm_client.py`, `app/static/js/views/runs.js`, `app/static/js/ui.js`.
>
> La versione precedente di questo file (documentazione dell'export "Digest AI",
> 2026-07-24) è recuperabile con `git show HEAD:doc/patch.md`.

---

## Evidenze raccolte dal DB reale (`data/rag_tester.db`)

I problemi elencati sotto **non sono teorici**: sono già materializzati nei dati.

| Riscontro | Dato reale |
|---|---|
| Run `completed` con item falliti | run **46** "nemotron 3 openrouter": `status=completed`, **47 errori su 100** (tutti `502 Bad Gateway`) |
| Run `completed` con item mai eseguiti | run **24**: `status=completed`, **3 pending** |
| Sentinelle `-1` in `evaluations` | **10 righe** |
| Valutazioni tutte-zero legittime (mag. 2026, precedenti a `_scores_suspicious`) | **14 righe** → prova che "tutti 0" è un esito reale, non un errore di parsing |
| Job `evaluation` bloccati in `pending` per sempre | **2** (dal 2026-07-23 e dal 2026-07-26), invisibili all'health-check |
| Indice su `run_results.run_id` | **assente** → `EXPLAIN QUERY PLAN` dà `SCAN rr` su 2805 righe, a ogni tick del poller (1.5s) |

---

## A. Bug critici (perdita o corruzione di dati)

### A1. `_mark_run_complete()` è incondizionato
`runner.py:245-248`, `runner.py:298`

Il loop processa solo gli item con `status='pending' AND is_selected=1`, poi marca la run
`completed` a prescindere dall'esito. Conseguenze:

- item `pending` ma **deselezionati** → run "completed" con domande mai poste al RAG (run 24);
- item finiti in `error` → run "completed" comunque (run 46: 47% di errori);
- se tutti gli item selezionati sono già falliti, un ri-lancio trova `pending` vuoto ed entra
  nel ramo `if not pending` → ri-marca `completed` immediatamente.

Manca uno stato intermedio (`completed_with_errors` / `partial`). È il primo punto di
`doc/todos.md`, mai risolto.

### A2. Nessun retry né circuit-breaker nel runner
`runner.py:262-268`

`_query_rag` fa **un solo tentativo** per item. Asimmetria evidente con l'evaluator, che ha
3 tentativi (`evaluator.py:203`) *e* `_MAX_CONSECUTIVE_FAILURES` (`evaluator.py:24`).

Con un backend che restituisce 502 transitori, **47 item sono stati bruciati definitivamente**
invece di essere ritentati, e la run ha continuato a martellare un endpoint di fatto morto per
tutte le domande restanti (fino a 60s di timeout ciascuna).

### A3. `_scores_suspicious()` distrugge valutazioni legittime
`evaluator.py:145-158`, `evaluator.py:221-228`

Considera "sospetto" qualsiasi punteggio uniforme 0 o 1 e lo converte in `-1` (= dato mancante).
Ma:

- una risposta completamente sbagliata senza contesti utili **è** legittimamente `0/0/0/0` — le
  14 righe di maggio in DB lo dimostrano;
- il ramo `context_note` (`evaluator.py:176-186`) **istruisce esplicitamente** il giudice a
  impostare `context_relevance=0` e `faithfulness=0`. Se anche `answer_correctness` e
  `answer_relevance` sono legittimamente 0, il risultato viene invalidato dallo stesso codice
  che l'ha richiesto.

Il codice sta scambiando un esito valido per un errore di formato, e cancellando il dato.

### A4. Il fix `-1` del 2026-07-24 è incompleto
`runs.py:86`, `runs.py:845`, `runs.js:982-985`

La patch precedente dichiarava il `-1` escluso "OVUNQUE", ma tre punti sono stati saltati:

- `list_runs` → `AVG(CASE WHEN rr.status='success' THEN e.answer_correctness END)`, senza `>= 0`;
- `get_run_summary` → `AVG(answer_correctness)` nudo;
- `_computeSummaryFromResults` (frontend) → filtra solo `v != null`, non `v >= 0`.

**Risultato: le metriche mostrate a schermo non coincidono con quelle esportate.**

---

## B. Concorrenza e stato dei job

### B1. Il guard anti-doppia-esecuzione ignora lo stato `pending`
`runs.py:180` (execute), `runs.py:277` (evaluate)

```python
if any(j["status"] == 'running' for j in existing):
```

`create_job()` inserisce con `status='pending'` (`job_manager.py:83-86`), e la transizione a
`running` avviene solo al **primo tick di progresso**, cioè dopo la prima risposta del RAG (fino
a 60s). In quella finestra un secondo POST `/execute` supera il controllo e avvia **un secondo
thread sulla stessa run**: doppie query al RAG, latenze falsate, scritture concorrenti sugli
stessi `run_results`.

Incoerenza interna: `cancel_run` (`runs.py:263-267`) documenta esplicitamente questa finestra
`pending` e la gestisce; il guard di `execute` no. Manca inoltre qualsiasi lock atomico: due
richieste simultanee superano entrambe il controllo.

### B2. `_mark_stale_jobs` può marcare come errore un job ancora vivo
`job_manager.py:51-75`

Marca `error` ogni job `running` senza heartbeat da 15 minuti. Ma il rate limiter
(`llm_client.py:155-180`) può attendere **fino a un giorno** su un limite RPD, e un singolo item
lento supera facilmente i 15 minuti. Scenario concreto:

1. job vivo marcato `error` → il poller mostra il toast d'errore e si ferma;
2. il thread continua a scrivere risultati in background;
3. il guard di B1 ora vede `error` → un nuovo `/execute` in modalità `overwrite` **azzera
   `run_results` sotto i piedi del worker vivo** (`runs.py:188-192`), che poi ci riscrive sopra
   righe che l'utente aveva appena resettato.

### B3. Job `pending` orfani immortali
`job_manager.py:56`, `runs.py:38-41`

`_mark_stale_jobs` filtra `status = 'running'`; anche `/health-check` guarda solo `'running'`.
Un job il cui thread muore prima del primo tick resta `pending` **per sempre**: invisibile
all'health-check, non rimosso da `cleanup_old_jobs` (che tratta solo `done/error/cancelled`), e
`cancel_evaluate` continuerà a rispondere `"cancelling"` all'infinito. Ce ne sono 2 in DB.

### B4. Eccezione nel worker → `runs.status` resta `running` per sempre
`runs.py:251-252`

Il blocco `except` chiama `set_job_error()` ma non tocca la tabella `runs`. La run resta
`running`: nella UI il pulsante Ask sparisce (`runs.js:825`), il poller riparte a ogni apertura
del dettaglio, e l'unico rimedio è "Emergency Reset Jobs" — che però agisce solo su
`async_jobs`, non su `runs`.

### B5. `ORDER BY created_at DESC` con granularità al secondo
`job_manager.py:174`, `job_manager.py:179`

`created_at` usa `strftime('%Y-%m-%dT%H:%M:%SZ')`. `run_progress` prende `jobs[0]`
(`runs.py:395-396`): due job creati nello stesso secondo hanno ordinamento indefinito → la UI
può mostrare il progresso del job sbagliato. Va usato `ORDER BY id DESC`.

---

## C. Tracciabilità — il problema principale

Oggi, dopo un'interruzione e una ripresa, **non è ricostruibile cosa sia successo**.

### C1. `async_jobs` non registra nulla di semantico
Non salva la `mode` (`resume` / `append` / `overwrite` / `selected`), non salva quali
`result_ids` erano il target, non salva lo snapshot dei settings usati, e `result_data` contiene
solo `{"run_id": N}` — nessun conteggio di riusciti / falliti / saltati.
Una run ripresa 4 volte con modalità diverse è indistinguibile da una eseguita in un colpo solo.

### C2. La risposta grezza del giudice non viene mai persistita
`evaluator.py:209`

Viene solo loggata nel ring-buffer in memoria (e l'etichetta dice "Ollama raw response" anche
quando il provider è Gemini). Quando si trova un `-1` o un punteggio anomalo **non c'è modo di
verificarlo**. Mancano `raw_judge_response`, `attempts`, `judge_temperature`, versione del
prompt. Nella tabella `evaluations` esiste solo `evaluator_model`.

Per una tesi che difende metodologicamente un LLM-as-judge, questo è il gap più grave.

### C3. `_query_rag` maschera l'errore reale
`runner.py:96-133`

Il tentativo OpenAI-compatible è avvolto in `except Exception: pass`. L'errore memorizzato è
**sempre** quello del fallback `/api/chat`. I 47 errori di run 46 dicono "502 su `/api/chat`" ma
la causa reale sul path `/v1/chat/completions` è persa.

Peggio: se l'endpoint OpenAI risponde 200 con uno schema inatteso, il `KeyError` su
`data["choices"][0]["message"]["content"]` viene inghiottito e il problema (mismatch di schema)
diventa indistinguibile da un endpoint irraggiungibile.

### C4. Il progresso si blocca sui fallimenti
`evaluator.py:318`

Il `continue` sul fallimento avviene **prima** di `progress_callback` (riga 345). Se gli ultimi 2
item di 10 falliscono, il job termina `done` con `progress=8/10`. La barra resta all'80% e non
viene registrato da nessuna parte il perché.

### C5. Nessuno storico per-item
`run_results` ha un solo slot per risultato: ogni riesecuzione sovrascrive. Non esistono
`attempt_count`, `last_error`, `answered_at`. È impossibile sapere se una risposta viene dal
primo tentativo o dal quarto.

---

## D. Validità scientifica

### D1. `top_k` non viene mai inviato al RAG
`runner.py:233`

```python
top_k = run["top_k"] or 8   # letto e mai più usato
```

I payload (`runner.py:84-88` e `runner.py:118`) non lo contengono. Il valore viene comunque
salvato nei metadati della run e stampato nei report (`benchmark_report.py:1303`,
`exporter.py:100`).

**Confrontare "top_k=3 vs top_k=10" produce oggi due run identiche etichettate diversamente** —
un risultato non solo sbagliato, ma pubblicabile per errore. È il punto 1 di `doc/todos.md`.

### D2. `output_token_count` è un conteggio di parole
`runner.py:278` → `len(answer.split())`. Alimenta la metrica "Avg Tok/s" del Digest AI.
La risposta OpenAI-compatible espone `usage.completion_tokens` dentro `raw_response`, ignorato.

### D3. `_coerce_score` è ambiguo sulla scala 0-1
`evaluator.py:133-139`

`1.0` (float) → 100; `1` (int) → 1. Stesso significato semantico, due esiti opposti, e il secondo
fa scattare `_scores_suspicious` (vedi A3). Il ramo per le stringhe (riga 136) è di fatto codice
morto, perché `json.loads` restituisce già un float.

### D4. Classificazione dell'errore fragile
`runner.py:279` → `status = "error" if answer.startswith("ERROR")`.
Una risposta legittima del RAG che inizia con "ERROR" viene marcata errore; una risposta vuota
(`""`) viene marcata `success`.

---

## E. Frontend: ripresa e visibilità

### E1. Il poller di evaluation non viene mai ripristinato
`runs.js:858`

```js
if (isRunning && !options.skipPollerStart) _startRunPolling(pid, rid);
```

Non esiste l'equivalente per l'evaluation. Avviando una valutazione e ricaricando la pagina (o
cambiando tab), **il job continua lato server ma la UI non lo mostra più e non lo riaggancia
mai**. `openRunDetail` non interroga nemmeno `/progress` per sapere se un job eval è attivo.

### E2. Il pulsante Evaluate compare solo se `run.status === "completed"`
`runs.js:826`

Una run `cancelled` o `error` con decine di risposte valide **non è valutabile dalla UI**.
Combinato con B4 (run bloccata su `running`), l'utente resta senza via d'uscita.

### E3. Lo stato dell'evaluation è invisibile nella lista run
`refreshRunsList` mostra `statusBadge(r.status)`, cioè lo stato dell'*esecuzione*. Una
valutazione in corso non appare da nessuna parte nella tabella "Test Runs".

### E4. `poll()` non ricontrolla `stopped` dopo l'await
`ui.js:69-73`

Un tick già in volo quando si chiama `.stop()` completa comunque e può invocare
`openRunDetail` / `refreshRunsList`, sovrascrivendo ciò che l'utente ha appena fatto. È una
delle fonti dello scatto/jank dell'interfaccia.

### E5. `cancelJob` assume che l'annullamento sia concluso dopo 1.5s
`runs.js:785`

Con una chiamata LLM in volo (timeout 120s) l'annullamento reale arriva molto dopo, e la UI
mostra uno stato stantio senza più alcun poller attivo.

---

## F. Debito tecnico

- **Indici mancanti.** Nessun indice su `run_results(run_id)` né `(run_id, status)`.
  Verificato: `EXPLAIN QUERY PLAN` → `SCAN rr` su 2805 righe, eseguito da `/progress` **ogni
  1.5s** più `get_run` e `list_runs`. Causa diretta della lentezza dell'interfaccia.
- **Nessun `busy_timeout` esplicito né retry su `database is locked`** (`database.py:14-28`).
  Con runner + evaluator + poller concorrenti su WAL, un lock timeout fa abortire l'intero job
  con un errore criptico.
- **`inspect.signature` difensivo inutile** (`runs.py:235-240`, `runs.py:336-340`): entrambe le
  funzioni accettano già `stop_event`. Complessità morta che maschera eventuali errori di firma.
- **`_race_or_stop`** (`runner.py:144`): `loop = asyncio.get_event_loop()` assegnato e mai usato,
  e `get_event_loop()` è deprecato in contesto async.
- **`_get_hardware_info`** (`runner.py:38-42`): `cpu_model` assegnato due volte, la prima con
  `psutil.cpu_freq().max` (una frequenza, non un modello), con il commento "not ideal" lasciato
  nel codice.
- **`evaluate_run` ignora il parametro `mode`**: la semantica overwrite è implementata come
  DELETE preventivo nella route (`runs.py:291-299`). Funziona, ma la logica di business vive
  nella route, contro `doc/guidelines.md`.
- **`runs.js` usa `fetch()` diretto** in `executeRun`, `startEvaluation`, `cancelJob`,
  `exportRunData`, `_checkBootHealth`, `clearResultEvaluation`, `clearResultGeneratedAnswer`,
  `removeResultFromRun` — **violazione esplicita** della regola "No raw `fetch()` in view files"
  di `doc/guidelines.md`, nonostante `API.executeRun` / `API.evaluateRun` esistano già in
  `api.js`.

---

## G. Evaluation bloccata su "0/?" — audit dedicato (2026-07-26)

> Segnalazione utente: *"sto provando a fare l'evaluate di una run, ma rimane fermo su 0/?
> (non mostra nemmeno il numero di elementi rimanenti). Il terminale non mostra nulla."*
>
> Il sintomo è riproducibile e **completamente spiegato** dal codice. Ricostruzione forense
> dal DB, run **51** (`phi3.5:3.8b`, 100 risultati `success`, 73 ancora da valutare):

| Ora | job_key | Esito | Progresso | `cancel_requested` |
|---|---|---|---|---|
| 19:04 → 19:17 | `eva_d608a73c9af2` | `cancelled` (dall'utente) | 58/100 | 1 |
| 19:36 → 19:52 | `eva_a472fd09d4c7` | `error` — **"stale job: no heartbeat"** | 27/100 | **0** |
| 19:55 | `eva_3ef80b3ca279` | `error` — "force reset by user" | 0/0 | 1 |
| 20:00 | `eva_df2cfd825338` | `error` — "force reset by user" | 0/0 | 1 |
| 20:06 | `eva_c95015f2b578` | **`pending` — mai avanzato** | 0/0 | 0 |

Contesto di processo verificato: **PID 409335 attivo da 2 giorni e 1 ora**, **220 thread OS**
(214 bloccati in `futex_do_wait`), ultima riga scritta in `evaluations` alle **19:37:30** —
oltre 45 minuti di silenzio totale mentre il job risulta `pending`.
Settings attivi: `llm_provider=google`, `llm_rpm=15`, `llm_tpm=250000`, `llm_rpd=500`.

### G1. `total` non viene mai scritto prima del primo item — causa diretta di "0/?"
`job_manager.py:83-86`, `evaluator.py:286`, `runs.js:755`

`create_job()` inserisce `progress=0, total=0`. Il campo `total` viene popolato **solo** da
`update_job_progress()`, chiamato **solo** da `progress_callback`, che scatta **solo dopo il
completamento del primo item**. Il frontend rende `${prog.done || 0}/${prog.total || "?"}` → **`0/?`**.

`evaluate_run` conosce `len(pending)` già a `evaluator.py:286` (73 item) e non lo registra da
nessuna parte. Stesso difetto in `runner.py:253`.

**Conseguenza**: `0/?` non è un errore, è il comportamento normale per tutta la durata del primo
item — e diventa permanente se il primo item non finisce mai. L'utente non ha alcun modo di
distinguere "sta lavorando" da "è bloccato". Combinato con **C4** (il progresso non avanza sui
fallimenti), `0/?` è anche l'esito finale se i primi item falliscono tutti.

**Fix minimo**: scrivere `total` in `create_job()` o emettere un tick `0/total` prima del loop.

### G2. I tre percorsi di "reset" non segnalano mai lo `stop_event` → thread zombie
`runs.py:366-387` (`/jobs/reset`), `runs.py:46-67` (`/health-check/reset-stale`),
`job_manager.py:51-75` (`_mark_stale_jobs`)

Tutti e tre eseguono **solo una `UPDATE` su `async_jobs`**. Nessuno chiama
`signal_stop_event()`, che è l'unico meccanismo che ferma davvero il worker
(`job_manager.py:41-45`). Confronta con `cancel_evaluate` (`runs.py:359-362`), che lo fa
correttamente.

**Conseguenza**: "Emergency Reset Jobs" e la stale-detection **marcano il job come chiuso nel DB
ma lasciano il thread vivo**, che continua a chiamare l'LLM e a scrivere in `evaluations`.
Il DB lo conferma: `eva_a472fd09d4c7` è `error`/"stale job" con `cancel_requested=0` — nessuno
ha mai chiesto il suo stop.

L'utente ha premuto "Emergency Reset" due volte (19:55, 20:00): quei thread, più quello ucciso
dalla stale-detection, sono **potenzialmente ancora vivi e in competizione** con il job nuovo
sullo stesso rate limiter e sulle stesse righe di `run_results`. È il motivo per cui ogni nuovo
tentativo peggiora la situazione invece di risolverla.

### G3. `RateLimiter`: singleton di processo che può attendere fino a 24h in totale silenzio
`llm_client.py:125-191`

Tre difetti che si combinano:

1. **È un singleton di modulo** (`_rate_limiter = RateLimiter()`, riga 191) condiviso da
   *tutti* i job, *tutti* i provider e *tutti* i thread zombie di G2. Non esiste isolamento
   per job né equità: un job nuovo può essere affamato dai thread vecchi.
2. **I contatori sono ancorati all'avvio del processo**, non al calendario:
   `self._day_start = time.monotonic()` nel costruttore. Con `rpd=500`, una volta esauriti i 500
   il calcolo è `wait_seconds = (self._day_start + 86400) - now` → **attesa fino a 24 ore**,
   dentro un `while True` (riga 155). Il contatore non si azzera mai per cancellazione o errore
   di un job: le 58 + 27 valutazioni precedenti, più tutti i retry di `_evaluate_single`
   (fino a 3) e le rivalutazioni "sospette" (×2), hanno consumato la quota.
3. **Zero logging.** In tutto il percorso di attesa non c'è una sola `logger.*`. Il thread
   risulta vivo, il job resta `pending`, il terminale UI non mostra nulla — esattamente il
   sintomo riportato.

**È il solo percorso dell'intero flusso Evaluate che può bloccare in silenzio per ore.** Tutti
gli altri sollevano un'eccezione entro pochi minuti e vengono loggati: `httpx` timeout 120s
(`llm_client.py:251`), deadline Gemini 120s (`llm_client.py:357-363`), SQLite busy 5s.

> **Nota di onestà metodologica**: non è stato possibile allegare un profiler al processo
> (`py-spy` non installato) per provare *direttamente* su quale riga sia fermo il thread.
> La conclusione è per esclusione, ma tutte le altre ipotesi sono state escluse positivamente.
> Verifica definitiva: `pip install py-spy && py-spy dump --pid 409335`.

### G4. Leak di thread: un thread perso per ogni chiamata Ollama
`llm_client.py:252-265`, `llm_client.py:300-305`

```python
def _watch_stop():
    if stop_event:
        stop_event.wait()        # ← attesa SENZA timeout
        client.close()
```

Il watcher esce **solo** se `stop_event` scatta. In una chiamata andata a buon fine lo
`stop_event` non scatta mai → **il thread resta bloccato per sempre** su `Event.wait()`,
trattenendo anche il riferimento al client httpx chiuso. Il commento a riga 305
("*daemon — no need to join; it exits with the process*") documenta il leak come se fosse
accettabile: con un processo che vive giorni, non lo è.

Riscontro diretto: **220 thread, di cui 214 in `futex_do_wait`** — la firma esatta di
`Event.wait()`. Va usato `stop_event.wait(timeout=...)` in un ciclo, oppure un `finally` che
setta un event locale di terminazione.

Analogo, più lieve, in `GeminiClient.generate` (`llm_client.py:354-363`): al `TimeoutError` il
thread `_call` resta vivo dentro la chiamata SDK.

### G5. Perché "il terminale non mostra nulla"
Il log buffer (`log_buffer.py`) e il livello INFO (`run.py:8-11`) sono configurati
correttamente: il problema non è la cattura dei log, è che **non c'è nulla da catturare**.
`RateLimiter.consume` non logga (G3), e `evaluate_run` emette la sua prima riga informativa
(`evaluator.py:284`) *prima* del loop — quindi è già scorsa via dal buffer se il terminale è
stato aperto dopo, dato che `/api/logs` serve solo le entry con `seq > since`.

Manca completamente una telemetria di attesa: nessun log su "in attesa del rate limiter",
nessun campo `waiting_reason` in `async_jobs`, nessun heartbeat che distingua
"bloccato" da "lento".

### G7. Lo Stop non interrompe davvero una chiamata LLM in volo *(emerso durante il fix G4)*
`llm_client.py:252-265`, `runs.py:269`, `runs.py:361`

`OllamaClient._watch_stop` chiama `client.close()` quando scatta lo `stop_event`, e i commenti
nel codice affermano che questo *"closes the httpx client immediately"* e *"unblock any
in-flight HTTP call"*. **Non è vero.** `httpx.Client.close()` chiude il connection pool ma **non
sblocca una lettura già in corso su un altro thread**: il worker resta fermo finché il server non
risponde o finché non scade il timeout httpx (120s).

Misurato con un server lento (risposta a 30s) e Stop premuto dopo 1s:

| Versione | Esito |
|---|---|
| Codice originale | `StopIteration` dopo **30.13s** |
| Con il fix G4 | `StopIteration` dopo **30.20s** |

Il comportamento è quindi **preesistente al fix G4** (che è neutro sulla cancellazione), ma è un
difetto reale: il messaggio UI *"Stop inviato — attendi completamento operazione corrente…"*
può significare fino a 120 secondi di attesa, e `cancelJob` intanto ha già spento il poller
(**E5**), lasciando la UI cieca.

Da notare che `runner.py` **ha già il pattern corretto**: `_race_or_stop` (`runner.py:136-164`)
usa un task asyncio e `task.cancel()`, che interrompe davvero la lettura del socket. È il client
LLM, basato su thread, a non avere un equivalente.

**Fix proposto** (non incluso nel Blocco 0): allineare `OllamaClient` al pattern del runner —
client asincrono + cancellazione del task, oppure richiesta in streaming con controllo dello
`stop_event` tra i chunk. Per `GeminiClient` il limite è nell'SDK e resta non risolvibile
lato nostro: lì l'unica leva è il deadline già presente.

### G6. Interazione tossica con la stale-detection (B2)
Il job delle 19:36 è stato ucciso da `_mark_stale_jobs` dopo 15 minuti senza tick. Ma se il
worker è in attesa sul rate limiter (G3), **15 minuti di attesa sono uno scenario previsto**,
non un crash. Il risultato è che la stale-detection **uccide sistematicamente proprio i job
rallentati dal rate limiting** — e per di più senza fermare il thread (G2). B2 non è teorico:
è già successo, ed è documentato nella riga `eva_a472fd09d4c7` del DB.

---

## H. La scelta del provider nei Settings non viene mantenuta

> Segnalazione utente: *"se nelle impostazioni da UI seleziono 'gemini' invece che il default
> definito nel file .env, vorrei che questa scelta rimanesse (deve essere salvata)."*

### H1. `_seed_settings_from_env` ha la condizione di guardia invertita
`app/__init__.py`, funzione `_seed_settings_from_env`

Il salvataggio da UI **funziona correttamente**: `PUT /api/settings/`
(`routes/settings.py:27-42`) scrive con un `ON CONFLICT DO UPDATE` corretto. Il problema è che
**a ogni avvio dell'app il valore viene sovrascritto da quello di `.env`**:

```python
defaults = {"google_model": "gemini-2.0-flash"}   # ← un solo elemento
...
current = existing.get(db_key, "")
if current and current != defaults.get(db_key, current):   # ← BUG
    continue
```

Quando `db_key` **non è** in `defaults`, il fallback di `.get()` restituisce `current` stesso,
quindi il confronto `current != current` è **sempre `False`**: la guardia non scatta mai e il
valore di `.env` vince sempre.

Dimostrazione eseguita:

| Chiave | Valore DB | Valore .env | Esito reale |
|---|---|---|---|
| `llm_provider` | `google` | `ollama` | **SOVRASCRIVE con env** |
| `ollama_model` | scelto da UI | valore env | **SOVRASCRIVE con env** |
| `google_model` | `models/gemini-3.1-flash-lite-preview` | `gemini-2.0-flash` | PRESERVA ✅ |

`google_model` è l'**unica** chiave protetta, perché è l'unica presente in `defaults`.
Vengono quindi resettati a ogni riavvio: `llm_provider`, `ollama_base_url`, `ollama_model`,
`ollama_embed_model`, `google_api_key`, `llm_tpm`, `llm_rpm`, `llm_rpd`.

**Fix**: rimuovere il fallback → `defaults.get(db_key)`. Con `None` come default, un valore già
impostato dà `current != None → True` e la guardia scatta correttamente; una chiave ancora al
valore di fabbrica continua a essere seedata da `.env` come previsto.

Da valutare con l'utente, come miglioria successiva: rendere esplicita la semantica di `.env`
(solo bootstrap al primo avvio) tramite un flag `settings.seeded=1`, così da eliminare
l'ambiguità "chi vince tra .env e UI".

### H2. Interazione bloccante tra i due problemi
Il rimedio immediato per **G** (thread zombie + rate limiter saturo) è **riavviare il processo**,
che azzera i contatori in memoria e libera i 214 thread. Ma il riavvio fa scattare **H1**, che
riporta `llm_provider` a `ollama` e sovrascrive i modelli scelti da UI.

**Oggi l'utente non può risolvere il problema 1 senza subire il problema 2.** Per questo H1 va
corretto *prima* o *insieme* a G — o, come workaround temporaneo, si allinea `.env` ai valori
desiderati (`LLM_PROVIDER=google`) prima di riavviare.

---

## Priorità di intervento

### Blocco 0 — Sbloccante, da fare per primo
`H1` guardia di seeding invertita (1 riga; senza questo non si può nemmeno riavviare in
sicurezza) · `G2` i reset devono segnalare lo `stop_event` · `G1` scrivere `total` alla
creazione del job · `G3` rate limiter: logging dell'attesa, cap sul tempo massimo, scoping
per-job · `G4` fix del leak di thread in `_watch_stop`

> **Workaround immediato, prima del fix**: allineare `.env` (`LLM_PROVIDER=google`) e riavviare
> il processo 409335. Il riavvio azzera il rate limiter in memoria, elimina i thread zombie e
> sblocca l'evaluation. Il job `eva_c95015f2b578` va poi ripulito a mano
> (`UPDATE async_jobs SET status='error' WHERE job_key='eva_c95015f2b578'`), perché nessun
> percorso automatico tocca i job in stato `pending` (vedi **B3**).

### Blocco 1 — Correttezza dei dati (prima di generare altri numeri per la tesi)
`A1` stato reale della run · `A2` retry + circuit breaker nel runner · `A3` revisione di
`_scores_suspicious` · `A4` chiusura del `-1` nei 3 punti mancanti · `D1` invio effettivo di `top_k`

> **Nota**: `A1` + `A2` + `D1` insieme implicano che run 46 e qualsiasi confronto su `top_k`
> **non sono utilizzabili come risultati** allo stato attuale.

### Blocco 2 — Affidabilità dei job
`B1` guard che include `pending` + lock atomico · `B2`/`B3` stale-detection che copre `pending`
senza uccidere job lenti · `B4` riallineamento di `runs.status` in caso di eccezione ·
`B5` `ORDER BY id`

### Blocco 3 — Tracciabilità
`C1` arricchimento di `async_jobs` (mode, target, conteggi, snapshot settings) ·
`C2` persistenza della risposta grezza del giudice + numero di tentativi ·
`C3` conservazione dell'errore del primo tentativo · `C4` progresso corretto sui fallimenti ·
`C5` storico per-item

### Blocco 4 — UI e performance
`E1`/`E2`/`E3` ripresa e visibilità dell'evaluation · `F` indici su `run_results` ·
`E4` fix di `poll()` · `E5` feedback di annullamento basato sullo stato reale ·
`G5` telemetria di attesa (log + `waiting_reason` in `async_jobs`) ·
`H2`/`H1-bis` semantica esplicita `.env` vs UI (flag `settings.seeded`)

> **Nota su B2**: la stale-detection va corretta insieme a `G3`/`G6`. Finché il rate limiter può
> attendere legittimamente più di 15 minuti, qualsiasi soglia di heartbeat fissa continuerà a
> uccidere job sani. La soglia va confrontata con un heartbeat emesso *durante* l'attesa, non
> con l'ultimo item completato.
