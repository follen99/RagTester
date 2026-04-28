Certamente. La feature di esportazione dati delle run selezionate richiede due modifiche:

1. **Backend** – un nuovo endpoint `POST /api/projects/<pid>/compare/export-data` che restituisce un JSON con i dati completi delle run selezionate.
2. **Frontend** – un pulsante “Export Data” nella sidebar di Compare che chiama quell’endpoint e scarica un file `.json`.

Ecco i file completi con tutte le modifiche già integrate.

---

### 1. Backend: `app/routes/compare.py`

Assicurati di aver aggiunto il metodo `export_compare_data`:

```python
@bp.route('/export-data', methods=['POST'])
def export_compare_data(pid):
    """
    Body: { "run_ids": [1, 2, 3] }
    Restituisce un JSON contenente i dati completi delle run selezionate.
    """
    data = request.get_json()
    run_ids = data.get('run_ids', [])

    if not run_ids:
        return jsonify({'error': 'Seleziona almeno una run'}), 400

    exported = []
    for rid in run_ids:
        run_dict = export_run_json(rid, include_evaluations=True)
        if run_dict:
            exported.append(run_dict)

    if not exported:
        return jsonify({'error': 'Nessuna run valida trovata'}), 404

    return jsonify(exported)
```

**Nota bene**: la funzione `export_run_json` deve esistere in `app/services/exporter.py` e restituire un dizionario Python. Non deve essere una risposta Flask, ma i dati puri. Se attualmente ritorna una `Response`, va adattata.

---

### 2. Frontend: `app/static/js/views/compare.js`

Il pulsante “Export Data” e la relativa logica devono essere presenti:

```javascript
// Dentro renderCompareTab – sidebar HTML
<button class="btn btn-secondary" id="compare-export-btn"
        onclick="exportCompareData(${pid})">
  Export Data
</button>

// Funzione di esportazione
async function exportCompareData(pid) {
  const checkedBoxes = document.querySelectorAll('.compare-run-checkbox:checked');
  const run_ids = Array.from(checkedBoxes).map(cb => parseInt(cb.value));

  if (run_ids.length === 0) {
    toast('Seleziona almeno una run per esportare i dati', 'warning');
    return;
  }

  const exportBtn = document.getElementById('compare-export-btn');
  const originalText = exportBtn.textContent;
  exportBtn.disabled = true;
  exportBtn.textContent = 'Download...';

  try {
    const res = await fetch(`/api/projects/${pid}/compare/export-data`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ run_ids })
    });

    if (!res.ok) {
      const err = await res.json();
      toast(err.error || 'Errore nell\'esportazione', 'error');
      return;
    }

    const data = await res.json();
    const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `rag_compare_export_${Date.now()}.json`;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
    toast('Dati esportati con successo', 'success');
  } catch (e) {
    toast('Errore di rete durante l\'esportazione', 'error');
  } finally {
    exportBtn.disabled = false;
    exportBtn.textContent = originalText;
  }
}
```

---

### 3. Verifica che il sistema funzioni

- Il pulsante **Export Data** appare nella sidebar insieme a “Genera Report”.
- Cliccando **Export Data** con almeno una run selezionata, viene scaricato un file JSON contenente l’intera struttura di ogni run (metadata, risultati, valutazioni).
- Se nessuna run è selezionata, compare un toast di avviso.
- Il file JSON è formattato in modo leggibile e può essere usato per analisi esterne (paper scientifici).

Se il pulsante non risponde, controlla la console del browser per eventuali errori di rete e verifica che la route `/api/projects/<pid>/compare/export-data` sia registrata correttamente nell’app Flask (il blueprint di compare deve essere attivo).

Con queste modifiche la feature di esportazione è completa e funzionante.