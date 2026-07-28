/* App entry point */

let _currentProjectId = null;
const TABS = ["dataset", "runs"];

// ── Boot ──────────────────────────────────────────────────────────────────────
document.addEventListener("DOMContentLoaded", async () => {
  await loadProjects();

  document.getElementById("btn-new-project").addEventListener("click", openNewProjectModal);
  document.getElementById("btn-settings").addEventListener("click", renderSettingsView);
  document.getElementById("btn-home-settings").addEventListener("click", renderSettingsView);
});

function closeCurrentProject() {
  _currentProjectId = null;
  document.querySelectorAll(".nav-project").forEach(el => el.classList.remove("active"));
  showView("view-welcome");
}

// ── Project navigation ────────────────────────────────────────────────────────
async function openProject(pid) {
  _currentProjectId = pid;

  // Highlight sidebar
  document.querySelectorAll(".nav-project").forEach(el => {
    el.classList.toggle("active", parseInt(el.dataset.pid) === pid);
  });

  showView("view-project");

  const project = await API.getProject(pid);
  const view = document.getElementById("view-project");

  const versionsHtml = project.versions?.length
    ? project.versions.map(v =>
      `<span class="chip" style="cursor:pointer" title="${esc(v.notes || "")}">${esc(v.version)}</span>`
    ).join(" ")
    : "";

  view.innerHTML = `
    <div class="project-header">
      <div class="project-title-row">
        <span class="project-title">${esc(project.name)}</span>
        <span class="project-endpoint">${esc(project.endpoint)}</span>
        <button type="button" class="btn-secondary btn-sm"
                onclick="handleHeaderTest(this, '${esc(project.endpoint)}')"
                title="Test connessione">Test</button>
        ${versionsHtml}
        <div style="margin-left:auto;display:flex;gap:8px;align-items:center">
          <button class="btn-secondary btn-sm" onclick="closeCurrentProject()" title="Close current project">← Home</button>
          <button class="btn-secondary btn-sm" onclick="renderSettingsView()" title="Open settings">⚙ Settings</button>
          <button class="btn-icon" style="font-size:13px" onclick="openEditProjectModal(${pid})" title="Edit project">✎</button>
        </div>
      </div>
      ${project.description ? `<p class="text-muted" style="margin-bottom:8px">${esc(project.description)}</p>` : ""}
      <div class="tab-bar">
        <button class="tab-btn active" data-tab="dataset" onclick="switchTab('dataset', ${pid})">Dataset</button>
        <button class="tab-btn" data-tab="runs" onclick="switchTab('runs', ${pid})">Runs</button>
        <button class="tab-btn" data-tab="compare" onclick="switchTab('compare', ${pid})">Compare</button>
        <button class="tab-btn" data-tab="judges" onclick="switchTab('judges', ${pid})">Giudici</button>
      </div>
    </div>
    <div id="tab-dataset" class="tab-content active"></div>
    <div id="tab-runs" class="tab-content"></div>
    <div id="tab-compare" class="tab-content"></div>
    <div id="tab-judges" class="tab-content"></div>
  `;

  await renderDatasetTab(pid);
}

async function switchTab(tabName, pid) {
  document.querySelectorAll(".tab-btn").forEach(b => b.classList.toggle("active", b.dataset.tab === tabName));
  document.querySelectorAll(".tab-content").forEach(c => c.classList.remove("active"));
  document.getElementById(`tab-${tabName}`).classList.add("active");

  if (tabName === "dataset") await renderDatasetTab(pid);
  if (tabName === "runs") await renderRunsTab(pid);
  if (tabName === "compare") await renderCompareTab(pid);
  if (tabName === "judges") await renderJudgesTab(pid);
}

// ── Edit project modal ────────────────────────────────────────────────────────
function openEditProjectModal(pid) {
  API.getProject(pid).then(p => {
    openModal(`
      <div class="modal-title">Edit Project</div>
      <div class="form-group">
        <label>PROJECT NAME</label>
        <input id="ep-name" class="form-control" value="${esc(p.name)}" />
      </div>
      <div class="form-group">
        <label>RAG ENDPOINT</label>
        <div style="display: flex; gap: 8px; align-items: center;">
          <input id="ep-endpoint" class="form-control" value="${esc(p.endpoint)}" style="flex:1" />
          <button type="button" class="btn-secondary btn-sm" id="ep-test-btn"
                  onclick="testEditProjectEndpoint()">Test</button>
        </div>
      </div>
      <div class="form-group">
        <label>DESCRIPTION</label>
        <textarea id="ep-desc" class="form-control">${esc(p.description || "")}</textarea>
      </div>
      <hr class="divider">
      <div class="form-group">
        <label>ADD VERSION</label>
        <div class="inline-edit-row">
          <input id="ep-version" class="form-control" placeholder="v2" />
          <input id="ep-vnotes" class="form-control" placeholder="Notes (optional)" />
          <button class="btn-secondary btn-sm" onclick="submitAddVersion(${pid})">Add</button>
        </div>
      </div>
      <div class="btn-row" style="margin-top:8px">
        <button class="btn-primary" onclick="submitEditProject(${pid})">Save</button>
        <button class="btn-danger" onclick="confirmDeleteProject(${pid})">Delete Project</button>
        <button class="btn-secondary" onclick="closeModal()">Cancel</button>
      </div>
    `);
  });
}

async function submitEditProject(pid) {
  try {
    await API.updateProject(pid, {
      name: document.getElementById("ep-name").value.trim(),
      endpoint: document.getElementById("ep-endpoint").value.trim(),
      description: document.getElementById("ep-desc").value.trim(),
    });
    closeModal();
    toast("Project updated", "success");
    await loadProjects();
    await openProject(pid);
  } catch (e) { toast(e.message, "error"); }
}

async function submitAddVersion(pid) {
  const version = document.getElementById("ep-version").value.trim();
  if (!version) { toast("Version string required", "error"); return; }
  try {
    await API.addVersion(pid, {
      version,
      notes: document.getElementById("ep-vnotes").value.trim(),
    });
    toast(`Version ${version} added`, "success");
    closeModal();
    await openProject(pid);
  } catch (e) { toast(e.message, "error"); }
}

async function confirmDeleteProject(pid) {
  if (!confirm("Delete this project and ALL its data? This cannot be undone.")) return;
  await API.deleteProject(pid);
  closeModal();
  toast("Project deleted", "info");
  _currentProjectId = null;
  showView("view-welcome");
  await loadProjects();
}

async function testEditProjectEndpoint() {
  const input = document.getElementById('ep-endpoint');
  const endpoint = input ? input.value.trim() : '';
  const btn = document.getElementById('ep-test-btn');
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
