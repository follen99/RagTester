Per realizzare quanto richiesto, dobbiamo introdurre un nuovo componente modale per la selezione delle domande da includere nella run, riutilizzabile sia in fase di creazione sia durante il refresh.  
Il comportamento attuale prevede che la creazione di una run importi automaticamente **tutte** le domande del golden dataset, mentre il refresh sincronizzi aggiungendo le nuove domande e gestendo le “orfane” con un prompt successivo.  
Vogliamo offrire all’utente una scelta esplicita, mantenendo però la possibilità di un import automatico come opzione predefinita all’interno dello stesso modale (tutte le domande già spuntate).

Ecco la soluzione implementativa, basata sulle API già presenti e su alcune ipotesi ragionevoli (come l’esistenza di `API.listGoldenQuestions(pid)` e un endpoint per aggiornare l’insieme delle domande di una run, ad esempio `API.setRunQuestions(pid, rid, { question_ids: [...] })`).

---

## 1. Nuovo componente modale per la selezione delle domande

Aggiungeremo una funzione `showQuestionSelectionModal` che:

- Recupera la lista completa delle domande del golden dataset.
- Riceve un insieme di ID già selezionati (run esistente o tutte le domande).
- Mostra una finestra con caselle di controllo, un campo di ricerca/filtro, pulsanti “Select All / Deselect All”.
- Offre un pulsante “Conferma” che restituisce gli ID selezionati tramite una callback.
- Opzionalmente, per il refresh, include un pulsante “Auto‑Sync (importa tutte le nuove)” che seleziona tutti gli ID del golden e simula il vecchio comportamento automatico senza passare per la selezione manuale.

```javascript
async function showQuestionSelectionModal(pid, options = {}) {
  const {
    title = "Select Questions",
    preSelectedIds = new Set(),   // Set di ID già selezionati
    onConfirm,                    // callback(selectedIds)
    showAutoSync = false,         // mostra il pulsante "Sync automatico"
    onAutoSync = null             // callback quando si clicca Auto Sync
  } = options;

  try {
    const goldenQuestions = await API.listGoldenQuestions(pid);
    const allIds = goldenQuestions.map(q => q.id);
    // Insieme degli ID già selezionati (possono essere tutti o quelli attuali)
    const selected = new Set(preSelectedIds);

    const content = `
      <div class="modal-title">${title}</div>
      <div class="form-group" style="max-height: 60vh; overflow-y: auto;">
        <input type="text" id="question-filter" class="form-control" placeholder="Filtra domande..." oninput="filterQuestionList()" />
        <div style="margin: 8px 0;">
          <button class="btn-secondary btn-sm" onclick="selectAllQuestions()">Select All</button>
          <button class="btn-secondary btn-sm" onclick="deselectAllQuestions()">Deselect All</button>
        </div>
        <div id="question-list" class="question-list">
          ${goldenQuestions.map(q => `
            <label class="question-item" data-id="${q.id}" data-query="${esc(q.query).toLowerCase()}">
              <input type="checkbox" value="${q.id}" ${selected.has(q.id) ? 'checked' : ''} />
              <span>${esc(q.query)}</span>
            </label>
          `).join('')}
        </div>
      </div>
      <div class="btn-row">
        <button class="btn-primary" id="confirm-selection-btn">Conferma</button>
        ${showAutoSync ? '<button class="btn-secondary" id="auto-sync-btn">Auto‑Sync (importa tutto)</button>' : ''}
        <button class="btn-secondary" onclick="closeModal()">Annulla</button>
      </div>
    `;

    openModal(content);

    // Funzioni helper per la selezione
    window.selectAllQuestions = () => {
      document.querySelectorAll('#question-list input[type="checkbox"]').forEach(cb => cb.checked = true);
    };
    window.deselectAllQuestions = () => {
      document.querySelectorAll('#question-list input[type="checkbox"]').forEach(cb => cb.checked = false);
    };
    window.filterQuestionList = () => {
      const filter = document.getElementById('question-filter')?.value.toLowerCase() || '';
      document.querySelectorAll('.question-item').forEach(item => {
        const query = item.dataset.query;
        item.style.display = query.includes(filter) ? '' : 'none';
      });
    };

    document.getElementById('confirm-selection-btn').addEventListener('click', () => {
      const checkedIds = Array.from(document.querySelectorAll('#question-list input[type="checkbox"]:checked'))
                              .map(cb => parseInt(cb.value));
      closeModal();
      if (onConfirm) onConfirm(checkedIds);
    });

    if (showAutoSync && onAutoSync) {
      document.getElementById('auto-sync-btn').addEventListener('click', () => {
        closeModal();
        onAutoSync();  // Esegue la vecchia logica di sync automatico
      });
    }
  } catch (e) {
    toast('Errore nel caricamento delle domande', 'error');
  }
}
```

---

## 2. Modifica della creazione di una nuova run

Attualmente `submitNewRun` crea la run e la apre senza interpellare l’utente sulle domande.  
La modifica consiste nel:

1. Creare la run (vuota o con tutte le domande – meglio vuota per poi assegnare solo quelle selezionate).
2. Mostrare il modale di selezione con **tutte** le domande del golden pre‑selezionate (comportamento di default invariato).
3. Al termine, chiamare un’API per associare alla run gli ID scelti, quindi aggiornare la lista e aprire il dettaglio.

```javascript
async function submitNewRun(pid) {
  const name = document.getElementById("nr-name").value.trim();
  if (!name) { toast("Run name is required", "error"); return; }
  try {
    // Crea la run con i parametri, SENZA associare domande (o con vuoto)
    const res = await API.createRun(pid, {
      name,
      endpoint: document.getElementById("nr-endpoint").value.trim() || undefined,
      rag_model: document.getElementById("nr-rag-model").value.trim() || undefined,
      embedding_model: document.getElementById("nr-emb-model").value.trim() || undefined,
      top_k: parseInt(document.getElementById("nr-top-k").value || "8"),
      // Se il backend lo supporta, potremmo passare question_ids: [] per creare una run vuota
    });
    const newRunId = res.id;
    closeModal();
    toast("Run creata. Scegli le domande da includere.", "info");

    // Recupera le domande del golden dataset e mostra il modale di selezione (tutte pre-selezionate)
    const golden = await API.listGoldenQuestions(pid);
    const allIds = golden.map(q => q.id);
    showQuestionSelectionModal(pid, {
      title: "Domande da importare nella run",
      preSelectedIds: new Set(allIds),  // tutte selezionate di default
      onConfirm: async (selectedIds) => {
        try {
          // Imposta le domande della run con gli ID scelti
          await API.setRunQuestions(pid, newRunId, { question_ids: selectedIds });
          toast("Domande importate con successo", "success");
          await refreshRunsList(pid);
          await openRunDetail(pid, newRunId);
        } catch (e) { toast(e.message, "error"); }
      }
    });
  } catch (e) { toast(e.message, "error"); }
}
```

---

## 3. Aggiornamento del pulsante “Refresh Questions”

Il pulsante deve ora offrire **sia** la selezione manuale **sia** l’auto‑sync.  
Modifichiamo `refreshRunQuestions` affinché apra **direttamente il modale di selezione**, mostrando tutte le domande del golden **pre‑selezionate** (cioè tutte spuntate, che include le già presenti e le nuove).  
All’interno del modale aggiungiamo il pulsante **“Auto‑Sync (importa tutto)”** che esegue la vecchia logica di `syncRunQuestions` senza mostrare la selezione.

In questo modo l’utente può:

- Cliccare semplicemente “Conferma” per mantenere tutte le domande (nuove incluse) → comportamento equivalente all’attuale sync automatico con aggiunta di tutte le nuove domande.
- Deselezionare manualmente alcune domande e confermare → verranno rimosse quelle deselezionate e aggiunte quelle nuove selezionate.
- Cliccare “Auto‑Sync” per usare la logica preesistente (sync con gestione orfani separata).

```javascript
async function refreshRunQuestions(pid, rid) {
  try {
    // Recupera le domande correnti della run e quelle del golden
    const runData = await API.getRun(pid, rid);
    const runQuestionIds = runData.results.map(r => r.id); // assumendo che gli ID delle domande siano quelli dei risultati
    const golden = await API.listGoldenQuestions(pid);
    const allGoldenIds = golden.map(q => q.id);

    // Mostra il modale con tutte le golden pre‑selezionate (quindi tutte quelle già in run + le nuove)
    showQuestionSelectionModal(pid, {
      title: "Aggiorna domande della run",
      preSelectedIds: new Set(allGoldenIds),  // tutte le golden sono già spuntate
      showAutoSync: true,
      onConfirm: async (selectedIds) => {
        // Calcola le differenze
        const toAdd = selectedIds.filter(id => !runQuestionIds.includes(id));
        const toRemove = runQuestionIds.filter(id => !selectedIds.includes(id));

        // Se ci sono domande da rimuovere, chiedi conferma (potrebbero avere risultati)
        if (toRemove.length > 0) {
          if (!confirm(`Stai per rimuovere ${toRemove.length} domande dalla run, inclusi eventuali risultati. Continuare?`)) {
            return;
          }
        }

        try {
          // Applica le modifiche
          await API.setRunQuestions(pid, rid, { question_ids: selectedIds });
          toast(`Run aggiornata: +${toAdd.length} aggiunte, -${toRemove.length} rimosse.`, "success");
          await refreshRunsList(pid);
          await openRunDetail(pid, rid);
        } catch (e) { toast(e.message, "error"); }
      },
      onAutoSync: async () => {
        // Richiama la vecchia funzione di sync con la gestione orfani
        const res = await API.syncRunQuestions(pid, rid, { remove_orphans: false });
        if ((res.orphans_count || 0) > 0) {
          // Mostra il prompt per gli orfani (logica già esistente, la riutilizziamo)
          openModal(`
            <div class="modal-title">Sync Questions: domande non più nel golden</div>
            <p style="font-size: 14px; margin-bottom: 16px;">Aggiunte nuove domande: <b>${res.added || 0}</b>.</p>
            <p style="font-size: 14px; margin-bottom: 20px;">Sono presenti <b>${res.orphans_count}</b> domande nella run che non esistono più nel golden dataset. Vuoi eliminarle dalla run o mantenerle?</p>
            <div class="btn-row" style="flex-direction: column; gap: 10px;">
              <button class="btn-danger" style="width:100%" onclick="confirmRemoveOrphanRunQuestions(${pid}, ${rid});">Elimina dalla run</button>
              <button class="btn-secondary" style="width:100%" onclick="keepOrphanRunQuestions(${pid}, ${rid}, ${res.added || 0}, ${res.orphans_count || 0});">Mantieni solo nella run</button>
            </div>
          `);
        } else {
          toast(`Sync completata: +${res.added || 0} domande`, "success");
          await refreshRunsList(pid);
          await openRunDetail(pid, rid);
        }
      }
    });
  } catch (e) {
    toast(e.message, "error");
  }
}
```

---

## 4. Note aggiuntive

- **API mancanti**: abbiamo ipotizzato `API.listGoldenQuestions(pid)` e `API.setRunQuestions(pid, rid, { question_ids })`. Se il backend non fornisce questi endpoint, sarà necessario crearli. In alternativa si può simulare `setRunQuestions` con chiamate multiple di aggiunta/rimozione.
- **Pre‑selezione**: la scelta di pre‑selezionare **tutte** le domande del golden (in entrambi i casi) mantiene il comportamento originario di default. L’utente può deselezionare quelle che non desidera.
- **Orfani nel refresh manuale**: quando l’utente conferma la selezione, le domande orfane (non presenti nel golden) non compaiono nell’elenco e quindi vengono naturalmente rimosse dalla run. Viene mostrato un semplice `confirm()` per avvertire l’utente; volendo si può replicare il prompt modale più ricco come nell’auto‑sync.
- **Integrazione nel file `runs.js`**: il codice sopra va inserito nel file, sostituendo le funzioni `submitNewRun` e `refreshRunQuestions` e aggiungendo la nuova `showQuestionSelectionModal`. Occorre anche assicurarsi che le funzioni helper (`esc`, `openModal`, `closeModal`, `toast`, `API.*`) siano disponibili.

In questo modo ottieni un’esperienza unificata e riutilizzabile, rispettando la richiesta di poter scegliere le domande in fase di creazione e durante il refresh, senza rinunciare alla comodità dell’import automatico.