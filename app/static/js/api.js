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
  // evalId opzionale (Fase 3): quale evaluation_versions leggere — default baseline lato server.
  getRun: (pid, rid, evalId) => API.get(`/api/projects/${pid}/runs/${rid}${evalId ? `?eval_id=${evalId}` : ""}`),
  syncRunQuestions: (pid, rid, data) => API.post(`/api/projects/${pid}/runs/${rid}/questions/sync`, data || {}),
  setRunQuestions: (pid, rid, data) => API.put(`/api/projects/${pid}/runs/${rid}/questions`, data || {}),
  updateRunSelection: (pid, rid, data) => API.put(`/api/projects/${pid}/runs/${rid}/selection`, data),
  selectRunUnprocessed: (pid, rid) => API.post(`/api/projects/${pid}/runs/${rid}/selection/select-unprocessed`),
  getRunSummary: (pid, rid, evalId) => API.get(`/api/projects/${pid}/runs/${rid}/summary${evalId ? `?eval_id=${evalId}` : ""}`),
  getRunProgress: (pid, rid, evalId, slim) => {
    const params = new URLSearchParams();
    if (evalId) params.set("eval_id", evalId);
    if (slim) params.set("slim", "1");
    const qs = params.toString();
    return API.get(`/api/projects/${pid}/runs/${rid}/progress${qs ? `?${qs}` : ""}`);
  },
  getRunResult: (pid, rid, resultId, evalId) => API.get(`/api/projects/${pid}/runs/${rid}/results/${resultId}${evalId ? `?eval_id=${evalId}` : ""}`),
  resetRunJobs: (pid, rid) => API.post(`/api/projects/${pid}/runs/${rid}/jobs/reset`),
  cancelRunJob: (pid, rid, type) => API.post(
    `/api/projects/${pid}/runs/${rid}/${type === 'run' ? 'execute' : 'evaluate'}/cancel`),
  jobsHealthCheck: (pid) => API.get(`/api/projects/${pid}/runs/health-check`),
  resetStaleJobs: (pid) => API.post(`/api/projects/${pid}/runs/health-check/reset-stale`),
  executeRunMode: (pid, rid, body) => API.post(`/api/projects/${pid}/runs/${rid}/execute`, body),
  // body: {mode: 'resume'|'overwrite'|'new', version_id?, provider_id?, judge_model?, judge_temperature?, label?}
  evaluateRunMode: (pid, rid, body) => API.post(`/api/projects/${pid}/runs/${rid}/evaluate`, body),
  exportRunData: (pid, rid, withEval, evalId) => API.get(
    `/api/projects/${pid}/runs/${rid}/export-data?with_eval=${withEval ? 1 : 0}${evalId ? `&eval_id=${evalId}` : ""}`),
  clearResultEvaluation: (pid, rid, resId, evalId) => API.delete(
    `/api/projects/${pid}/runs/${rid}/results/${resId}/evaluation${evalId ? `?eval_id=${evalId}` : ""}`),
  clearResultAnswer: (pid, rid, resId) => API.delete(`/api/projects/${pid}/runs/${rid}/results/${resId}/answer`),
  deleteRunResult: (pid, rid, resId) => API.delete(`/api/projects/${pid}/runs/${rid}/results/${resId}`),
  exportRun: (pid, rid, ev) => API.get(`/api/projects/${pid}/runs/${rid}/export${ev ? "?evaluated=true" : ""}`),
  deleteRun: (pid, rid) => API.delete(`/api/projects/${pid}/runs/${rid}`),

  // Evaluation versions (Fase 3 — multi-giudice)
  listRunEvaluations: (pid, rid) => API.get(`/api/projects/${pid}/runs/${rid}/evaluations`),
  deleteRunEvaluation: (pid, rid, versionId) => API.delete(`/api/projects/${pid}/runs/${rid}/evaluations/${versionId}`),

  // Settings
  getSettings: () => API.get("/api/settings/"),
  saveSettings: (data) => API.put("/api/settings/", data),
  ollamaModels: () => API.get("/api/settings/ollama/models"),
  ollamaStatus: () => API.get("/api/settings/ollama/status"),

  // LLM provider registry (Fase 3)
  listProviders: () => API.get("/api/settings/providers/"),
  createProvider: (data) => API.post("/api/settings/providers/", data),
  updateProvider: (id, data) => API.put(`/api/settings/providers/${id}`, data),
  deleteProvider: (id) => API.delete(`/api/settings/providers/${id}`),
  testProvider: (id) => API.post(`/api/settings/providers/${id}/test`),
  // Testa il modello ESATTO che verrà usato come giudice: {provider_id: int|null, model: str}
  testJudgeModel: (body) => API.post("/api/settings/providers/test-model", body),

  // Rate limits per modello-giudice (Fase 3): un limite per (provider, modello),
  // non più un unico budget globale — vedi Impostazioni → Rate Limits.
  listRateLimits: () => API.get("/api/settings/rate-limits/"),
  saveRateLimits: (scopeKey, data) => API.put(`/api/settings/rate-limits/${scopeKey}`, data),
  resetRateLimitUsage: (scopeKey) => API.post(`/api/settings/rate-limits/${scopeKey}/reset-usage`),

  // Categories
  getCategories: () => API.get("/api/settings/categories"),
  createCategory: (data) => API.post("/api/settings/categories", data),
  updateCategory: (name, data) => API.put(`/api/settings/categories/${name}`, data),
  deleteCategory: (name) => API.delete(`/api/settings/categories/${name}`),

  // Confronto fra giudici (Fase 3) — a livello di progetto, attraversa più run
  listProjectJudges: (pid) => API.get(`/api/projects/${pid}/judges/`),
  judgeAgreement: (pid, body) => API.post(`/api/projects/${pid}/judges/agreement`, body),
  judgeDisagreements: (pid, body) => API.post(`/api/projects/${pid}/judges/disagreements`, body),
  // Stabilità test-retest: richiede >= 2 valutazioni dello stesso giudice sulla stessa run
  judgeSelfConsistency: (pid, body) => API.post(`/api/projects/${pid}/judges/self-consistency`, body),

  // Export multi-giudice (Fase 3, §7.5) — testuali (CSV/MD), non passano da _req
  // perché quella wrapper forza sempre res.json().
  exportRunMultiJudge: (pid, rid) => API.get(`/api/projects/${pid}/runs/${rid}/export-multi-judge`),

  // Campagna di meta-valutazione (Cap. 4 Parte II della tesi): reticolo
  // giudice × generatore su substrato congelato — services/judge_campaign.py
  campaignPreflight: (pid, body) => API.post(`/api/projects/${pid}/judges/campaign/preflight`, body),
  createCampaign: (pid, body) => API.post(`/api/projects/${pid}/judges/campaign`, body),
  listJudgeCampaigns: (pid) => API.get(`/api/projects/${pid}/judges/campaign`),
  getCampaign: (pid, cid) => API.get(`/api/projects/${pid}/judges/campaign/${cid}`),
  renameCampaign: (pid, cid, name) => API.put(`/api/projects/${pid}/judges/campaign/${cid}`, { name }),
  campaignDeletionPreview: (pid, cid) => API.get(`/api/projects/${pid}/judges/campaign/${cid}/deletion-preview`),
  // purge=true cancella anche le valutazioni prodotte dalla campagna: irreversibile.
  deleteCampaign: (pid, cid, purge) =>
    API.delete(`/api/projects/${pid}/judges/campaign/${cid}${purge ? "?purge_evaluations=1" : ""}`),
  startCampaign: (pid, cid) => API.post(`/api/projects/${pid}/judges/campaign/${cid}/start`),
  cancelCampaign: (pid, cid) => API.post(`/api/projects/${pid}/judges/campaign/${cid}/cancel`),
  retryCampaignCell: (pid, cid, cellId) => API.post(`/api/projects/${pid}/judges/campaign/${cid}/cells/${cellId}/retry`),
  campaignSubstratePreview: (pid, cid, body) => API.post(`/api/projects/${pid}/judges/campaign/${cid}/substrate/preview`, body || {}),
  campaignSubstrateExtend: (pid, cid, body) => API.post(`/api/projects/${pid}/judges/campaign/${cid}/substrate/extend`, body || {}),
  campaignRepetitionDiagnostics: (pid, cid) => API.get(`/api/projects/${pid}/judges/campaign/${cid}/repetition-diagnostics`),
  queueCampaignRepetitions: (pid, cid, body) => API.post(`/api/projects/${pid}/judges/campaign/${cid}/repetitions`, body),
  // Allineamento della matrice a una ripetizione bersaglio (un solo giudice
  // aggiunto dopo o l'intera campagna) — services/judge_campaign.py::align_campaign_to_repetition
  campaignRepetitionPlan: (pid, cid, target) =>
    API.get(`/api/projects/${pid}/judges/campaign/${cid}/repetition-plan${target ? `?target=${target}` : ""}`),
  campaignRepetitionsAlign: (pid, cid, body) => API.post(`/api/projects/${pid}/judges/campaign/${cid}/repetitions/align`, body || {}),
  // Aggiunta di un giudice a campagna già congelata (§4.10.5)
  campaignJudgesPreflight: (pid, cid, body) => API.post(`/api/projects/${pid}/judges/campaign/${cid}/judges/preflight`, body),
  campaignAddJudges: (pid, cid, body) => API.post(`/api/projects/${pid}/judges/campaign/${cid}/judges`, body),
  // Ripulitura di una cella bloccata su punteggio -1 (es. giudice 'thinking' pre-fix)
  purgeCampaignCell: (pid, cid, cellId) => API.post(`/api/projects/${pid}/judges/campaign/${cid}/cells/${cellId}/purge`, { confirm: true }),
  // Priorità di esecuzione manuale per run (agosto 2026): valori più bassi eseguono prima
  campaignRunPriorities: (pid, cid) => API.get(`/api/projects/${pid}/judges/campaign/${cid}/run-priorities`),
  campaignSetRunPriority: (pid, cid, runId, priority) =>
    API.put(`/api/projects/${pid}/judges/campaign/${cid}/runs/${runId}/priority`, { priority }),
  campaignSetRunEnabled: (pid, cid, runId, enabled) =>
    API.put(`/api/projects/${pid}/judges/campaign/${cid}/runs/${runId}/enabled`, { enabled }),
  campaignSetJudgeEnabled: (pid, cid, judgeModel, providerKind, enabled) =>
    API.post(`/api/projects/${pid}/judges/campaign/${cid}/judges/enabled`, { judge_model: judgeModel, provider_kind: providerKind, enabled }),
  campaignStats: (pid, cid, metric, repetition) =>
    API.get(`/api/projects/${pid}/judges/campaign/${cid}/stats?metric=${encodeURIComponent(metric)}&repetition=${repetition}`),
  campaignNoiseFloor: (pid, cid, judgeModel, metric) =>
    API.get(`/api/projects/${pid}/judges/campaign/${cid}/noise-floor?judge_model=${encodeURIComponent(judgeModel)}&metric=${encodeURIComponent(metric)}`),
  campaignBootstrap: (pid, cid, body) => API.post(`/api/projects/${pid}/judges/campaign/${cid}/bootstrap`, body),

  // Identità dei modelli (override manuale famiglia/base_id) — globale, come i provider
  listModelAliases: () => API.get("/api/settings/model-aliases"),
  upsertModelAlias: (rawName, body) => API.put(`/api/settings/model-aliases/${encodeURIComponent(rawName)}`, body),
  deleteModelAlias: (rawName) => API.delete(`/api/settings/model-aliases/${encodeURIComponent(rawName)}`),
  previewModelIdentity: (names) => API.post("/api/settings/model-aliases/preview", { names }),
};

// Download di un export testuale (CSV/MD) da una rotta POST sotto /judges/.
// Non usa API._req perché quella forza sempre res.json(): qui la risposta è
// testo grezzo con Content-Disposition, scaricato come file.
async function downloadJudgeExport(pid, path, body, filename, mime) {
  const res = await fetch(`/api/projects/${pid}/judges/${path}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body || {}),
  });
  if (!res.ok) {
    let msg = `HTTP ${res.status}`;
    try { const j = await res.json(); msg = j.error || msg; } catch { }
    throw new Error(msg);
  }
  const blob = new Blob([await res.text()], { type: mime });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  URL.revokeObjectURL(url);
}
