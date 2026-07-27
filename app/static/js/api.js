/* Thin API wrapper over fetch */
const API = {
  async _req(method, url, body, isForm) {
    const opts = { method, headers: {} };
    if (body && !isForm) {
      opts.headers["Content-Type"] = "application/json";
      opts.body = JSON.stringify(body);
    } else if (body && isForm) {
      opts.body = body;
    }
    const res = await fetch(url, opts);
    if (!res.ok) {
      let msg = `HTTP ${res.status}`;
      try { const j = await res.json(); msg = j.error || msg; } catch { }
      throw new Error(msg);
    }
    return res.json();
  },

  get: (url) => API._req("GET", url),
  post: (url, body) => API._req("POST", url, body),
  put: (url, body) => API._req("PUT", url, body),
  delete: (url) => API._req("DELETE", url),
  upload: (url, form) => API._req("POST", url, form, true),

  // Projects
  listProjects: () => API.get("/api/projects/"),
  getProject: (id) => API.get(`/api/projects/${id}`),
  createProject: (data) => API.post("/api/projects/", data),
  updateProject: (id, data) => API.put(`/api/projects/${id}`, data),
  deleteProject: (id) => API.delete(`/api/projects/${id}`),
  addVersion: (id, data) => API.post(`/api/projects/${id}/versions`, data),

  // Dataset
  listItems: (pid) => API.get(`/api/projects/${pid}/dataset/`),
  createItem: (pid, data) => API.post(`/api/projects/${pid}/dataset/`, data),
  updateItem: (pid, iid, data) => API.put(`/api/projects/${pid}/dataset/items/${iid}`, data),
  deleteItem: (pid, iid) => API.delete(`/api/projects/${pid}/dataset/items/${iid}`),
  exportDataset: (pid) => API.get(`/api/projects/${pid}/dataset/export`),
  importDataset: (pid, data) => API.post(`/api/projects/${pid}/dataset/import`, data),

  // Golden dataset
  listGoldenQuestions: (pid) => API.get(`/api/projects/${pid}/golden/`),

  // Documents
  listDocs: (pid) => API.get(`/api/projects/${pid}/dataset/documents`),
  uploadDoc: (pid, form) => API.upload(`/api/projects/${pid}/dataset/documents`, form),
  deleteDoc: (pid, did) => API.delete(`/api/projects/${pid}/dataset/documents/${did}`),
  generateQs: (pid, data) => API.post(`/api/projects/${pid}/dataset/generate`, data),
  genStatus: (pid, key) => API.get(`/api/projects/${pid}/dataset/generate/status/${key}`),

  // Runs
  listRuns: (pid) => API.get(`/api/projects/${pid}/runs/`),
  createRun: (pid, data) => API.post(`/api/projects/${pid}/runs/`, data),
  updateRun: (pid, rid, data) => API.put(`/api/projects/${pid}/runs/${rid}`, data),
  executeRun: (pid, rid) => API.post(`/api/projects/${pid}/runs/${rid}/execute`),
  evaluateRun: (pid, rid) => API.post(`/api/projects/${pid}/runs/${rid}/evaluate`),
  getRun: (pid, rid) => API.get(`/api/projects/${pid}/runs/${rid}`),
  syncRunQuestions: (pid, rid, data) => API.post(`/api/projects/${pid}/runs/${rid}/questions/sync`, data || {}),
  setRunQuestions: (pid, rid, data) => API.put(`/api/projects/${pid}/runs/${rid}/questions`, data || {}),
  updateRunSelection: (pid, rid, data) => API.put(`/api/projects/${pid}/runs/${rid}/selection`, data),
  selectRunUnprocessed: (pid, rid) => API.post(`/api/projects/${pid}/runs/${rid}/selection/select-unprocessed`),
  getRunSummary: (pid, rid) => API.get(`/api/projects/${pid}/runs/${rid}/summary`),
  getRunProgress: (pid, rid) => API.get(`/api/projects/${pid}/runs/${rid}/progress`),
  resetRunJobs: (pid, rid) => API.post(`/api/projects/${pid}/runs/${rid}/jobs/reset`),
  cancelRunJob: (pid, rid, type) => API.post(
    `/api/projects/${pid}/runs/${rid}/${type === 'run' ? 'execute' : 'evaluate'}/cancel`),
  jobsHealthCheck: (pid) => API.get(`/api/projects/${pid}/runs/health-check`),
  resetStaleJobs: (pid) => API.post(`/api/projects/${pid}/runs/health-check/reset-stale`),
  executeRunMode: (pid, rid, body) => API.post(`/api/projects/${pid}/runs/${rid}/execute`, body),
  evaluateRunMode: (pid, rid, body) => API.post(`/api/projects/${pid}/runs/${rid}/evaluate`, body),
  exportRunData: (pid, rid, withEval) => API.get(`/api/projects/${pid}/runs/${rid}/export-data?with_eval=${withEval ? 1 : 0}`),
  clearResultEvaluation: (pid, rid, resId) => API.delete(`/api/projects/${pid}/runs/${rid}/results/${resId}/evaluation`),
  clearResultAnswer: (pid, rid, resId) => API.delete(`/api/projects/${pid}/runs/${rid}/results/${resId}/answer`),
  deleteRunResult: (pid, rid, resId) => API.delete(`/api/projects/${pid}/runs/${rid}/results/${resId}`),
  exportRun: (pid, rid, ev) => API.get(`/api/projects/${pid}/runs/${rid}/export${ev ? "?evaluated=true" : ""}`),
  deleteRun: (pid, rid) => API.delete(`/api/projects/${pid}/runs/${rid}`),

  // Settings
  getSettings: () => API.get("/api/settings/"),
  saveSettings: (data) => API.put("/api/settings/", data),
  ollamaModels: () => API.get("/api/settings/ollama/models"),
  ollamaStatus: () => API.get("/api/settings/ollama/status"),

  // Categories
  getCategories: () => API.get("/api/settings/categories"),
  createCategory: (data) => API.post("/api/settings/categories", data),
  updateCategory: (name, data) => API.put(`/api/settings/categories/${name}`, data),
  deleteCategory: (name) => API.delete(`/api/settings/categories/${name}`),
};
