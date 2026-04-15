```markdown
# TASK: Refactoring "Generazione Domande" (RAG Testing System)

## Obiettivo
Migliorare il motore di generazione del Golden Dataset aggiungendo la selezione di "Flavors" (categorie con prompt personalizzati), la gestione CRUD di categorie custom globali, e la prevenzione di domande duplicate tramite l'iniezione del contesto storico.

---

## 🛠️ Modifiche Richieste per File

### 1. `app/database.py` (Schema DB)
Aggiungi una nuova tabella per le categorie (condivisa tra i progetti) in `SCHEMA_SQL`:
```sql
CREATE TABLE IF NOT EXISTS question_categories (
    name            TEXT PRIMARY KEY,
    description     TEXT NOT NULL,
    prompt_template TEXT NOT NULL,
    is_builtin      INTEGER DEFAULT 0
);

INSERT OR IGNORE INTO question_categories (name, description, prompt_template, is_builtin) VALUES
    ('standard', 'Domande dirette e chiare basate sui fatti principali.', 'Genera domande fattuali e dirette sulle informazioni principali del testo.', 1),
    ('edge_case', 'Domande su dettagli minori o casi limite.', 'Genera domande su eccezioni, note a piè di pagina, limiti o casi particolari menzionati nel testo.', 1),
    ('adversarial', 'Domande trabocchetto o che richiedono deduzione logica.', 'Genera domande complesse, che richiedono ragionamento multi-step o che sfidano apparenti contraddizioni nel testo.', 1),
    ('factual', 'Estrazione di dati esatti, numeri o date.', 'Genera domande la cui risposta è un numero esatto, una data, un nome proprio o una statistica precisa.', 1);
```

### 2. `app/routes/settings.py` (API Globali per le Categorie)
Aggiungi un Blueprint o delle nuove rotte API per gestire le `question_categories` (GET tutte, POST per aggiungere, PUT per modificare, DELETE per eliminare). 
*Vincolo:* Il backend deve impedire la modifica o l'eliminazione se `is_builtin == 1`.

### 3. `app/services/question_gen.py` (Prompt & Iniezione Contesto)
Modifica la funzione `generate_questions_from_document` per accettare due nuovi parametri: `category_prompt: str` e `existing_queries: list[str]`.
*   **Prompt Update:** Modifica `_GENERATION_PROMPT`. Sostituisci la logica generica con `{category_prompt}`.
*   **Anti-Duplicati:** Aggiungi al prompt una sezione opzionale: 
    *"Per evitare di ripetere argomenti, NON generare domande simili a queste già presenti nel dataset: \n {existing_queries_text}"*.
*   **Troncamento:** Prima di inviare `existing_queries`, tronca ogni stringa a **massimo 80 caratteri** (es. `q[:80] + "..."`) per non saturare il context window dell'LLM.

### 4. `app/routes/dataset.py` (Passaggio Dati)
Nella rotta `POST /generate`:
*   Ricevi dal JSON il parametro `category_name`.
*   Fai una query al DB per ottenere il `prompt_template` di quella categoria.
*   Fai una query per ottenere le `query` già esistenti nella tabella `golden_items` per il documento corrente (o per il progetto, se è una generazione globale).
*   Passa questi dati a `generate_questions_from_document()`.
*   Assicurati di salvare nel DB il nuovo item con la `category` corretta scelta dall'utente.

### 5. `app/static/js/api.js` (Frontend API)
Aggiungi le funzioni per chiamare i nuovi endpoint delle categorie (es. `getCategories()`, `createCategory()`, `updateCategory()`, `deleteCategory()`).

### 6. `app/static/js/views/dataset.js` (Frontend UI)
Aggiorna il pannello "Auto-generate Questions":
1.  **Dropdown & Info:** Aggiungi un `<select id="gen-category">` popolato dinamicamente chiamando l'API. Sotto il dropdown, mostra in un `<div class="text-muted" id="gen-cat-desc">` la descrizione della categoria attualmente selezionata.
2.  **Bottone Manage:** Accanto al select, aggiungi un bottone (es. `⚙️ Gestisci`) che apre una Modale.
3.  **Modale CRUD Categorie:**
    *   Mostra la lista delle categorie.
    *   Per le categorie `is_builtin = 0`, mostra i bottoni Modifica e Elimina.
    *   Aggiungi un form per creare una Nuova Categoria: Nome (senza spazi), Descrizione Breve, e "Prompt per l'LLM".
    *   Se l'utente crea/modifica una categoria, ricarica il dropdown principale.
```
