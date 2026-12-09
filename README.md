# RAG Tester

Framework web per testare sistemi RAG in modo metodologico e riproducibile.
![architettura](/doc/architettura.png)

## Setup

```bash
# 1. Installa dipendenze
pip install -r requirements.txt

# 2. Configura l'ambiente
cp .env.example .env
# Edita .env con i tuoi valori

# 3. Avvia
python run.py
# → http://localhost:5000
```

## Setup con Docker (alternativa)

```bash
# 1. Configura l'ambiente (se non già fatto)
cp .env.example .env
# Edita .env con i tuoi valori

# 2. Build + avvio
docker compose up -d --build
# → http://localhost:5000
```

Comandi utili:

```bash
docker compose logs -f      # segui i log del container
docker compose down         # ferma e rimuove il container
docker compose up -d --build   # rebuild dopo aver modificato codice/dipendenze
```

Note:
- **Dati persistenti**: `./data` è montata come volume nel container, quindi `rag_tester.db` sopravvive a `docker compose down` / rebuild. Va cancellata manualmente solo se si vuole ripartire da zero.
- **Cache delle dipendenze**: `requirements.txt` viene copiato e installato in un layer separato *prima* del codice applicativo, quindi un rebuild dopo una modifica al codice riusa il layer con i pacchetti già installati invece di riscaricarli (rebuild in pochi secondi anziché ~20s). Le dipendenze vengono riscaricate solo quando `requirements.txt` cambia.
- **Ollama sull'host**: se `LLM_PROVIDER=ollama`, `OLLAMA_BASE_URL` in `.env` è tipicamente `http://localhost:11434`, corretto per l'esecuzione nativa ma non per il container (dove `localhost` punta al container stesso). Il `docker-compose.yml` risolve automaticamente questo caso puntando a `http://host.docker.internal:11434`, senza bisogno di modificare `.env`. Se il tuo Ollama gira altrove, imposta `OLLAMA_BASE_URL_DOCKER` in `.env` per sovrascrivere questo default.
- **Un solo container**: il servizio non va scalato a più repliche — lo stato dei job asincroni (esecuzione run, valutazione), gli eventi di cancellazione e il buffer dei log del terminale in-app vivono in memoria di un singolo processo (vedi `app/services/job_manager.py` e `app/services/log_buffer.py`).

## Struttura

```
rag_tester/
├── app/
│   ├── __init__.py          # Flask app factory
│   ├── database.py          # SQLite schema + context manager
│   ├── routes/
│   │   ├── projects.py      # CRUD progetti e versioni
│   │   ├── dataset.py       # Golden dataset, upload docs, gen domande
│   │   ├── runs.py          # Test run: crea, esegui, valuta
│   │   └── settings.py      # Config globale (provider, modelli)
│   └── services/
│       ├── llm_client.py    # Abstraction Ollama / Google Gemini
│       ├── question_gen.py  # Generazione domande da documenti
│       ├── runner.py        # Query RAG endpoint, salva risultati
│       ├── evaluator.py     # LLM-as-judge scoring (4 metriche)
│       ├── exporter.py      # Export JSON nel formato legacy
│       └── doc_parser.py    # Parser documenti (md, txt, pdf)
├── data/
│   └── rag_tester.db        # SQLite (auto-creato)
├── run.py                   # Entry point
├── requirements.txt
└── .env.example
```

## Flusso di lavoro

### 1. Crea un progetto
- Nome, endpoint RAG, descrizione opzionale
- Puoi aggiungere versioni (v1, v2, ...) per tracciare evoluzioni del RAG

### 2. Carica documenti e genera il Golden Dataset
- Carica file `.md` o `.txt` (`.pdf` con `pypdf` installato)
- Genera domande automaticamente con l'LLM configurato
- Aggiungi / modifica domande manualmente
- Esporta il dataset in JSON compatibile con il formato legacy

### 3. Crea ed esegui una Run
- Ogni run registra: modello RAG, embedding, top_k, endpoint
- Progresso in tempo reale durante l'esecuzione
- Riprendibile: i risultati pending vengono completati senza ripartire da zero

### 4. Valuta
- Usa il pulsante "Evaluate" su una run completata
- LLM-as-judge calcola 4 metriche per ogni risposta (0-100)
- Dashboard con medie aggregate
- Esporta risultati in JSON (con o senza valutazioni)

## Provider LLM

Le impostazioni si configurano dall'interfaccia (⚙ Settings) o dal `.env`.

| Fase             | Setting key          |
|------------------|----------------------|
| Generazione QA   | `question_gen_model` |
| Evaluazione      | `evaluator_model`    |

Se i model override sono vuoti, si usa il modello di default del provider scelto.

## Aggiungere supporto PDF

```bash
pip install pypdf
```

Il parser è già implementato in `app/services/doc_parser.py`.

## Estendibilità

- **Nuovi formati documento**: aggiungi una funzione in `doc_parser.py` e registrala in `PARSERS`
- **Nuovi provider LLM**: estendi `llm_client.py` con una nuova classe e aggiornala in `get_llm_client()`
- **Script di confronto run**: file di confronto già implementato ma non integrato: l'integrazione avviene in `services/` senza toccare il resto

## Processo di ask

## Processo di valutazione
Nel file `evaluator.py` è presente la logiaca per la valutazione.
Il flusso è:

- Per ogni risultato di una run con `status = 'success'` **e non ancora valutato**, `evaluate_run` chiama `_evaluate_single`.
- Questa funzione costruisce un **prompt** (costante `_EVAL_PROMPT`) che contiene:
  - La query originale
  - La risposta attesa (golden answer)
  - La risposta generata dal RAG (`generated_answer`)
  - I contesti recuperati (`retrieved_contexts`), trasformati in testo (uno per riga). **Ora che hai popolato `retrieved_contexts`, questi vengono effettivamente passati come dati strutturati.**
- Il prompt viene inviato a un LLM “giudice” (scelto tramite le impostazioni: può essere Ollama o Google Gemini, con un modello specifico per l’evaluator).
- Il LLM deve restituire **unicamente un oggetto JSON** con quattro punteggi interi 0-100:
  - **answer_correctness**: quanto la risposta generata corrisponde a quella attesa.
  - **context_relevance**: quanto i contesti recuperati sono utili per rispondere alla domanda.
  - **faithfulness**: se la risposta generata è fedele ai contesti (non inventa cose).
  - **answer_relevance**: pertinenza e immediatezza della risposta rispetto alla query.
- I punteggi vengono poi salvati nella tabella `evaluations`.

In sintesi: **l’evaluator valuta la qualità della risposta generata e dei contesti recuperati**, e ora che hai i contesti nel DB, la valutazione della `context_relevance` e `faithfulness` sarà molto più accurata.

## Metriche disponibili
### metriche aggregate:

Model 	Correctness	Context Rel.	Faithfulness	Answer Rel. 	Avg Quality 	Avg Latency ↓ 	Avg Tok/s ↑ 	Avg Tokens 	Avg Ret.Score 	Avg N Retrieved

### Quality Analysis
- Quality Radar (avg by metric)
- Quality by Metric (bars)
- Quality per Question (line)
- Quality by Category (bars)

### Performance
- Latency vs Quality (per question)
- Tokens/s per question
- Average Latency (s) by run
- Average Tokens/s by run



### Per-Question Detail
| # | Query | qwen3.5:0.8b-q8_0 (Quality · Lat · Tps) | tripolskypetr/gemma4-uncens… (Quality · Lat · Tps) |
|---|---|---|---|


## Licenza

Copyright (C) 2026 Giuliano Ranauro. Distribuito con licenza [GNU AGPL v3.0](LICENSE): chi
modifica il codice e lo distribuisce, o lo offre come servizio in rete, deve rilasciare il codice
modificato con la stessa licenza.
