

```markdown
# TASK: UI/UX Refactoring - Section "Runs" (RAG Testing System)

## Obiettivo
Ristrutturare la view `runs.js` e le logiche backend `runs.py` per rendere il flusso di testing più solido, intuitivo e a prova di errore. 

## Regole di Naming e Logica
1. **Step 1 (Interrogazione RAG):** Nominato **"Ask"**. Se la run ha già dei risultati, il bottone diventa **"Re-Ask"** (con modale per scegliere Resume, Append, Overwrite).
2. **Step 2 (Valutazione):** Nominato **"Evaluate"**. Se ci sono già valutazioni, diventa **"Re-Evaluate"** (con modale per scegliere Resume o Overwrite).
3. **Dipendenza:** L'Evaluate valuta *solo* le domande che hanno superato l'Ask con `status='success'`. Se si fa "Re-Ask" in modalità Append, le nuove domande verranno "askate"; un successivo "Re-Evaluate" in modalità Resume valuterà solo le nuove.

---

## 🛠️ Modifiche Richieste per File

### 1. `app/routes/runs.py` (Backend)
Modifica l'endpoint `evaluate` per supportare il parametro `mode`, in modo analogo a `execute_run`.

*   **Rotta:** `@bp.post("/<int:run_id>/evaluate")`
*   **Modifica:** 
    *   Leggi `data = request.json or {}` e `mode = data.get("mode", "resume")`.
    *   Se `mode == "overwrite"`: esegui `conn.execute("DELETE FROM evaluations WHERE result_id IN (SELECT id FROM run_results WHERE run_id = ?)", (run_id,))` *prima* di avviare il job.

### 2. `app/static/css/main.css` (Stili UI)
Aggiungi queste classi alla fine del file per supportare la nuova grafica delle valutazioni:

```css
/* ── Nuova UI Evaluate ──────────────────────────────────────────────────────── */
.status-icon { display: inline-flex; align-items: center; justify-content: center; width: 20px; height: 20px; border-radius: 50%; }
.status-icon svg { width: 14px; height: 14px; }
.status-icon.success { background: var(--green-dim); color: var(--green); }
.status-icon.pending { background: var(--bg-3); color: var(--text-3); }
.status-icon.error { background: var(--red-dim); color: var(--red); }
.status-icon.running { background: var(--accent-dim); color: var(--accent); animation: pulse 1.5s infinite; }

.eval-bars-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; margin-top: 12px; padding-top: 12px; border-top: 1px dashed var(--border); }
.bar-row { display: flex; align-items: center; gap: 10px; font-size: 11px; font-family: var(--mono); }
.bar-label { width: 90px; color: var(--text-3); }
.bar-track { flex: 1; height: 6px; background: var(--bg-3); border-radius: 3px; overflow: hidden; }
.bar-fill { height: 100%; border-radius: 3px; }
.bar-val { width: 24px; text-align: right; color: var(--text); }
```

### 3. `app/static/js/views/runs.js` (Frontend UI/UX)

**A) Helper Icone (Aggiungere all'inizio del file):**
Crea una funzione `getIcon(status, type)` che restituisce inline SVG (simil-Lucide) basati sullo stato:
*   `success` -> Check (verde)
*   `pending`/`null` -> Circle dashed (grigio)
*   `error` -> X (rosso)
*   `running` -> Loader (blu animato)

**B) Aggiornamento Bottoni Tabella (in `refreshRunsList` e `openRunDetail`):**
*   Se `r.success_count > 0` il bottone Step 1 è "Re-Ask", altrimenti "Ask".
*   Se `r.evaluated_count > 0` il bottone Step 2 è "Re-Evaluate", altrimenti "Evaluate".

**C) Aggiornamento Logica Bottoni Modali:**
*   Rinomina `executeRun` (UI e logica) affinché il testo della modale dica: *"Ask RAG: Vuoi riprendere, aggiungere o sovrascrivere?"*.
*   Modifica `startEvaluation` affinché mostri una modale simile a `executeRun` se ci sono già valutazioni (`evaluated_count > 0`). Le opzioni saranno: *Resume (valuta i mancanti)* e *Overwrite (cancella e rivaluta tutto)*. Invia il `mode` nel body del `fetch`.

**D) Refactoring Tabella Risultati (`_renderResultsTable`):**
*   Colonne da mostrare: `# | Query | Ask | Eval | Latency | Actions`
*   Colonna "Ask": usa `getIcon(r.status, 'ask')`.
*   Colonna "Eval": usa `getIcon(r.answer_correctness != null ? 'success' : 'pending', 'eval')`.
*   *(Rimuovi i Punti scorePill testuali dalla tabella principale, teniamo la tabella compatta).*

**E) Refactoring Dettaglio Risultato (`_renderResultDetail`):**
Rimuovi la visualizzazione JSON nuda e cruda e usa un layout grafico:
1. Una griglia a due colonne: Sinistra = Expected Answer, Destra = Generated Answer.
2. Contesti: mostrare solo il count (es. `Retrieved Contexts: 4`) e un testo grigio *"Per i dettagli dei contesti e raw data, usa l'Export JSON"*.
3. **Punteggi (Barre Grafiche):** Se ci sono le valutazioni, mostra le 4 metriche usando il markup CSS `.eval-bars-grid` inserito precedentemente. Calcola il colore della `bar-fill` dinamicamente:
   * 0-40: var(--red)
   * 41-75: var(--yellow)
   * 76-100: var(--green)
```

***

### Cosa otterrai dando questo prompt all'Agent:
1. Il backend diventerà robusto e simmetrico: potrai interrompere, riprendere e sovrascrivere non solo l'interrogazione RAG, ma anche l'LLM-as-a-judge.
2. La tabella principale non avrà bottoni "magici" che spariscono: l'utente vedrà chiaramente lo stato logico (Ask -> Eval).
3. Non ci sarà sovraccarico cognitivo nella UI: la tabella avrà dei semplici "pallini verdi/rossi" che indicano se una domanda ha la risposta del RAG, e se ha la Valutazione.
4. L'espansione del dettaglio ti mostrerà subito delle **barre colorate** stile "Dashboard", facendoti capire a colpo d'occhio la bontà del RAG senza dover leggere JSON.
