## Guida per l’implementazione del “Test connessione” nella codebase RagTester

Questa guida descrive come aggiungere in modo professionale, manutenibile e con il minimo debito tecnico la funzionalità di test della connettività verso l’endpoint RAG.
La soluzione è riutilizzabile in più contesti (modale di creazione progetto, header del progetto, prima di eseguire una run) e non introduce duplicazioni di codice.

### 1. Architettura e decisioni

- **Backend**: nuovo endpoint `POST /api/utils/test-rag` che riceve un endpoint arbitrario e tenta una richiesta di chat di prova (usando la stessa logica asincrona del runner).  
  *File nuovo*: `app/routes/utils.py` → blueprint `utils_bp`.
- **Registrazione blueprint**: nel factory dell’app Flask va registrato il nuovo blueprint.  
- **Frontend**:
  - Funzione globale `testEndpoint(endpoint)` che chiama l’endpoint e mostra un toast di successo/errore.
  - Funzione helper `testEndpointFromInput()` specifica per la modale (legge l’input e gestisce lo stato del bottone).
  - Funzione `handleHeaderTest(button, endpoint)` per il pulsante nell’header del progetto.
  - Controllo pre‑esecuzione run: prima di chiamare l'API `execute`, si testa l’endpoint della run e si blocca se fallisce.
- **Zero `<script>` inline nel DOM**: tutte le funzioni sono dichiarate a livello globale in file JS caricati normalmente.

### 2. Nuovi file da creare

#### `app/routes/utils.py`
```python
from flask import Blueprint, request, jsonify
from app.services.runner import _query_rag
import asyncio

bp = Blueprint('utils', __name__, url_prefix='/api/utils')

@bp.route('/test-rag', methods=['POST'])
def test_rag_endpoint():
    """Testa la connettività verso un endpoint RAG arbitrario (nessun progetto necessario)."""
    data = request.get_json(silent=True) or {}
    endpoint = (data.get('endpoint') or '').strip()
    if not endpoint:
        return jsonify({"ok": False, "error": "Nessun endpoint fornito"}), 400

    try:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        answer, _, latency = loop.run_until_complete(
            _query_rag(endpoint, "ping", timeout=8)
        )
        loop.close()

        if answer.startswith("ERROR"):
            return jsonify({
                "ok": False,
                "endpoint": endpoint,
                "error": answer
            })

        return jsonify({
            "ok": True,
            "endpoint": endpoint,
            "status": "online",
            "latency_ms": round(latency * 1000, 1)
        })
    except Exception as e:
        return jsonify({
            "ok": False,
            "endpoint": endpoint,
            "error": f"Connessione fallita: {str(e)}"
        })
```

### 3. Registrare il blueprint nell’app

Individua il file che crea l’app Flask (es. `app/__init__.py` o `run.py`).  
Aggiungi l’import e registra il blueprint:

```python
from app.routes.utils import bp as utils_bp

def create_app():
    app = Flask(__name__)
    # ... altre config ...
    app.register_blueprint(utils_bp)
    return app
```

### 4. Modifiche al frontend

#### 4.1 Funzione globale `testEndpoint` (inserire in un file JS caricato ovunque, es. `app/static/js/utils.js` o in `projects.js`)

```javascript
/**
 * Testa la connettività a un endpoint RAG.
 * @param {string} endpoint - URL dell'endpoint da testare
 */
async function testEndpoint(endpoint) {
  if (!endpoint) {
    toast('Endpoint non specificato', 'warning');
    return false;
  }
  try {
    const res = await fetch('/api/utils/test-rag', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ endpoint })
    });
    const data = await res.json();
    if (data.ok) {
      toast(`✅ Connesso (${data.latency_ms} ms)`, 'success');
      return true;
    } else {
      toast(`❌ ${data.error || 'Connessione fallita'}`, 'error');
      return false;
    }
  } catch (e) {
    toast('❌ Errore di rete', 'error');
    return false;
  }
}
```

#### 4.2 Funzione per la modale “New Project” (oppure edit)

Nel file `projects.js` (o dove risiede `openNewProjectModal`), aggiungi queste due funzioni:

```javascript
// Chiamata dal pulsante Test nella modale
async function testEndpointFromInput() {
  const input = document.getElementById('np-endpoint'); // o l'ID corretto del campo
  const endpoint = input ? input.value.trim() : '';
  const btn = document.getElementById('prj-test-btn'); // id del bottone Test nella modale
  if (!endpoint) {
    toast('Inserisci un endpoint prima di testare', 'warning');
    return;
  }
  if (btn) {
    btn.disabled = true;
    btn.textContent = '...';
  }
  await testEndpoint(endpoint);
  if (btn) {
    btn.disabled = false;
    btn.textContent = 'Test';
  }
}
```

Nota: assicurati che l’HTML della modale abbia `id="np-endpoint"` per il campo endpoint e `id="prj-test-btn"` per il pulsante, e che chiami `testEndpointFromInput()`.

#### 4.3 Pulsante “Test” nell’header del progetto

Nel punto dove viene generato l’header del progetto (es. `openProject(pid)`), aggiungi un pulsante dopo l’endpoint:

```html
<button type="button" class="btn-secondary btn-sm"
        onclick="handleHeaderTest(this, '${esc(project.endpoint)}')"
        title="Test connessione">Test</button>
```

Aggiungi la funzione globale (può stare in `projects.js` o in un file condiviso):

```javascript
async function handleHeaderTest(button, endpoint) {
  if (!endpoint) {
    toast('Endpoint non disponibile', 'warning');
    return;
  }
  button.disabled = true;
  const originalText = button.textContent;
  button.textContent = '...';
  await testEndpoint(endpoint);
  button.disabled = false;
  button.textContent = originalText;
}
```

#### 4.4 Controllo pre‑esecuzione run

Nel file `runs.js`, modifica la funzione `executeRun` (dopo aver raccolto l’endpoint della run e prima dell’esecuzione):

```javascript
// Recupera l'endpoint della run
const runData = await API.getRun(pid, rid);
const endpoint = runData.run.endpoint;

// Test connessione
if (!(await testEndpoint(endpoint))) {
  toast('❌ Connessione al RAG fallita. Verifica l\'endpoint e riprova.', 'error');
  return;
}
```

Ora la funzione `testEndpoint` restituisce un booleano – abbiamo già modificato la precedente versione per restituirlo.  
Assicurati che nella dichiarazione di `testEndpoint` ci sia `return data.ok === true;` dopo il toast di successo e `return false;` negli altri casi.

### 5. Verifica e gestione edge case

- **Endpoint vuoto**: il backend ritorna errore 400, il frontend mostra un warning.
- **RAG offline o irraggiungibile**: viene catturata l’eccezione asincrona, il backend restituisce `ok: false` con messaggio descrittivo.
- **Timeout**: il timeout di `_query_rag` è impostato a 8 secondi, sufficiente per un ping.
- **Double click**: i pulsanti vengono disabilitati durante la richiesta.
- **Nessuna interferenza con lo stato globale**: ogni chiamata è indipendente.

### 6. Schema riassuntivo dei file da toccare

| File | Azione |
|------|--------|
| `app/routes/utils.py` | **Nuovo** |
| `app/__init__.py` (o dove si crea l’app) | Aggiungi import e registra `utils_bp` |
| `app/static/js/` (file condiviso, es. `utils.js` o `app.js`) | Aggiungi `testEndpoint()` globale |
| `app/static/js/views/projects.js` | Aggiungi `testEndpointFromInput()`, `handleHeaderTest()`, modifica modale HTML per includere pulsante Test |
| `app/static/js/views/runs.js` | Aggiungi controllo pre‑esecuzione con `testEndpoint` |
| (eventuale file dell’header del progetto) | Inserisci pulsante Test nell’HTML |

Questa implementazione è robusta, non introduce dipendenze inutili e può essere facilmente estesa per future esigenze.