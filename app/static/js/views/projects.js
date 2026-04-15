/* Projects: sidebar list + new project modal */

async function loadProjects() {
  const projects = await API.listProjects();
  renderProjectList(projects);
}

function renderProjectList(projects) {
  const nav = document.getElementById("project-list");
  if (!projects.length) {
    nav.innerHTML = '<div class="nav-empty">No projects yet</div>';
    return;
  }
  nav.innerHTML = projects.map(p => `
    <div class="nav-project" data-pid="${p.id}" onclick="openProject(${p.id})">
      <div class="nav-project-dot"></div>
      <span class="nav-project-name">${esc(p.name)}</span>
      <span class="nav-project-meta">${p.dataset_size || 0}</span>
    </div>
  `).join("");
}

function openNewProjectModal() {
  openModal(`
    <div class="modal-title">New Project</div>
    <div class="form-group">
      <label>PROJECT NAME</label>
      <input id="np-name" class="form-control" placeholder="e.g. Cagliari FAQ RAG" />
    </div>
    <div class="form-group">
      <label>RAG ENDPOINT</label>
      <input id="np-endpoint" class="form-control" placeholder="http://localhost:8080" />
    </div>
    <div class="form-group">
      <label>DESCRIPTION (optional)</label>
      <textarea id="np-desc" class="form-control" rows="2"></textarea>
    </div>
    <div class="btn-row">
      <button class="btn-primary" onclick="submitNewProject()">Create</button>
      <button class="btn-secondary" onclick="closeModal()">Cancel</button>
    </div>
  `);
  setTimeout(() => document.getElementById("np-name")?.focus(), 50);
}

async function submitNewProject() {
  const name = document.getElementById("np-name").value.trim();
  const endpoint = document.getElementById("np-endpoint").value.trim();
  const description = document.getElementById("np-desc").value.trim();
  if (!name || !endpoint) { toast("Name and endpoint are required", "error"); return; }
  try {
    const res = await API.createProject({ name, endpoint, description });
    closeModal();
    toast("Project created", "success");
    await loadProjects();
    openProject(res.id);
  } catch (e) { toast(e.message, "error"); }
}
