/* Runs tab: create/execute/evaluate runs, live progress, results */

let _runPollHandle = null;

async function renderRunsTab(pid) {
  const tab = document.getElementById("tab-runs");
  tab.innerHTML = `
    <div class="section-gap">
      <div class="card">
        <div class="panel-header">
          <span class="panel-title">Test Runs</span>
          <button class="btn-primary btn-sm" onclick="openNewRunModal(${pid})">＋ New Run</button>
        </div>
        <div id="runs-list"><div class="empty-state">No runs yet</div></div>
      </div>
    </div>
    <div id="run-detail-wrap"></div>
  `;
  await refreshRunsList(pid);
}

async function refreshRunsList(pid) {
  const runs = await API.listRuns(pid);
  const el = document.getElementById("runs-list");
  if (!el) return;
  if (!runs.length) {
    el.innerHTML = '<div class="empty-state">No runs yet. Create one to start testing.</div>';
    return;
  }

  el.innerHTML = `<table class="data-table">
    <thead>
      <tr>
        <th>Name</th><th>Model</th><th>Items</th><th>Evaluated</th>
        <th>Avg Score</th><th>Status</th><th>Created</th><th></th>
      </tr>
    </thead>
    <tbody>
      ${runs.map(r => {
        const avgScore = r.evaluated_count > 0 ? "—" : "—";
        return `<tr>
          <td><b>${esc(r.name)}</b></td>
          <td class="text-mono" style="font-size:11px">${esc(r.rag_model || "—")}</td>
          <td class="text-mono">${r.success_count || 0}/${r.total_items || 0}</td>
          <td class="text-mono">${r.evaluated_count || 0}/${r.success_count || 0}</td>
          <td>—</td>
          <td>${statusBadge(r.status)}</td>
          <td class="text-muted">${r.created_at.slice(0, 10)}</td>
          <td>
            <div class="btn-row">
              <button class="btn-secondary btn-sm" onclick="openRunDetail(${pid}, ${r.id})">View</button>
              ${r.status === "pending" ? `<button class="btn-primary btn-sm" onclick="executeRun(${pid}, ${r.id})">Run</button>` : ""}
              ${r.status === "completed" ? `<button class="btn-secondary btn-sm" onclick="startEvaluation(${pid}, ${r.id})">Evaluate</button>` : ""}
              <button class="btn-danger btn-sm" onclick="deleteRun(${pid}, ${r.id})">✕</button>
            </div>
          </td>
        </tr>`;
      }).join("")}
    </tbody>
  </table>`;
}

function openNewRunModal(pid) {
  openModal(`
    <div class="modal-title">New Test Run</div>
    <div class="form-group">
      <label>RUN NAME</label>
      <input id="nr-name" class="form-control" placeholder="e.g. qwen3.5 baseline v1" />
    </div>
    <div class="form-group">
      <label>ENDPOINT OVERRIDE <span class="text-muted">(leave blank to use project endpoint)</span></label>
      <input id="nr-endpoint" class="form-control" placeholder="http://localhost:8080" />
    </div>
    <div class="form-group">
      <label>RAG MODEL</label>
      <input id="nr-rag-model" class="form-control" placeholder="qwen3.5:4b-q4_K_M" />
    </div>
    <div class="form-group">
      <label>EMBEDDING MODEL</label>
      <input id="nr-emb-model" class="form-control" placeholder="nomic-embed-text" />
    </div>
    <div class="form-group">
      <label>TOP-K</label>
      <input id="nr-top-k" type="number" class="form-control" value="8" min="1" max="50" />
    </div>
    <div class="btn-row">
      <button class="btn-primary" onclick="submitNewRun(${pid})">Create</button>
      <button class="btn-secondary" onclick="closeModal()">Cancel</button>
    </div>
  `);
  setTimeout(() => document.getElementById("nr-name")?.focus(), 50);
}

async function submitNewRun(pid) {
  const name = document.getElementById("nr-name").value.trim();
  if (!name) { toast("Run name is required", "error"); return; }
  try {
    const res = await API.createRun(pid, {
      name,
      endpoint: document.getElementById("nr-endpoint").value.trim() || undefined,
      rag_model: document.getElementById("nr-rag-model").value.trim() || undefined,
      embedding_model: document.getElementById("nr-emb-model").value.trim() || undefined,
      top_k: parseInt(document.getElementById("nr-top-k").value || "8"),
    });
    closeModal();
    toast("Run created", "success");
    await refreshRunsList(pid);
    // Auto-open detail
    await openRunDetail(pid, res.id);
  } catch (e) { toast(e.message, "error"); }
}

async function executeRun(pid, rid, overrideMode = null) {
  // Se non specifichiamo il mode, controlliamo lo stato della run prima
  if (!overrideMode) {
    const runData = await API.getRun(pid, rid);
    const run = runData.run;
    const hasResults = runData.results.some(r => r.status !== 'pending');
    
    if (hasResults && run.status !== 'running') {
      openModal(`
        <div class="modal-title">Riprendi Run</div>
        <p style="font-size: 14px; margin-bottom: 20px;">Questa run contiene già dei risultati. Cosa vuoi fare?</p>
        <div class="btn-row" style="flex-direction: column; gap: 10px;">
          <button class="btn-primary" style="width:100%" onclick="executeRun(${pid}, ${rid}, 'resume'); closeModal();">Riprendi (esegui solo i pending)</button>
          <button class="btn-secondary" style="width:100%" onclick="executeRun(${pid}, ${rid}, 'append'); closeModal();">Aggiungi Mancanti (allinea al nuovo golden dataset)</button>
          <button class="btn-danger" style="width:100%" onclick="if(confirm('Vuoi davvero sovrascrivere tutto perdendo i vecchi risultati?')) { executeRun(${pid}, ${rid}, 'overwrite'); closeModal(); }">Sovrascrivi Tutto</button>
        </div>
      `);
      return;
    }
    overrideMode = 'resume';
  }

  try {
    await fetch(`/api/projects/${pid}/runs/${rid}/execute`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ mode: overrideMode })
    });
    toast("Run started", "info");
    await refreshRunsList(pid);
    await openRunDetail(pid, rid);
    _startRunPolling(pid, rid);
  } catch (e) { toast("Failed to execute run", "error"); }
}

async function startEvaluation(pid, rid) {
  try {
    await API.evaluateRun(pid, rid);
    toast("Evaluation started", "info");
    _startEvalPolling(pid, rid);
  } catch (e) { toast(e.message, "error"); }
}

async function deleteRun(pid, rid) {
  if (!confirm("Delete this run and all its results?")) return;
  await API.deleteRun(pid, rid);
  toast("Deleted", "info");
  document.getElementById("run-detail-wrap").innerHTML = "";
  await refreshRunsList(pid);
}

// ── Progress polling ──────────────────────────────────────────────────────────

function _startRunPolling(pid, rid) {
  if (_runPollHandle) _runPollHandle.stop();
  _runPollHandle = poll(async () => {
    const prog = await API.getRunProgress(pid, rid);
    const rp = prog.run || {};
    _updateProgressUI(rid, rp, "run");
    if (rp.status === "done" || rp.status === "error") {
      await refreshRunsList(pid);
      await openRunDetail(pid, rid);
      return true;
    }
    return false;
  }, 1200);
}

function _startEvalPolling(pid, rid) {
  const key = `eval_${rid}`;
  const poller = poll(async () => {
    const prog = await API.getRunProgress(pid, rid);
    const ep = prog.eval || {};
    _updateProgressUI(rid, ep, "eval");
    if (ep.status === "done" || ep.status === "error") {
      await refreshRunsList(pid);
      await openRunDetail(pid, rid);
      poller.stop();
      return true;
    }
    return false;
  }, 1500);
}

function _updateProgressUI(rid, prog, type) {
  const el = document.getElementById(`progress-${type}-${rid}`);
  if (!el) return;
  const pct = prog.total > 0 ? Math.round((prog.done / prog.total) * 100) : 0;
  el.innerHTML = `
    <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:4px">
      <span class="text-muted" style="font-size:11px">${prog.current_query ? esc(prog.current_query.slice(0, 60)) + "…" : prog.status}</span>
      <div>
        <span class="text-mono" style="font-size:11px; margin-right: 8px;">${prog.done || 0}/${prog.total || "?"}</span>
        ${(prog.status === 'running' || prog.status === 'starting') ? `<button class="btn-danger btn-sm" onclick="cancelJob(${rid}, '${type}')">Stop</button>` : ''}
      </div>
    </div>
    <div class="progress-wrap"><div class="progress-bar" style="width:${pct}%"></div></div>
  `;
}

async function cancelJob(rid, type) {
  const endpoint = type === 'run' ? `/api/projects/${_currentPid}/runs/${rid}/execute/cancel` : `/api/projects/${_currentPid}/runs/${rid}/evaluate/cancel`;
  try {
    await fetch(endpoint, { method: 'POST' });
    toast("Stopping...", "info");
  } catch(e) {}
}

// ── Run detail ────────────────────────────────────────────────────────────────

async function openRunDetail(pid, rid) {
  const [runData, summary] = await Promise.all([
    API.getRun(pid, rid),
    API.getRunSummary(pid, rid),
  ]);
  const { run, results } = runData;
  const wrap = document.getElementById("run-detail-wrap");

  const hasEvals = results.some(r => r.answer_correctness != null);
  const isRunning = ["pending", "running"].includes(run.status);
  const isComplete = run.status === "completed";

  wrap.innerHTML = `
    <div class="card">
      <div class="panel-header">
        <div>
          <span class="panel-title">${esc(run.name)}</span>
          <span style="margin-left:10px">${statusBadge(run.status)}</span>
        </div>
        <div class="btn-row">
          ${isComplete ? `<button class="btn-secondary btn-sm" onclick="startEvaluation(${pid}, ${rid})">▶ Evaluate</button>` : ""}
          ${isRunning ? `<button class="btn-primary btn-sm" onclick="executeRun(${pid}, ${rid})">▶ Execute</button>` : ""}
          <button class="btn-secondary btn-sm" onclick="exportRunData(${pid}, ${rid}, false)">Export</button>
          ${hasEvals ? `<button class="btn-secondary btn-sm" onclick="exportRunData(${pid}, ${rid}, true)">Export+Eval</button>` : ""}
        </div>
      </div>

      <!-- Run metadata chips -->
      <div class="btn-row" style="margin-bottom:16px;flex-wrap:wrap">
        <span class="chip">model: ${esc(run.rag_model || "—")}</span>
        <span class="chip">embed: ${esc(run.embedding_model || "—")}</span>
        <span class="chip">top_k: ${run.top_k || "—"}</span>
        <span class="chip">endpoint: ${esc(run.endpoint || "—")}</span>
      </div>

      <!-- Progress area -->
      <div id="progress-run-${rid}"></div>
      <div id="progress-eval-${rid}"></div>

      <!-- Summary metrics (shown when evaluated) -->
      ${hasEvals ? _renderSummaryMetrics(summary) : ""}

      <!-- Results table -->
      <div id="results-table-${rid}">
        ${_renderResultsTable(results, hasEvals)}
      </div>
    </div>
  `;

  if (isRunning) _startRunPolling(pid, rid);
}

function _renderSummaryMetrics(s) {
  const fmt = v => v != null ? Math.round(v) : "—";
  return `
    <div class="metrics-grid" style="margin-bottom:20px">
      <div class="metric-card">
        <div class="metric-label">Correctness</div>
        <div class="metric-value">${fmt(s.avg_correctness)}<span class="metric-unit">/100</span></div>
      </div>
      <div class="metric-card">
        <div class="metric-label">Ctx Relevance</div>
        <div class="metric-value">${fmt(s.avg_relevance)}<span class="metric-unit">/100</span></div>
      </div>
      <div class="metric-card">
        <div class="metric-label">Faithfulness</div>
        <div class="metric-value">${fmt(s.avg_faithfulness)}<span class="metric-unit">/100</span></div>
      </div>
      <div class="metric-card">
        <div class="metric-label">Ans Relevance</div>
        <div class="metric-value">${fmt(s.avg_answer_relevance)}<span class="metric-unit">/100</span></div>
      </div>
      <div class="metric-card">
        <div class="metric-label">Avg Latency</div>
        <div class="metric-value">${s.avg_latency != null ? s.avg_latency.toFixed(1) : "—"}<span class="metric-unit">s</span></div>
      </div>
      <div class="metric-card">
        <div class="metric-label">Evaluated</div>
        <div class="metric-value">${s.evaluated_count || 0}<span class="metric-unit">/${s.total_count || 0}</span></div>
      </div>
    </div>`;
}

function _renderResultsTable(results, hasEvals) {
  if (!results.length) return '<div class="empty-state">No results yet</div>';
  return `<table class="data-table">
    <thead>
      <tr>
        <th>#</th><th>Query</th><th>Status</th><th>Latency</th>
        ${hasEvals ? "<th>Correct</th><th>Faith.</th><th>Rel.</th>" : ""}
        <th></th>
      </tr>
    </thead>
    <tbody>
      ${results.map((r, i) => `
        <tr>
          <td class="text-mono text-muted">${i + 1}</td>
          <td class="col-query"><span class="truncate" style="max-width:260px">${esc(r.query)}</span></td>
          <td>${statusBadge(r.status)}</td>
          <td class="text-mono">${r.latency_sec != null ? r.latency_sec.toFixed(2) + "s" : "—"}</td>
          ${hasEvals ? `
            <td>${scorePill(r.answer_correctness)}</td>
            <td>${scorePill(r.faithfulness)}</td>
            <td>${scorePill(r.answer_relevance)}</td>
          ` : ""}
          <td><button class="btn-secondary btn-sm" onclick="toggleResultDetail(${r.id})">Detail</button></td>
        </tr>
        <tr id="detail-${r.id}" style="display:none">
          <td colspan="${hasEvals ? 8 : 5}" style="padding:0">
            ${_renderResultDetail(r, hasEvals)}
          </td>
        </tr>
      `).join("")}
    </tbody>
  </table>`;
}

function _renderResultDetail(r, hasEvals) {
  const contexts = Array.isArray(r.retrieved_contexts) ? r.retrieved_contexts : [];
  return `<div class="result-row-expanded">
    <div style="display:grid;grid-template-columns:1fr 1fr;gap:16px;margin-bottom:12px">
      <div>
        <div class="label">Expected Answer</div>
        <div class="value">${esc(r.expected_answer)}</div>
      </div>
      <div>
        <div class="label">Generated Answer</div>
        <div class="value">${esc(r.generated_answer || "—")}</div>
      </div>
    </div>
    <div style="margin-bottom:10px">
      <div class="label">Retrieved Contexts (${contexts.length})</div>
      ${contexts.length ? contexts.map(c => `<div class="value" style="margin-top:4px;padding:6px 8px;background:var(--bg-3);border-radius:4px;font-size:11px">${esc(c)}</div>`).join("") : '<span class="text-muted">None</span>'}
    </div>
    ${hasEvals && r.answer_correctness != null ? `
      <div class="scores-row">
        <span class="text-muted" style="font-size:11px">Scores:</span>
        <span class="chip">correctness ${r.answer_correctness}</span>
        <span class="chip">ctx_rel ${r.context_relevance}</span>
        <span class="chip">faithful ${r.faithfulness}</span>
        <span class="chip">ans_rel ${r.answer_relevance}</span>
        <span class="chip">model: ${esc(r.evaluator_model || "—")}</span>
      </div>` : ""}
  </div>`;
}

function toggleResultDetail(resultId) {
  const row = document.getElementById(`detail-${resultId}`);
  if (!row) return;
  row.style.display = row.style.display === "none" ? "table-row" : "none";
}

async function exportRunData(pid, rid, withEval) {
  const data = await API.exportRun(pid, rid, withEval);
  downloadJson(data, `run_${rid}${withEval ? "_evaluated" : ""}.json`);
}
