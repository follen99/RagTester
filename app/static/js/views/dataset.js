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
          <select id="gen-doc-select" class="form-control" style="max-width:280px">
            <option value="">All documents</option>
          </select>
          <input id="gen-n" type="number" class="form-control" style="max-width:80px" value="5" min="1" max="20" />
          <button class="btn-primary btn-sm" onclick="startGeneration(${pid})">Generate</button>
        </div>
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
            <button class="btn-secondary btn-sm" onclick="exportDataset(${pid})">Export JSON</button>
          </div>
        </div>
        <div id="dataset-table-wrap"></div>
      </div>
    </div>
  `;

  await refreshDocList(pid);
  await refreshDatasetTable(pid);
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
  const statusEl = document.getElementById("gen-status");
  statusEl.innerHTML = '<span class="spinner"></span> Generating…';

  try {
    const res = await API.generateQs(pid, { doc_id: docId || undefined, n_questions: n });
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
          statusEl.textContent = "Error: generation job not found or expired";
          toast("Generation job not found or expired", "error");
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

  wrap.innerHTML = `<table class="data-table">
    <thead>
      <tr><th>Query</th><th>Expected answer</th><th>Source</th><th>Cat.</th><th></th></tr>
    </thead>
    <tbody>
      ${items.map(item => `
        <tr id="item-row-${item.id}">
          <td class="col-query"><span class="truncate" style="max-width:280px">${esc(item.query)}</span></td>
          <td class="col-answer"><span class="truncate" style="max-width:220px">${esc(item.expected_answer)}</span></td>
          <td><span class="chip">${esc(item.source_file || "—")}</span></td>
          <td><span class="chip">${esc(item.category)}</span></td>
          <td>
            <div class="btn-row">
              <button class="btn-secondary btn-sm" onclick="openEditItemModal(${pid}, ${item.id})">Edit</button>
              <button class="btn-danger btn-sm" onclick="deleteItem(${pid}, ${item.id})">✕</button>
            </div>
          </td>
        </tr>`).join("")}
    </tbody>
  </table>`;
}

function _itemModalHtml(title, item = {}) {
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
        ${["standard","edge_case","adversarial","factual"].map(c =>
          `<option value="${c}" ${item.category === c ? "selected" : ""}>${c}</option>`
        ).join("")}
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
