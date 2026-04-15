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
