/* Dataset tab: documents, question generation, golden items CRUD */

let _currentPid = null;
let _genPollHandle = null;

async function renderDatasetTab(pid) {
  _currentPid = pid;
  const tab = document.getElementById("tab-dataset");

  tab.innerHTML = `
    <div class="section-gap">
      <div class="card">
        <div class="panel-header">
          <span class="panel-title">Knowledge Base Documents</span>
          <label class="btn-secondary btn-sm" style="cursor:pointer">
            ＋ Upload
            <input id="doc-upload-input" type="file" accept=".md,.txt,.pdf" style="display:none" onchange="uploadDocument(${pid})" />
          </label>
        </div>
        <div id="doc-list"><div class="empty-state">No documents uploaded</div></div>
      </div>
    </div>

    <div class="section-gap">
      <div class="card">
        <div class="panel-header">
          <span class="panel-title">Auto-generate Questions</span>
        </div>
        <div class="btn-row" style="margin-bottom:12px">
          <select id="gen-doc-select" class="form-control" style="max-width:200px">
            <option value="">All documents</option>
          </select>
          <select id="gen-category" class="form-control" style="max-width:180px" onchange="updateCatDesc()"></select>
          <button class="btn-secondary" onclick="openManageCategoriesModal()" title="Gestisci Categorie" style="padding: 0 16px; font-size: 13px; height: 32px; display: flex; align-items: center; gap: 6px;">
            ${getIconSettings(15)} Categorie
          </button>
          <input id="gen-n" type="number" class="form-control" style="max-width:65px" value="5" min="1" max="20" />
          <button class="btn-primary" onclick="startGeneration(${pid})" style="padding: 0 18px; font-size: 13px; height: 32px; display: flex; align-items: center;">Generate</button>
        </div>
        <div id="gen-cat-desc" class="text-muted small" style="margin-bottom:8px"></div>
        <div id="gen-status" class="text-muted"></div>
      </div>
    </div>

    <div class="section-gap">
      <div class="card">
        <div class="panel-header">
          <span class="panel-title">Golden Dataset</span>
          <div class="btn-row">
            <span id="dataset-count" class="text-muted"></span>
            <button class="btn-secondary btn-sm" onclick="openAddItemModal(${pid})">＋ Add item</button>
            <label class="btn-secondary btn-sm" style="cursor:pointer; margin-bottom:0">
              Import JSON
              <input id="dataset-import-input" type="file" accept=".json" style="display:none" onchange="importDatasetJson(${pid})" />
            </label>
            <button class="btn-secondary btn-sm" onclick="exportDataset(${pid})">Export JSON</button>
          </div>
        </div>
        <div id="dataset-table-wrap"></div>
      </div>
    </div>
  `;

  await refreshDocList(pid);
  await refreshCategoryList();
  await refreshDatasetTable(pid);
}

let _categories = [];

function _hueForString(str) {
  let hash = 0;
  for (let i = 0; i < str.length; i++) {
    hash = str.charCodeAt(i) + ((hash << 5) - hash);
  }
  return Math.abs(hash % 360);
}

function _chipHtml(str, text) {
  const hue = _hueForString(str);
  return `<span class="chip" style="background:hsla(${hue},72%,68%,0.13);border-color:hsla(${hue},72%,68%,0.35);color:hsl(${hue},72%,68%);">${esc(text)}</span>`;
}

async function refreshCategoryList() {
  _categories = await API.getCategories();
  const sel = document.getElementById("gen-category");
  if (sel) {
    sel.innerHTML = _categories.map(c => `<option value="${c.name}">${esc(c.name)}</option>`).join("");
    updateCatDesc();
  }
}

function updateCatDesc() {
  const sel = document.getElementById("gen-category");
  const descEl = document.getElementById("gen-cat-desc");
  if (!sel || !descEl) return;
  const cat = _categories.find(c => c.name === sel.value);
  descEl.textContent = cat ? cat.description : "";
}

async function refreshDocList(pid) {
  const docs = await API.listDocs(pid);
  const sel = document.getElementById("gen-doc-select");
  if (sel) {
    sel.innerHTML = '<option value="">All documents</option>' +
      docs.map(d => `<option value="${d.id}">${esc(d.filename)}</option>`).join("");
  }
  const list = document.getElementById("doc-list");
  if (!list) return;
  if (!docs.length) {
    list.innerHTML = '<div class="empty-state">No documents uploaded yet</div>';
    return;
  }
  list.innerHTML = `<table class="data-table">
    <thead><tr><th>Filename</th><th>Uploaded</th><th></th></tr></thead>
    <tbody>
      ${docs.map(d => `
        <tr>
          <td class="text-mono">${esc(d.filename)}</td>
          <td class="text-muted">${d.created_at.slice(0, 10)}</td>
          <td><button class="btn-danger btn-sm" onclick="deleteDocument(${pid}, ${d.id})">Remove</button></td>
        </tr>`).join("")}
    </tbody>
  </table>`;
}

async function uploadDocument(pid) {
  const input = document.getElementById("doc-upload-input");
  if (!input.files.length) return;
  const form = new FormData();
  form.append("file", input.files[0]);
  try {
    await API.uploadDoc(pid, form);
    toast("Document uploaded", "success");
    await refreshDocList(pid);
  } catch (e) { toast(e.message, "error"); }
  input.value = "";
}

async function deleteDocument(pid, did) {
  if (!confirm("Remove this document?")) return;
  await API.deleteDoc(pid, did);
  toast("Removed", "info");
  await refreshDocList(pid);
}

async function startGeneration(pid) {
  if (_genPollHandle) _genPollHandle.stop();
  const docId = document.getElementById("gen-doc-select")?.value || null;
  const n = parseInt(document.getElementById("gen-n")?.value || "5");
  const categoryName = document.getElementById("gen-category")?.value || "standard";
  const statusEl = document.getElementById("gen-status");
  statusEl.innerHTML = '<span class="spinner"></span> Generating…';

  try {
    const res = await API.generateQs(pid, {
      doc_id: docId || undefined,
      n_questions: n,
      category_name: categoryName
    });
    const jobKey = res.job_key;
    if (!jobKey) {
      throw new Error("Missing job key from generation response");
    }

    statusEl.innerHTML = `
      <span class="spinner"></span> Generating… 
      <button class="btn-danger btn-sm" style="margin-left:10px" onclick="cancelGeneration(${pid}, '${jobKey}')">Stop</button>
    `;

    let attempts = 0;
    const maxAttempts = 120; // ~3 minutes at 1.5s interval
    _genPollHandle = poll(async () => {
      attempts += 1;
      try {
        const s = await API.genStatus(pid, jobKey);
        if (s.status === "done") {
          statusEl.textContent = `✓ Added ${s.added} questions`;
          toast(`Generated ${s.added} questions`, "success");
          await refreshDatasetTable(pid);
          return true;
        }
        if (s.status === "error") {
          const msg = s.error || "Generation failed";
          statusEl.textContent = "Error: " + msg;
          toast(msg, "error");
          return true;
        }
        if (s.status === "unknown") {
          statusEl.textContent = "Error: generation job not found";
          toast("Generation job not found - it may have been cleaned up", "error");
          return true;
        }
        if (attempts >= maxAttempts) {
          statusEl.textContent = "Error: generation timeout";
          toast("Generation timeout. Check model connectivity and try again.", "error");
          return true;
        }
        return false;
      } catch (e) {
        const msg = e?.message || "Unable to fetch generation status";
        statusEl.textContent = "Error: " + msg;
        toast(msg, "error");
        return true;
      }
    }, 1500);
  } catch (e) {
    const msg = e?.message || "Failed to start generation";
    statusEl.textContent = "Error: " + msg;
    toast(msg, "error");
  }
}

async function refreshDatasetTable(pid) {
  const items = await API.listItems(pid);
  const wrap = document.getElementById("dataset-table-wrap");
  const countEl = document.getElementById("dataset-count");
  if (countEl) countEl.textContent = `${items.length} items`;
  if (!wrap) return;

  if (!items.length) {
    wrap.innerHTML = '<div class="empty-state">No items yet. Upload documents and generate questions, or add manually.</div>';
    return;
  }

  wrap.innerHTML = `
    <div class="dataset-table-desktop">
      <div class="dataset-table-scroll">
        <table class="data-table dataset-table">
          <thead>
            <tr><th>Query</th><th>Expected answer</th><th>Source</th><th>Cat.</th><th></th></tr>
          </thead>
          <tbody>
            ${items.map(item => `
              <tr id="item-row-${item.id}">
                <td class="col-query"><span class="truncate">${esc(item.query)}</span></td>
                <td class="col-answer"><span class="truncate">${esc(item.expected_answer)}</span></td>
                <td>${_chipHtml(item.source_file || "—", item.source_file || "—")}</td>
                <td>${_chipHtml(item.category, item.category)}</td>
                <td>
                  <div class="btn-row">
                    <button class="btn-secondary btn-sm" onclick="openEditItemModal(${pid}, ${item.id})">Edit</button>
                    <button class="btn-danger btn-sm" onclick="deleteItem(${pid}, ${item.id})">✕</button>
                  </div>
                </td>
              </tr>`).join("")}
          </tbody>
        </table>
      </div>
    </div>
    <div class="dataset-mobile-list">
      ${items.map(item => `
        <div class="dataset-card" id="item-card-${item.id}">
          <div class="dataset-card-header">
            <div class="dataset-card-meta">
              ${_chipHtml(item.source_file || "—", item.source_file || "—")}
              ${_chipHtml(item.category, item.category)}
            </div>
            <div class="btn-row">
              <button class="btn-secondary btn-sm" onclick="openEditItemModal(${pid}, ${item.id})">Edit</button>
              <button class="btn-danger btn-sm" onclick="deleteItem(${pid}, ${item.id})">✕</button>
            </div>
          </div>
          <div class="dataset-card-body">
            <div class="dataset-card-field">
              <div class="dataset-card-label">Query</div>
              <div class="dataset-card-value">${esc(item.query)}</div>
            </div>
            <div class="dataset-card-field">
              <div class="dataset-card-label">Expected answer</div>
              <div class="dataset-card-value">${esc(item.expected_answer)}</div>
            </div>
          </div>
        </div>
      `).join("")}
    </div>
  `;
}

function _itemModalHtml(title, item = {}) {
  // Use current categories for the dropdown
  const catOptions = _categories.map(c =>
    `<option value="${c.name}" ${item.category === c.name ? "selected" : ""}>${c.name}</option>`
  ).join("");

  return `
    <div class="modal-title">${title}</div>
    <div class="form-group">
      <label>QUERY</label>
      <textarea id="mi-query" class="form-control" rows="3">${esc(item.query || "")}</textarea>
    </div>
    <div class="form-group">
      <label>EXPECTED ANSWER</label>
      <textarea id="mi-answer" class="form-control" rows="4">${esc(item.expected_answer || "")}</textarea>
    </div>
    <div class="form-group">
      <label>SOURCE FILE</label>
      <input id="mi-source" class="form-control" value="${esc(item.source_file || "")}" />
    </div>
    <div class="form-group">
      <label>CATEGORY</label>
      <select id="mi-category" class="form-control">
        ${catOptions}
      </select>
    </div>
  `;
}

function openAddItemModal(pid) {
  openModal(_itemModalHtml("Add Item") + `
    <div class="btn-row">
      <button class="btn-primary" onclick="submitAddItem(${pid})">Add</button>
      <button class="btn-secondary" onclick="closeModal()">Cancel</button>
    </div>`);
}

async function submitAddItem(pid) {
  const query = document.getElementById("mi-query").value.trim();
  const expected_answer = document.getElementById("mi-answer").value.trim();
  if (!query || !expected_answer) { toast("Query and answer required", "error"); return; }
  try {
    await API.createItem(pid, {
      query, expected_answer,
      source_file: document.getElementById("mi-source").value.trim(),
      category: document.getElementById("mi-category").value,
    });
    closeModal();
    toast("Item added", "success");
    await refreshDatasetTable(pid);
  } catch (e) { toast(e.message, "error"); }
}

// --- Categories management ---

function openManageCategoriesModal() {
  const listHtml = _categories.map(c => `
    <div style="border-bottom: 1px solid var(--bg-3); padding: 10px 0; display: flex; justify-content: space-between; align-items: center;">
      <div style="flex: 1">
        <div style="font-weight: bold; color: hsl(${_hueForString(c.name)},72%,68%)">${esc(c.name)} ${c.is_builtin ? '<span class="chip">Built-in</span>' : ''}</div>
        <div class="text-muted small">${esc(c.description)}</div>
      </div>
      <div class="btn-row">
        ${!c.is_builtin ? `
          <button class="btn-secondary btn-sm" onclick="openEditCategoryModal('${c.name}')">Edit</button>
          <button class="btn-danger btn-sm" onclick="handleDeleteCategory('${c.name}')">Delete</button>
        ` : ''}
      </div>
    </div>
  `).join("");

  openModal(`
    <div class="modal-title">Gestione Categorie</div>
    <div style="max-height: 300px; overflow-y: auto; margin-bottom: 20px;">
      ${listHtml || '<div class="empty-state">Nessuna categoria personalizzata</div>'}
    </div>
    <hr class="divider" />
    <div class="modal-title" style="font-size: 1.1em; margin-top: 10px;">Nuova Categoria</div>
    <div class="form-group">
      <label>NAME (No spaces)</label>
      <input id="cat-name" class="form-control" placeholder="es. deep_analysis" />
    </div>
    <div class="form-group">
      <label>DESCRIPTION</label>
      <input id="cat-desc" class="form-control" placeholder="Breve descrizione..." />
    </div>
    <div class="form-group">
      <label>LLM PROMPT</label>
      <textarea id="cat-prompt" class="form-control" rows="3" placeholder="Istruzioni per l'LLM..."></textarea>
    </div>
    <div class="btn-row">
      <button class="btn-primary" onclick="submitCreateCategory()">Create</button>
      <button class="btn-secondary" onclick="closeModal()">Close</button>
    </div>
  `);
}

async function submitCreateCategory() {
  const name = document.getElementById("cat-name").value.trim();
  const description = document.getElementById("cat-desc").value.trim();
  const prompt_template = document.getElementById("cat-prompt").value.trim();
  if (!name || !prompt_template) { toast("Name and prompt required", "error"); return; }
  try {
    await API.createCategory({ name, description, prompt_template });
    toast("Category created", "success");
    await refreshCategoryList();
    openManageCategoriesModal(); // Reopen to show list
  } catch (e) { toast(e.message, "error"); }
}

function openEditCategoryModal(name) {
  const cat = _categories.find(c => c.name === name);
  if (!cat) return;
  openModal(`
    <div class="modal-title">Modifica Categoria: ${esc(name)}</div>
    <div class="form-group">
      <label>DESCRIPTION</label>
      <input id="cat-edit-desc" class="form-control" value="${esc(cat.description)}" />
    </div>
    <div class="form-group">
      <label>LLM PROMPT</label>
      <textarea id="cat-edit-prompt" class="form-control" rows="5">${esc(cat.prompt_template)}</textarea>
    </div>
    <div class="btn-row">
      <button class="btn-primary" onclick="submitUpdateCategory('${name}')">Update</button>
      <button class="btn-secondary" onclick="openManageCategoriesModal()">Back</button>
    </div>
  `);
}

async function submitUpdateCategory(name) {
  const description = document.getElementById("cat-edit-desc").value.trim();
  const prompt_template = document.getElementById("cat-edit-prompt").value.trim();
  try {
    await API.updateCategory(name, { description, prompt_template });
    toast("Category updated", "success");
    await refreshCategoryList();
    openManageCategoriesModal();
  } catch (e) { toast(e.message, "error"); }
}

async function handleDeleteCategory(name) {
  if (!confirm(`Sei sicuro di voler eliminare la categoria "${name}"?`)) return;
  try {
    await API.deleteCategory(name);
    toast("Category deleted", "info");
    await refreshCategoryList();
    openManageCategoriesModal();
  } catch (e) { toast(e.message, "error"); }
}

async function openEditItemModal(pid, iid) {
  const items = await API.listItems(pid);
  const item = items.find(i => i.id === iid);
  if (!item) return;
  openModal(_itemModalHtml("Edit Item", item) + `
    <div class="btn-row">
      <button class="btn-primary" onclick="submitEditItem(${pid}, ${iid})">Save</button>
      <button class="btn-secondary" onclick="closeModal()">Cancel</button>
    </div>`);
}

async function submitEditItem(pid, iid) {
  try {
    await API.updateItem(pid, iid, {
      query: document.getElementById("mi-query").value.trim(),
      expected_answer: document.getElementById("mi-answer").value.trim(),
      source_file: document.getElementById("mi-source").value.trim(),
      category: document.getElementById("mi-category").value,
    });
    closeModal();
    toast("Saved", "success");
    await refreshDatasetTable(pid);
  } catch (e) { toast(e.message, "error"); }
}

async function deleteItem(pid, iid) {
  if (!confirm("Delete this item?")) return;
  await API.deleteItem(pid, iid);
  toast("Deleted", "info");
  await refreshDatasetTable(pid);
}

async function exportDataset(pid) {
  const data = await API.exportDataset(pid);
  downloadJson(data, `golden_dataset_project_${pid}.json`);
}

// Aggiungi questa funzione alla fine del file:
async function cancelGeneration(pid, jobKey) {
  try {
    await fetch(`/api/projects/${pid}/dataset/generate/cancel/${jobKey}`, { method: 'POST' });
    toast("Cancellation requested. Finishing current document...", "info");
  } catch (e) {
    toast("Failed to cancel", "error");
  }
}

async function importDatasetJson(pid) {
  const input = document.getElementById("dataset-import-input");
  if (!input.files.length) return;
  const file = input.files[0];

  const reader = new FileReader();
  reader.onload = async (e) => {
    try {
      const data = JSON.parse(e.target.result);
      if (!Array.isArray(data)) {
        throw new Error("Invalid format: expected a JSON array of objects.");
      }

      openModal(`
        <div class="modal-title">Import Dataset</div>
        <p>Trovati ${data.length} elementi nel file JSON.</p>
        <p>Come vuoi procedere con l'importazione?</p>
        <div class="form-group">
            <label>
              <input type="radio" name="import-mode" value="append" checked> Aggiungi agli elementi esistenti
            </label>
        </div>
        <div class="form-group" style="margin-top:10px;">
            <label>
              <input type="radio" name="import-mode" value="replace"> Sovrascrivi (eliminerà tutti gli elementi attuali)
            </label>
        </div>
        <div class="btn-row" style="margin-top: 20px;">
          <button class="btn-primary" id="btn-do-import">Importa</button>
          <button class="btn-secondary" onclick="closeModal()">Annulla</button>
        </div>
      `);

      document.getElementById("btn-do-import").onclick = async () => {
        const btn = document.getElementById("btn-do-import");
        btn.disabled = true;
        btn.textContent = "Importazione...";
        const mode = document.querySelector('input[name="import-mode"]:checked').value;

        try {
          const res = await API.importDataset(pid, { items: data, mode });
          toast(`Importati ${res.imported} elementi`, "success");
          closeModal();
          await refreshDatasetTable(pid);
        } catch (err) {
          toast(err.message, "error");
          btn.disabled = false;
          btn.textContent = "Importa";
        }
      };
    } catch (err) {
      toast("Errore validazione JSON: " + err.message, "error");
    } finally {
      input.value = "";
    }
  };
  reader.readAsText(file);
}
