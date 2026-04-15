# Patch: Compare Tab — Dashboard di Comparazione Multipla

## Obiettivo
Aggiungere una terza tab "Compare" alla SPA che permette di selezionare ≥2 run con evaluation completata e visualizzarne il report HTML comparativo inline via iframe, riutilizzando `rag_benchmark_report.py` senza modificarlo.

---

## File da creare

### 1. `app/services/benchmark_report.py`
Copia verbatim di `rag_benchmark_report.py` esistente. **Nessuna modifica al contenuto.**

---

### 2. `app/routes/compare.py`
Nuovo Blueprint Flask.

```python
from flask import Blueprint, jsonify, request, Response
from app.database import get_db
from app.services.exporter import export_run_json
from app.services.benchmark_report import build_html

bp = Blueprint('compare', __name__, url_prefix='/api/projects/<int:pid>/compare')


@bp.route('/runs', methods=['GET'])
def list_comparable_runs(pid):
    """Ritorna le run con evaluation completata per un progetto."""
    with get_db() as db:
        rows = db.execute("""
            SELECT r.id, r.name, r.status, r.created_at,
                   r.rag_endpoint, r.rag_model, r.embedding_model,
                   COUNT(e.id) as eval_count
            FROM runs r
            LEFT JOIN run_results rr ON rr.run_id = r.id
            LEFT JOIN evaluations e ON e.result_id = rr.id
            WHERE r.project_id = ?
              AND r.status = 'evaluated'
            GROUP BY r.id
            HAVING eval_count > 0
            ORDER BY r.created_at DESC
        """, (pid,)).fetchall()
    return jsonify([dict(r) for r in rows])


@bp.route('/report', methods=['POST'])
def generate_report(pid):
    """
    Body: { "run_ids": [1, 2, 3] }
    Genera il report HTML comparativo e lo restituisce come stringa HTML.
    """
    data = request.get_json()
    run_ids = data.get('run_ids', [])

    if len(run_ids) < 2:
        return jsonify({'error': 'Seleziona almeno 2 run'}), 400

    runs_data = []
    for rid in run_ids:
        # export_run_json deve ritornare un dict puro (non una Response Flask).
        # Vedere Nota 1 in fondo al documento.
        run_dict = export_run_json(rid, include_evaluations=True)
        if run_dict:
            # _source_file è obbligatorio: run_label() lo usa come fallback
            # se run_metadata.rag_model è assente. Accesso diretto (non .get()),
            # genera KeyError se mancante. Vedere Nota 2.
            run_dict['_source_file'] = f"run_{rid}.json"
            runs_data.append(run_dict)

    if len(runs_data) < 2:
        return jsonify({'error': 'Dati insufficienti per il confronto'}), 400

    # build_html chiama internamente enrich_run e aggregate_run.
    # Passare i dict raw con _source_file aggiunto è sufficiente. Vedere Nota 3.
    html_content = build_html(runs_data)

    return Response(html_content, mimetype='text/html')
```

---

### 3. `app/static/js/views/compare.js`
Nuova view per la tab Compare.

```javascript
// app/static/js/views/compare.js

async function renderCompareTab(pid) {
  const view = document.getElementById('view-compare');
  view.innerHTML = `
    <div class="compare-container">
      <div class="compare-sidebar">
        <h3>Seleziona Run da Confrontare</h3>
        <p class="compare-hint">Solo run con valutazione completata. Min. 2.</p>
        <div id="compare-run-list" class="compare-run-list">
          <div class="spinner"></div>
        </div>
        <button class="btn btn-primary" id="compare-generate-btn"
                onclick="generateCompareReport(${pid})" disabled>
          Genera Report
        </button>
      </div>
      <div class="compare-report-area" id="compare-report-area">
        <div class="compare-placeholder">
          <p>Seleziona almeno 2 run e clicca "Genera Report"</p>
        </div>
      </div>
    </div>
  `;
  await refreshComparableRuns(pid);
}

async function refreshComparableRuns(pid) {
  const res = await fetch(`/api/projects/${pid}/compare/runs`);
  const runs = await res.json();
  const list = document.getElementById('compare-run-list');

  if (!runs.length) {
    list.innerHTML = '<p class="empty-state">Nessuna run con valutazione completata.</p>';
    return;
  }

  list.innerHTML = runs.map(r => `
    <label class="compare-run-item">
      <input type="checkbox" class="compare-run-checkbox" value="${r.id}"
             onchange="updateCompareButton()">
      <div class="compare-run-info">
        <span class="compare-run-name">${esc(r.name)}</span>
        <span class="compare-run-meta">${esc(r.rag_model || '—')} · ${r.eval_count} eval</span>
        <span class="compare-run-date">${new Date(r.created_at).toLocaleDateString('it-IT')}</span>
      </div>
    </label>
  `).join('');
}

function updateCompareButton() {
  const checked = document.querySelectorAll('.compare-run-checkbox:checked').length;
  const btn = document.getElementById('compare-generate-btn');
  btn.disabled = checked < 2;
  btn.textContent = checked >= 2 ? `Genera Report (${checked} run)` : 'Genera Report';
}

async function generateCompareReport(pid) {
  const checkedBoxes = document.querySelectorAll('.compare-run-checkbox:checked');
  const run_ids = Array.from(checkedBoxes).map(cb => parseInt(cb.value));

  const area = document.getElementById('compare-report-area');
  area.innerHTML = '<div class="spinner" style="margin:4rem auto"></div>';

  const btn = document.getElementById('compare-generate-btn');
  btn.disabled = true;
  btn.textContent = 'Generazione...';

  try {
    const res = await fetch(`/api/projects/${pid}/compare/report`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ run_ids })
    });

    if (!res.ok) {
      const err = await res.json();
      toast(err.error || 'Errore nella generazione del report', 'error');
      area.innerHTML = '<div class="compare-placeholder"><p>Errore nella generazione.</p></div>';
      return;
    }

    const html = await res.text();

    // iframe con allow-scripts: obbligatorio per Chart.js CDN. Vedere Nota 4.
    const iframe = document.createElement('iframe');
    iframe.className = 'compare-iframe';
    iframe.sandbox = 'allow-scripts allow-same-origin';
    area.innerHTML = '';
    area.appendChild(iframe);

    iframe.contentDocument.open();
    iframe.contentDocument.write(html);
    iframe.contentDocument.close();

    // Chart.js è sincrono ma i canvas vengono disegnati dopo onload.
    // Delay 600ms necessario per auto-resize corretto. Vedere Nota 5.
    iframe.addEventListener('load', () => {
      setTimeout(() => {
        try {
          const h = iframe.contentDocument.body.scrollHeight;
          if (h > 100) iframe.style.height = h + 'px';
        } catch (e) {}
      }, 600);
    });

  } finally {
    updateCompareButton();
  }
}
```

---

## File da modificare

### 4. `app/__init__.py`
Trovare il blocco dove vengono registrati i blueprint esistenti e aggiungere:

```python
from app.routes import compare
app.register_blueprint(compare.bp)
```

---

### 5. `app/templates/index.html`

**A) Tab button** — aggiungere accanto agli altri tab button (Dataset, Runs):
```html
<button class="tab-btn" id="tab-compare"
        onclick="switchTab('compare', currentProjectId)">
  Compare
</button>
```

**B) View div** — aggiungere accanto agli altri div view:
```html
<div id="view-compare" class="view" style="display:none"></div>
```

**C) Script import** — aggiungere prima di `</body>`, dopo gli altri script delle views:
```html
<script src="/static/js/views/compare.js"></script>
```

---

### 6. `app/static/js/app.js`
Trovare la funzione `switchTab(tabName, pid)`.

**A)** Nei case esistenti (`dataset`, `runs`) aggiungere la riga per nascondere la view compare:
```javascript
document.getElementById('view-compare').style.display = 'none';
```

**B)** Aggiungere il nuovo case:
```javascript
case 'compare':
  document.getElementById('view-dataset').style.display = 'none';
  document.getElementById('view-runs').style.display = 'none';
  document.getElementById('view-compare').style.display = '';
  renderCompareTab(pid);
  break;
```

---

### 7. `app/static/css/main.css`
Aggiungere in fondo al file:

```css
/* ── Compare Tab ─────────────────────────────────── */
.compare-container {
  display: grid;
  grid-template-columns: 280px 1fr;
  gap: 1.5rem;
  height: calc(100vh - 180px);
  min-height: 500px;
}

.compare-sidebar {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  padding: 1.25rem;
  display: flex;
  flex-direction: column;
  gap: 1rem;
  overflow-y: auto;
}

.compare-sidebar h3 {
  font-size: 0.95rem;
  font-weight: 600;
  margin: 0;
}

.compare-hint {
  font-size: 0.78rem;
  color: var(--text-muted);
  margin: 0;
}

.compare-run-list {
  flex: 1;
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
  overflow-y: auto;
}

.compare-run-item {
  display: flex;
  align-items: flex-start;
  gap: 0.65rem;
  padding: 0.65rem 0.75rem;
  border: 1px solid var(--border);
  border-radius: var(--radius-sm);
  cursor: pointer;
  transition: border-color 0.15s, background 0.15s;
}

.compare-run-item:hover {
  border-color: var(--primary);
  background: var(--surface-hover, rgba(99,102,241,0.05));
}

.compare-run-item input[type="checkbox"] {
  margin-top: 2px;
  accent-color: var(--primary);
  flex-shrink: 0;
}

.compare-run-info {
  display: flex;
  flex-direction: column;
  gap: 0.15rem;
  min-width: 0;
}

.compare-run-name {
  font-size: 0.85rem;
  font-weight: 500;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.compare-run-meta {
  font-size: 0.75rem;
  color: var(--text-muted);
}

.compare-run-date {
  font-size: 0.72rem;
  color: var(--text-muted);
}

.compare-report-area {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  overflow: auto;
  display: flex;
  align-items: flex-start;
  justify-content: center;
}

.compare-placeholder {
  display: flex;
  align-items: center;
  justify-content: center;
  height: 100%;
  min-height: 300px;
  color: var(--text-muted);
  font-size: 0.9rem;
}

.compare-iframe {
  width: 100%;
  min-height: 600px;
  border: none;
  border-radius: var(--radius);
}
```

---

## Riepilogo modifiche

| File | Azione |
|------|--------|
| `app/services/benchmark_report.py` | **Creare** — copia verbatim di `rag_benchmark_report.py` |
| `app/routes/compare.py` | **Creare** — nuovo Blueprint |
| `app/static/js/views/compare.js` | **Creare** — nuova view |
| `app/__init__.py` | **Modificare** — registrare Blueprint |
| `app/templates/index.html` | **Modificare** — tab button + view div + script import |
| `app/static/js/app.js` | **Modificare** — case 'compare' in switchTab |
| `app/static/css/main.css` | **Modificare** — aggiungere stili compare in fondo |

---

## Note implementative per l'agent

**Nota 1 — `export_run_json` deve ritornare un dict puro.**
Verificare la firma in `app/services/exporter.py`. Se la funzione ritorna una `Response` Flask (es. `jsonify(...)`), estrarre il dict con `.get_json()` oppure refactorare l'exporter separando la logica di aggregazione dati dalla costruzione della Response HTTP. Il Blueprint `compare.py` si aspetta un `dict` Python, non una Response.

**Nota 2 — `_source_file` è obbligatorio.**
La funzione `run_label()` in `benchmark_report.py` usa `run["_source_file"]` come fallback quando `run_metadata.rag_model` è assente. Accesso diretto a chiave (non `.get()`): se mancante, genera `KeyError`. Il campo viene aggiunto in `compare.py` come `run_dict['_source_file'] = f"run_{rid}.json"` prima di passare il dict a `build_html`.

**Nota 3 — `build_html` chiama internamente `enrich_run` e `aggregate_run`.**
Non chiamare queste funzioni prima di `build_html`. Passare i dict raw (con `_source_file` aggiunto) direttamente a `build_html(runs_data)`.

**Nota 4 — iframe `sandbox` deve includere `allow-scripts`.**
Chart.js viene caricato da CDN esterno (`cdnjs.cloudflare.com`). Senza `allow-scripts` i grafici non vengono renderizzati e la pagina appare vuota. Il valore corretto è `sandbox="allow-scripts allow-same-origin"`.

**Nota 5 — timing iframe/Chart.js.**
Chart.js nel report è incluso senza `async`/`defer` ma i chart vengono inizializzati inline dopo il tag `<script>`. L'evento `load` dell'iframe si attiva prima che i canvas siano disegnati. Il delay di 600ms nel listener è necessario per un auto-resize corretto dell'altezza iframe. Non ridurre sotto i 300ms.