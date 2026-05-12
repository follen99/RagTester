Ecco le modifiche necessarie per aggiungere la colonna **Category** alla tabella *Per‑Question Detail* e agli export CSV/Markdown.

Tutte le modifiche riguardano esclusivamente il file `benchmark_report.py`.

---

### 1. Aggiungere la categoria a `questions_data` (per CSV e JSON)

Dopo aver costruito `q_map`, aggiungi una mappa delle categorie e poi popola il campo `category` in ogni `row` di `questions_data`.  
Cerca la sezione dove viene creato `questions_data` e modificala come segue:

```python
    # Dopo q_map e prima di costruire questions_data, crea la mappa delle categorie
    category_map = {}
    for ri, run in enumerate(runs):
        for r in run.get("results", []):
            q = r.get("query", "")
            if q not in category_map or not category_map[q]:
                category_map[q] = r.get("category", "")

    questions_data = []
    for qi, q in enumerate(all_questions):
        row = {
            "query_id": qi + 1,
            "query_text": q[:100] + ("…" if len(q) > 100 else ""),
            "category": category_map.get(q, "")          # <-- NUOVO
        }
        # ... resto invariato (per‑run metrics)
```

Assicurati di mantenere il codice già esistente per i campi `run{i}_...` all'interno del ciclo.

---

### 2. Aggiungere la colonna nella tabella HTML “Per‑Question Detail”

Vai nella parte HTML che genera l’intestazione e le righe della tabella con id `q-table`.

**a) Intestazione** – inserisci un `<th>Category</th>` dopo la colonna `Query`:

```html
          <thead>
            <tr>
              <th>#</th>
              <th>Query</th>
              <th>Category</th>                   <!-- NUOVO -->
              {pq_run_headers}
            </tr>
          </thead>
```

**b) Righe del corpo** – nel ciclo `for qi, q in enumerate(all_questions):`, aggiungi la cella con la categoria dopo la query.  
Modifica la riga che attualmente contiene solo `q_short`:

```python
        q_rows += f'<tr><td class="mono" style="color:var(--text-muted)">Q{qi+1}</td><td style="max-width:280px;font-size:.78rem">{q_short}</td>'
        # Aggiungi la colonna categoria
        cat = category_map.get(q, "")
        q_rows += f'<td style="font-size:.78rem;color:var(--text-muted)">{esc(cat)}</td>'
        # Poi le colonne per le run (invariate)
```

(Assicurati che la variabile `esc` sia disponibile. Se non lo è, usa semplicemente `{cat}` ma è meglio fare escaping per sicurezza. Nel contesto HTML generato dal backend Python, non c'è un `esc` automatico; puoi usare una funzione `esc` se già definita, altrimenti puoi usare `{cat.replace("<", "&lt;").replace(">", "&gt;")}`. La funzione `esc` è già usata nel file per altri valori, va bene.)

---

### 3. Aggiornare la funzione JavaScript `downloadPerQuestionMarkdown` per includere la categoria

Trova la funzione `downloadPerQuestionMarkdown` all’interno di `JS_UTILS` e sostituiscila con questa versione:

```javascript
function downloadPerQuestionMarkdown() {
    if (!QUESTIONS_DATA || !QUESTIONS_DATA.length) return;
    const first = QUESTIONS_DATA[0];
    let runsCount = 0;
    while (first.hasOwnProperty(`run${runsCount+1}_quality`)) runsCount++;

    if (runsCount === 0) return;

    // Intestazione con colonna Category dopo Query
    let md = '| # | Query | Category |';
    for (let i = 1; i <= runsCount; i++) {
        md += ` ${LABELS[i-1]} (Quality · Lat · Tps) |`;
    }
    md += '\\n|' + Array(runsCount + 3).fill('---').join('|') + '|\\n';

    for (const q of QUESTIONS_DATA) {
        md += `| ${q.query_id} | ${q.query_text} | ${q.category || ''} |`;
        for (let i = 1; i <= runsCount; i++) {
            const qv = q[`run${i}_quality`];
            const lat = q[`run${i}_latency`];
            const tps = q[`run${i}_tokens_per_sec`];
            const qualityStr = (qv !== null && qv !== undefined) ? Number(qv).toFixed(1) : 'N/A';
            const latStr = (lat !== null && lat !== undefined) ? Number(lat).toFixed(1) + 's' : 'N/A';
            const tpsStr = (tps !== null && tps !== undefined) ? Number(tps).toFixed(0) + ' t/s' : 'N/A';
            md += ` [${qualityStr}] - [${latStr}] - [${tpsStr}] |`;
        }
        md += '\\n';
    }

    const blob = new Blob([md], { type: 'text/markdown;charset=utf-8;' });
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = 'per_question.md';
    a.click();
    URL.revokeObjectURL(a.href);
}
```

---

### 4. (Opzionale) Aggiornare l’export CSV globale

Poiché ora `QUESTIONS_DATA` contiene `category`, il CSV generato da `exportQuestionsCSV` includerà automaticamente la colonna *category*. Nessuna modifica aggiuntiva necessaria.

---

Con queste modifiche:
- La tabella *Per‑Question Detail* mostrerà una colonna con la categoria della domanda.
- Il CSV e il Markdown scaricati avranno la colonna.
- I grafici e il resto del report rimangono invariati.