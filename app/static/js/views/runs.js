/* Runs tab: create/execute/evaluate runs, live progress, results */

function getIcon(status, type) {
  const icons = {
    success: `<span class="status-icon success" title="Success"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"><polyline points="20 6 9 17 4 12"></polyline></svg></span>`,
    pending: `<span class="status-icon pending" title="Pending"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" stroke-dasharray="4 4"><circle cx="12" cy="12" r="10"></circle></svg></span>`,
    error: `<span class="status-icon error" title="Error"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"><line x1="18" y1="6" x2="6" y2="18"></line><line x1="6" y1="6" x2="18" y2="18"></line></svg></span>`,
    running: `<span class="status-icon running" title="Running"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><line x1="12" y1="2" x2="12" y2="6"></line><line x1="12" y1="18" x2="12" y2="22"></line><line x1="4.93" y1="4.93" x2="7.76" y2="7.76"></line><line x1="16.24" y1="16.24" x2="19.07" y2="19.07"></line><line x1="2" y1="12" x2="6" y2="12"></line><line x1="18" y1="12" x2="22" y2="12"></line><line x1="4.93" y1="19.07" x2="7.76" y2="16.24"></line><line x1="16.24" y1="7.76" x2="19.07" y2="4.93"></line></svg></span>`
  };
  return icons[status] || icons.pending;
}

// Poll handles moved to polling section below — declared there to avoid hoisting confusion.
const _runViewState = new Map();

function _getRunViewState(rid) {
  if (!_runViewState.has(rid)) {
    _runViewState.set(rid, {
      filter: "all",
      categoryFilter: "all",
      sort: "default",
      results: [],
      hasEvals: false,
      // Domanda attualmente in elaborazione (troncata a 100 char, come fa il
      // backend in `_progress()`), separata per tipo così Ask ed Evaluate
      // possono mostrare ciascuno la propria icona anche se, in teoria,
      // corressero in parallelo sulla stessa run.
      currentAskQuery: null,
      currentEvalQuery: null,
      // Fase 3: quale evaluation_versions è mostrata (null = default lato
      // server, cioè baseline o la più vecchia) e l'elenco delle versioni
      // disponibili per il selettore giudice.
      evalVersionId: null,
      evalVersions: [],
      // Id dei risultati con il dettaglio aperto: il dettaglio è renderizzato
      // pigramente (solo alla prima apertura, vedi toggleResultDetail), quindi
      // dopo un re-render della tabella va ripopolato SOLO per questi id.
      expandedIds: new Set(),
      // Firma dell'ultimo render della tabella risultati: evita di ricostruire
      // l'intero innerHTML ad ogni tick del poller quando nulla di visibile è
      // realmente cambiato (vedi _resultsSignature).
      lastSignature: null,
    });
  }
  return _runViewState.get(rid);
}

// Stringa compatta che cattura tutto ciò che la tabella risultati mostra
// visivamente: due render con la stessa firma produrrebbero lo stesso HTML,
// quindi ricostruirlo è solo lavoro sprecato sul thread principale.
function _resultsSignature(results, currentAskQuery, currentEvalQuery) {
  const rows = results.map(r =>
    `${r.id}|${r.status}|${r.is_selected}|${r.answer_correctness ?? ""}|${r.context_relevance ?? ""}|${r.faithfulness ?? ""}|${r.answer_relevance ?? ""}|${r.latency_sec ?? ""}`
  ).join(";");
  return `${rows}::${currentAskQuery || ""}::${currentEvalQuery || ""}`;
}

// Fonde righe "slim" (poller di progress, senza risposta generata/contesti)
// dentro i risultati già in cache, preservando i campi pesanti già scaricati:
// durante Evaluate risposte e contesti non cambiano, quindi restano quelli
// scaricati dal fetch pieno iniziale (openRunDetail) senza bisogno di rifetch.
function _mergeSlimResults(existing, slimRows) {
  const byId = new Map(existing.map(r => [r.id, r]));
  return slimRows.map(s => {
    const prev = byId.get(s.id);
    return prev ? { ...prev, ...s } : s;
  });
}

// Icona animata che indica la domanda correntemente in elaborazione. Colore
// diverso per Ask (accent/blu) ed Evaluate (yellow), vedi .processing-ask /
// .processing-eval in main.css.
function _processingIcon(type) {
  const label = type === "ask" ? "In elaborazione (Ask)" : "In elaborazione (Evaluate)";
  return `<span class="status-icon processing-${type}" style="flex-shrink:0" title="${label}"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><line x1="12" y1="2" x2="12" y2="6"></line><line x1="12" y1="18" x2="12" y2="22"></line><line x1="4.93" y1="4.93" x2="7.76" y2="7.76"></line><line x1="16.24" y1="16.24" x2="19.07" y2="19.07"></line><line x1="2" y1="12" x2="6" y2="12"></line><line x1="18" y1="12" x2="22" y2="12"></line><line x1="4.93" y1="19.07" x2="7.76" y2="16.24"></line><line x1="16.24" y1="7.76" x2="19.07" y2="4.93"></line></svg></span>`;
}

function _isSelectedResult(r) {
  return Number(r.is_selected || 0) === 1;
}

function _isProcessedResult(r) {
  return r.status !== "pending";
}

function _normalizeCategory(r) {
  const raw = (r.category || "").trim();
  return raw || "Uncategorized";
}

function _getCategoryOptions(results) {
  const cats = new Set(results.map(_normalizeCategory));
  return Array.from(cats).sort((a, b) => a.localeCompare(b));
}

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

function _getSelectedEvalState(results) {
  const selected = results.filter(_isSelectedResult);
  const selectedAnswered = selected.filter(r => r.status === "success");
  const evaluatedAnswered = selectedAnswered.filter(r => r.answer_correctness != null);
  const unevaluatedAnswered = selectedAnswered.filter(r => r.answer_correctness == null);
  return {
    selected,
    selectedAnswered,
    evaluatedAnswered,
    unevaluatedAnswered,
    hasMixedEvalSelection: evaluatedAnswered.length > 0 && unevaluatedAnswered.length > 0,
  };
}

function _visibleResultsForView(results, filter, sort, categoryFilter) {
  let rows = [...results];

  if (filter === "processed") {
    rows = rows.filter(_isProcessedResult);
  } else if (filter === "unprocessed") {
    rows = rows.filter(r => !_isProcessedResult(r));
  }

  if (categoryFilter && categoryFilter !== "all") {
    rows = rows.filter(r => _normalizeCategory(r) === categoryFilter);
  }

  if (sort === "processed_first") {
    rows.sort((a, b) => {
      const p = Number(_isProcessedResult(b)) - Number(_isProcessedResult(a));
      if (p !== 0) return p;
      return a.id - b.id;
    });
  } else if (sort === "unprocessed_first") {
    rows.sort((a, b) => {
      const p = Number(_isProcessedResult(a)) - Number(_isProcessedResult(b));
      if (p !== 0) return p;
      return a.id - b.id;
    });
  }

  return rows;
}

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
  // Check for stale jobs from a previous session (crash / forced restart)
  _checkBootHealth(pid);
}

async function _checkBootHealth(pid) {
  try {
    const data = await API.jobsHealthCheck(pid);
    const stale = data.stale_jobs || [];
    if (!stale.length) return;

    const jobRows = stale.map(j => `
      <tr>
        <td style="padding:4px 8px">${esc(j.run_name || `Run #${j.run_id}`)}</td>
        <td style="padding:4px 8px">${j.job_type === 'run_execution' ? '🔵 Ask' : '🟣 Evaluate'}</td>
        <td style="padding:4px 8px">${j.progress ?? 0}/${j.total ?? '?'}</td>
        <td style="padding:4px 8px" class="text-muted" style="font-size:11px">${(j.created_at || '').slice(0, 16)}</td>
      </tr>
    `).join('');

    openModal(`
      <div class="modal-title">⚠️ Jobs rimasti appesi</div>
      <p style="font-size:14px;margin-bottom:12px">
        Sono stati rilevati ${stale.length} job rimasti in esecuzione dall'ultima sessione
        (probabilmente per un riavvio o crash dell'applicazione).
      </p>
      <table style="width:100%;border-collapse:collapse;font-size:13px;margin-bottom:16px">
        <thead>
          <tr style="text-align:left;border-bottom:1px solid var(--border)">
            <th style="padding:4px 8px">Run</th>
            <th style="padding:4px 8px">Tipo</th>
            <th style="padding:4px 8px">Progresso</th>
            <th style="padding:4px 8px">Avviato</th>
          </tr>
        </thead>
        <tbody>${jobRows}</tbody>
      </table>
      <p style="font-size:13px;color:var(--text-muted);margin-bottom:16px">
        Puoi resettarli ora (li segna come errore e libera le run) oppure lasciarli e gestirli manualmente.
      </p>
      <div class="btn-row">
        <button class="btn-danger" onclick="_resetStaleJobs(${pid})">Reset automatico</button>
        <button class="btn-secondary" onclick="closeModal()">Lascia stare</button>
      </div>
    `);
  } catch (_) { /* non-fatal, health check silenzioso */ }
}

async function _resetStaleJobs(pid) {
  try {
    await API.resetStaleJobs(pid);
    closeModal();
    toast('Job resettati. Le run coinvolte sono state marcate come errore.', 'info');
    await refreshRunsList(pid);
  } catch (e) {
    toast('Errore durante il reset', 'error');
  }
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
    const avgScore = r.evaluated_count > 0 && r.avg_correctness != null
      ? Math.round(r.avg_correctness)
      : "—";
    return `<tr>
          <td><b>${esc(r.name)}</b></td>
          <td class="text-mono" style="font-size:11px">${esc(r.rag_model || "—")}</td>
          <td class="text-mono"><span data-run-items="${r.id}">${r.success_count || 0}/${r.total_items || 0}</span></td>
          <td class="text-mono"><span data-run-evaluated="${r.id}">${r.evaluated_count || 0}/${r.success_count || 0}</span>${r.n_eval_versions > 1 ? ` <span class="chip" title="${r.n_eval_versions} valutazioni indipendenti">${r.n_eval_versions} giudici</span>` : ""}</td>
          <td class="text-mono"><span data-run-avg="${r.id}">${avgScore}</span></td>
          <td>
            ${statusBadge(r.status)}
            ${r.run_job_status ? `<span class="status-badge status-running" title="Esecuzione in corso">▶ ask</span>` : ""}
            ${r.eval_job_status ? `<span class="status-badge status-running" title="Valutazione in corso">▶ eval</span>` : ""}
          </td>
          <td class="text-muted">${r.created_at.slice(0, 10)}</td>
          <td>
            <div class="btn-row">
              <button class="btn-secondary btn-sm" onclick="openRunDetail(${pid}, ${r.id})">View</button>
              <button class="btn-secondary btn-sm" onclick="openEditRunModal(${pid}, ${r.id})">Edit</button>
              <button class="btn-danger btn-sm" onclick="deleteRun(${pid}, ${r.id})">✕</button>
            </div>
          </td>
        </tr>`;
  }).join("")}
    </tbody>
  </table>`;
}

function _refreshRunListRowFromResults(rid, results) {
  if (!Array.isArray(results)) return;
  const totalCount = results.length;
  const successCount = results.filter(r => r.status === "success").length;
  // "Evaluated" conta le righe che hanno una valutazione (incluse le fallite -1:
  // sono state tentate, non sono pending). La media invece esclude i -1.
  const evaluatedCount = results.filter(r => r.answer_correctness != null).length;
  const avgCorrectness = _mean(results.map(r => r.answer_correctness).filter(v => v != null && v >= 0));

  const itemsEl = document.querySelector(`[data-run-items="${rid}"]`);
  if (itemsEl) itemsEl.textContent = `${successCount}/${totalCount}`;

  const evalEl = document.querySelector(`[data-run-evaluated="${rid}"]`);
  if (evalEl) evalEl.textContent = `${evaluatedCount}/${successCount}`;

  const avgEl = document.querySelector(`[data-run-avg="${rid}"]`);
  if (avgEl) avgEl.textContent = evaluatedCount > 0 && avgCorrectness != null ? Math.round(avgCorrectness) : "—";
}

async function openNewRunModal(pid) {
  // Il default arriva dalle Impostazioni, non da un letterale: un valore
  // hardcoded qui è esattamente ciò che ha fatto divergere il top_k dichiarato
  // (8) da quello realmente usato dal retriever (4).
  let defaultTopK = 4;
  try {
    const settings = await API.getSettings();
    const fromSettings = parseInt(settings.default_top_k, 10);
    if (Number.isFinite(fromSettings) && fromSettings >= 1) defaultTopK = fromSettings;
  } catch (_) { /* fallback al default */ }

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
      <input id="nr-top-k" type="number" class="form-control" value="${defaultTopK}" min="1" max="50" />
    </div>
    <div class="btn-row">
      <button class="btn-primary" onclick="submitNewRun(${pid})">Create</button>
      <button class="btn-secondary" onclick="closeModal()">Cancel</button>
    </div>
  `);
  setTimeout(() => document.getElementById("nr-name")?.focus(), 50);
}

async function openEditRunModal(pid, rid) {
  try {
    const runData = await API.getRun(pid, rid);
    const run = runData.run || {};

    openModal(`
      <div class="modal-title">Edit Run</div>
      <div class="form-group">
        <label>RUN NAME</label>
        <input id="er-name" class="form-control" value="${esc(run.name || "")}" />
      </div>
      <div class="form-group">
        <label>ENDPOINT <span class="text-muted">(leave blank to keep current)</span></label>
        <input id="er-endpoint" class="form-control" value="${esc(run.endpoint || "")}" data-current="${esc(run.endpoint || "")}" />
      </div>
      <div class="form-group">
        <label>RAG MODEL</label>
        <input id="er-rag-model" class="form-control" value="${esc(run.rag_model || "")}" />
      </div>
      <div class="form-group">
        <label>EMBEDDING MODEL</label>
        <input id="er-emb-model" class="form-control" value="${esc(run.embedding_model || "")}" />
      </div>
      <div class="form-group">
        <label>TOP-K</label>
        <input id="er-top-k" type="number" class="form-control" value="${run.top_k != null ? run.top_k : ""}" data-current="${run.top_k != null ? run.top_k : ""}" min="1" max="50" />
      </div>
      <div class="btn-row">
        <button class="btn-primary" onclick="submitRunEdit(${pid}, ${rid})">Save</button>
        <button class="btn-secondary" onclick="closeModal()">Cancel</button>
      </div>
    `);
    setTimeout(() => document.getElementById("er-name")?.focus(), 50);
  } catch (e) {
    toast(e.message, "error");
  }
}

async function submitRunEdit(pid, rid) {
  const name = document.getElementById("er-name").value.trim();
  const endpointEl = document.getElementById("er-endpoint");
  const endpoint = endpointEl.value.trim() || endpointEl.dataset.current || "";
  const ragModel = document.getElementById("er-rag-model").value.trim();
  const embModel = document.getElementById("er-emb-model").value.trim();
  const topKEl = document.getElementById("er-top-k");
  const topKRaw = topKEl.value || topKEl.dataset.current || "";

  if (!name) { toast("Run name is required", "error"); return; }
  if (!endpoint) { toast("Endpoint is required", "error"); return; }
  if (!topKRaw) { toast("Top-k is required", "error"); return; }

  const topK = parseInt(topKRaw, 10);
  if (!Number.isFinite(topK) || topK < 1) {
    toast("Top-k must be a positive integer", "error");
    return;
  }

  try {
    await API.updateRun(pid, rid, {
      name,
      endpoint,
      rag_model: ragModel || null,
      embedding_model: embModel || null,
      top_k: topK,
    });
    closeModal();
    toast("Run aggiornata", "success");
    await refreshRunsList(pid);
    await openRunDetail(pid, rid);
  } catch (e) {
    toast(e.message, "error");
  }
}

async function showQuestionSelectionModal(pid, options = {}) {
  const {
    title = "Select Questions",
    preSelectedIds = new Set(),
    onConfirm,
    showAutoSync = false,
    onAutoSync = null,
    goldenQuestions = null,
  } = options;

  try {
    const questions = Array.isArray(goldenQuestions)
      ? goldenQuestions
      : await API.listGoldenQuestions(pid);

    const normalizedPreselected = new Set(
      Array.from(preSelectedIds || []).map(id => Number(id)).filter(id => Number.isFinite(id))
    );

    const content = `
      <div class="modal-title">${esc(title)}</div>
      <div class="form-group" style="max-height: 60vh; overflow-y: auto;">
        <input type="text" id="question-filter" class="form-control" placeholder="Filtra domande..." />
        <div style="margin: 8px 0;">
          <button class="btn-secondary btn-sm" id="qs-select-all">Select All</button>
          <button class="btn-secondary btn-sm" id="qs-deselect-all">Deselect All</button>
        </div>
        <div id="question-list" class="question-list">
          ${questions.length ? questions.map(q => `
            <label class="question-item">
              <input type="checkbox" value="${q.id}" ${normalizedPreselected.has(q.id) ? "checked" : ""} />
              <span class="question-text">${esc(q.query)}</span>
            </label>
          `).join("") : "<div class=\"text-muted\" style=\"padding:6px 0\">Nessuna domanda nel golden dataset</div>"}
        </div>
      </div>
      <div class="btn-row">
        <button class="btn-primary" id="confirm-selection-btn">Conferma</button>
        ${showAutoSync ? '<button class="btn-secondary" id="auto-sync-btn">Auto-Sync (importa tutto)</button>' : ""}
        <button class="btn-secondary" id="cancel-selection-btn">Annulla</button>
      </div>
    `;

    openModal(content);

    const listEl = document.getElementById("question-list");
    const filterEl = document.getElementById("question-filter");
    const selectAllBtn = document.getElementById("qs-select-all");
    const deselectAllBtn = document.getElementById("qs-deselect-all");
    const confirmBtn = document.getElementById("confirm-selection-btn");
    const cancelBtn = document.getElementById("cancel-selection-btn");
    const autoSyncBtn = document.getElementById("auto-sync-btn");

    if (selectAllBtn) {
      selectAllBtn.addEventListener("click", () => {
        listEl?.querySelectorAll('input[type="checkbox"]').forEach(cb => { cb.checked = true; });
      });
    }

    if (deselectAllBtn) {
      deselectAllBtn.addEventListener("click", () => {
        listEl?.querySelectorAll('input[type="checkbox"]').forEach(cb => { cb.checked = false; });
      });
    }

    if (filterEl) {
      filterEl.addEventListener("input", () => {
        const filter = filterEl.value.toLowerCase();
        listEl?.querySelectorAll(".question-item").forEach(item => {
          const text = item.querySelector(".question-text")?.textContent?.toLowerCase() || "";
          item.style.display = text.includes(filter) ? "" : "none";
        });
      });
    }

    if (confirmBtn) {
      confirmBtn.addEventListener("click", () => {
        const checkedIds = Array.from(
          listEl?.querySelectorAll('input[type="checkbox"]:checked') || []
        ).map(cb => Number(cb.value)).filter(id => Number.isFinite(id));
        closeModal();
        if (onConfirm) onConfirm(checkedIds);
      });
    }

    if (cancelBtn) {
      cancelBtn.addEventListener("click", () => closeModal());
    }

    if (showAutoSync && autoSyncBtn && onAutoSync) {
      autoSyncBtn.addEventListener("click", () => {
        closeModal();
        onAutoSync();
      });
    }
  } catch (e) {
    toast("Errore nel caricamento delle domande", "error");
  }
}

function showRunResultSelectionModal(options = {}) {
  const {
    title = "Seleziona risultati",
    results = [],
    preSelectedIds = new Set(),
    onConfirm,
  } = options;

  const normalizedPreselected = new Set(
    Array.from(preSelectedIds || []).map(id => Number(id)).filter(id => Number.isFinite(id))
  );

  const content = `
    <div class="modal-title">${esc(title)}</div>
    <div class="form-group" style="max-height: 60vh; overflow-y: auto;">
      <input type="text" id="result-filter" class="form-control" placeholder="Filtra domande..." />
      <div style="margin: 8px 0;">
        <button class="btn-secondary btn-sm" id="rs-select-all">Select All</button>
        <button class="btn-secondary btn-sm" id="rs-deselect-all">Deselect All</button>
      </div>
      <div id="result-list" class="question-list">
        ${results.length ? results.map(r => `
          <label class="question-item">
            <input type="checkbox" value="${r.id}" ${normalizedPreselected.has(r.id) ? "checked" : ""} />
            <span class="question-text">${esc(r.query || "")}</span>
          </label>
        `).join("") : "<div class=\"text-muted\" style=\"padding:6px 0\">Nessun risultato disponibile</div>"}
      </div>
    </div>
    <div class="btn-row">
      <button class="btn-primary" id="confirm-result-selection-btn">Conferma</button>
      <button class="btn-secondary" id="cancel-result-selection-btn">Annulla</button>
    </div>
  `;

  openModal(content);

  const listEl = document.getElementById("result-list");
  const filterEl = document.getElementById("result-filter");
  const selectAllBtn = document.getElementById("rs-select-all");
  const deselectAllBtn = document.getElementById("rs-deselect-all");
  const confirmBtn = document.getElementById("confirm-result-selection-btn");
  const cancelBtn = document.getElementById("cancel-result-selection-btn");

  if (selectAllBtn) {
    selectAllBtn.addEventListener("click", () => {
      listEl?.querySelectorAll('input[type="checkbox"]').forEach(cb => { cb.checked = true; });
    });
  }

  if (deselectAllBtn) {
    deselectAllBtn.addEventListener("click", () => {
      listEl?.querySelectorAll('input[type="checkbox"]').forEach(cb => { cb.checked = false; });
    });
  }

  if (filterEl) {
    filterEl.addEventListener("input", () => {
      const filter = filterEl.value.toLowerCase();
      listEl?.querySelectorAll(".question-item").forEach(item => {
        const text = item.querySelector(".question-text")?.textContent?.toLowerCase() || "";
        item.style.display = text.includes(filter) ? "" : "none";
      });
    });
  }

  if (confirmBtn) {
    confirmBtn.addEventListener("click", () => {
      const checkedIds = Array.from(
        listEl?.querySelectorAll('input[type="checkbox"]:checked') || []
      ).map(cb => Number(cb.value)).filter(id => Number.isFinite(id));
      closeModal();
      if (onConfirm) onConfirm(checkedIds);
    });
  }

  if (cancelBtn) {
    cancelBtn.addEventListener("click", () => closeModal());
  }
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
      // Campo vuoto → lascia decidere al backend (settings.default_top_k),
      // invece di reintrodurre qui un default divergente.
      top_k: parseInt(document.getElementById("nr-top-k").value, 10) || undefined,
      question_ids: [],
    });
    const newRunId = res.id;
    closeModal();
    toast("Run creata. Scegli le domande da includere.", "info");

    await refreshRunsList(pid);

    const golden = await API.listGoldenQuestions(pid);
    const allIds = golden.map(q => q.id);

    showQuestionSelectionModal(pid, {
      title: "Domande da importare nella run",
      preSelectedIds: new Set(allIds),
      goldenQuestions: golden,
      onConfirm: async (selectedIds) => {
        try {
          await API.setRunQuestions(pid, newRunId, { question_ids: selectedIds });
          toast("Domande importate con successo", "success");
          await refreshRunsList(pid);
          await openRunDetail(pid, newRunId);
        } catch (e) {
          toast(e.message, "error");
        }
      }
    });
  } catch (e) { toast(e.message, "error"); }
}

async function executeRun(pid, rid, overrideMode = null) {
  const runData = await API.getRun(pid, rid);
  const run = runData.run;

  // Test connessione prima di eseguire
  toast('Inizio test di connessione...', 'info');
  if (!(await testEndpoint(run.endpoint))) {
    toast('❌ Connessione al RAG fallita. Verifica l\'endpoint e riprova.', 'error');
    return;
  }

  // Se non specifichiamo il mode, controlliamo lo stato della run prima
  if (!overrideMode) {
    const hasResults = runData.results.some(r => r.status !== "pending" && _isSelectedResult(r));

    if (hasResults && run.status !== 'running') {
      openModal(`
        <div class="modal-title">Ask RAG: cosa vuoi riprocessare?</div>
        <p style="font-size: 14px; margin-bottom: 20px;">Questa run contiene già dei risultati. Scegli un'azione.</p>
        <div class="btn-row" style="flex-direction: column; gap: 10px;">
          <button class="btn-primary" style="width:100%" onclick="processUnprocessedFromAskModal(${pid}, ${rid});">Esegui i pending (auto-seleziona)</button>
          <button class="btn-secondary" style="width:100%" onclick="executeSelectedFromAskModal(${pid}, ${rid});">Esegui solo i selezionati (anche già eseguiti)</button>
          <button class="btn-secondary" style="width:100%" onclick="retryErrorsFromAskModal(${pid}, ${rid});">Riprocessa gli errori (auto-seleziona)</button>
        </div>
      `);
      return;
    }
    overrideMode = 'resume';
  }

  try {
    await API.executeRunMode(pid, rid, { mode: overrideMode });
    toast("Run started", "info");
    await refreshRunsList(pid);
    await openRunDetail(pid, rid);
    _startRunPolling(pid, rid);
  } catch (e) { toast("Failed to execute run", "error"); }
}

async function startEvaluation(pid, rid, overrideMode = null, judgeOverride = null) {
  if (!overrideMode) {
    toast('Avvio valutazione in corso...', 'info');
    const runData = await API.getRun(pid, rid);
    const evalState = _getSelectedEvalState(runData.results);

    if (!evalState.selectedAnswered.length) {
      toast("Nessuna domanda selezionata e gia processata dal RAG da valutare", "error");
      return;
    }

    if (evalState.hasMixedEvalSelection) {
      openModal(`
        <div class="modal-title">Evaluate: selezione mista</div>
        <p style="font-size: 14px; margin-bottom: 20px;">Hai selezionato domande gia valutate e non valutate. Vuoi rivalutare anche quelle gia valutate?</p>
        <div class="btn-row" style="flex-direction: column; gap: 10px;">
          <button class="btn-primary" style="width:100%" onclick="startEvaluation(${pid}, ${rid}, 'resume'); closeModal();">No, valuta solo le non valutate selezionate</button>
          <button class="btn-danger" style="width:100%" onclick="startEvaluation(${pid}, ${rid}, 'overwrite'); closeModal();">Si, rivaluta anche quelle gia valutate</button>
        </div>
      `);
      return;
    }

    if (evalState.evaluatedAnswered.length > 0) {
      const state = _getRunViewState(rid);
      const currentVersion = state.evalVersions.find(v => v.id === state.evalVersionId);
      const currentLabel = currentVersion ? currentVersion.label : "sconosciuto";
      openModal(`
        <div class="modal-title">Re-Evaluate: cosa vuoi fare?</div>
        <p style="font-size: 13px; margin-bottom: 12px;" class="text-muted">
          Giudice attualmente mostrato: <b>${esc(currentLabel)}</b>. Per operare su un giudice
          diverso fra quelli già esistenti, cambialo dal selettore "Valutazione" sopra e poi
          riapri questa finestra.
        </p>
        <p style="font-size: 14px; margin-bottom: 20px;">Le domande selezionate risultano gia valutate nella versione mostrata. Cosa vuoi fare?</p>
        <div class="btn-row" style="flex-direction: column; gap: 10px;">
          <button class="btn-primary" style="width:100%" onclick="startEvaluation(${pid}, ${rid}, 'resume'); closeModal();">Resume (valuta i mancanti in questa versione)</button>
          <button class="btn-danger" style="width:100%" onclick="if(confirm('Vuoi davvero sovrascrivere le valutazioni delle sole domande selezionate e gia risposte in QUESTA versione?')) { startEvaluation(${pid}, ${rid}, 'overwrite'); closeModal(); }">Overwrite (solo questa versione)</button>
          <button class="btn-secondary" style="width:100%" onclick="reEvalSuspiciousFromModal(${pid}, ${rid});">Rivaluta metriche sospette (0/1/-1)</button>
          <button class="btn-secondary" style="width:100%" onclick="openNewJudgeModal(${pid}, ${rid});">+ Valuta con un altro giudice (nuova versione)</button>
        </div>
      `);
      return;
    }

    // Prima valutazione per questa run: nessun modale veniva mostrato finora, e non era
    // esplicito quale giudice sarebbe stato usato. Mostra sempre il default risolto,
    // con la possibilità di sceglierne uno diverso prima di avviare.
    const defaultLabel = await _resolveDefaultJudgeLabel();
    openModal(`
      <div class="modal-title">Evaluate</div>
      <p style="font-size: 14px; margin-bottom: 20px;">
        Verrà usato il giudice di default: <b>${esc(defaultLabel)}</b>
        (Impostazioni → Model per Phase / Provider LLM).
      </p>
      <div class="btn-row" style="flex-direction: column; gap: 10px;">
        <button class="btn-primary" style="width:100%" onclick="startEvaluation(${pid}, ${rid}, 'resume'); closeModal();">Conferma e avvia</button>
        <button class="btn-secondary" style="width:100%" onclick="openNewJudgeModal(${pid}, ${rid});">Scegli un giudice diverso</button>
      </div>
    `);
    return;
  }

  try {
    const state = _getRunViewState(rid);
    const body = { mode: overrideMode };
    if (overrideMode !== 'new' && state.evalVersionId) body.version_id = state.evalVersionId;
    if (judgeOverride) Object.assign(body, judgeOverride);
    const res = await API.evaluateRunMode(pid, rid, body);
    toast("Evaluation started", "info");
    // Segue la versione appena creata/toccata, cosi il poller e i re-render
    // mostrano il giudice giusto invece di ricadere silenziosamente sul default.
    if (res.evaluation_version_id) state.evalVersionId = res.evaluation_version_id;
    _startEvalPolling(pid, rid);
  } catch (e) { toast(e.message, "error"); }
}

// ── Fase 3: selezione del giudice ─────────────────────────────────────────────

// Etichetta leggibile del giudice che verrebbe usato senza scegliere esplicitamente
// una versione — risolve provider registrato (judge_provider_id) o provider di
// default (Ollama/Google) da Impostazioni. Usata per rendere esplicito, PRIMA di
// avviare Evaluate, quale giudice sta per essere usato.
async function _resolveDefaultJudgeLabel() {
  try {
    const [settings, providers] = await Promise.all([API.getSettings(), API.listProviders()]);
    const kindLabel = { openai_compatible: "OpenAI-compatible", ollama: "Ollama", google: "Google Gemini" };
    if (settings.judge_provider_id) {
      const p = providers.find(x => String(x.id) === String(settings.judge_provider_id));
      if (p) {
        const model = settings.evaluator_model || "(modello di default del provider)";
        return `${p.name} (${kindLabel[p.kind] || p.kind}) — ${model}`;
      }
    }
    const providerName = settings.llm_provider === "google" ? "Google Gemini" : "Ollama";
    const model = settings.evaluator_model || (settings.llm_provider === "google" ? settings.google_model : settings.ollama_model);
    return `${providerName} — ${model || "(non impostato)"}`;
  } catch {
    return "provider di default (vedi Impostazioni)";
  }
}

async function switchEvalVersion(pid, rid, versionId) {
  const state = _getRunViewState(rid);
  state.evalVersionId = Number(versionId) || null;
  await openRunDetail(pid, rid, { skipPollerStart: true });
}

async function confirmDeleteEvalVersion(pid, rid, versionId) {
  if (!versionId) return;
  const state = _getRunViewState(rid);
  const v = state.evalVersions.find(x => x.id === Number(versionId));
  if (v && v.is_baseline) {
    toast("La valutazione baseline non può essere cancellata", "error");
    return;
  }
  if (!window.confirm(`Cancellare la valutazione "${v ? v.label : versionId}"? Le altre valutazioni non vengono toccate.`)) return;
  try {
    await API.deleteRunEvaluation(pid, rid, versionId);
    toast("Valutazione cancellata", "success");
    state.evalVersionId = null; // torna al default (baseline/più vecchia)
    await openRunDetail(pid, rid);
  } catch (e) {
    toast(e.message, "error");
  }
}

// Provider disponibili nel modale "nuovo giudice": tenuti qui perché l'elenco
// dei modelli selezionabili va rigenerato al cambio di provider, dopo il render.
let _newJudgeProviders = [];
let _newJudgeDefaultModel = "";

// Modello che verrebbe usato scegliendo "(default)": stessa risoluzione del
// backend in get_llm_client — evaluator_model se impostato, altrimenti il
// modello del provider globale corrente.
function _resolveDefaultJudgeModel(settings) {
  const roleModel = (settings.evaluator_model || "").trim();
  if (roleModel) return roleModel;
  return settings.llm_provider === "google"
    ? (settings.google_model || "")
    : (settings.ollama_model || "");
}

// Data un'identità-giudice (provider_kind + judge_model) di API.listProjectJudges,
// risale al provider REGISTRATO che la userebbe di nuovo (stesso kind, modello
// fra quelli dichiarati) — null se nessun match, cioè era il provider builtin
// di default (Ollama/Google) da Impostazioni.
function _resolveProviderIdForJudge(judge) {
  const match = _newJudgeProviders.find(
    p => p.kind === judge.provider_kind && (p.models || []).includes(judge.judge_model)
  );
  return match ? match.id : null;
}

// Applica ai due select del modale un giudice già usato altrove nel progetto,
// così valutare più run con lo STESSO giudice (per poi confrontarle nel tab
// «Giudici») non richiede di ricordare a memoria provider+modello esatti.
function _selectQuickJudge(providerId, model) {
  const provSel = document.getElementById("nj-provider");
  const modelSel = document.getElementById("nj-model");
  if (!provSel || !modelSel) return;
  provSel.value = providerId != null ? String(providerId) : "";
  _onNewJudgeProviderChange();
  // Il modello è REALMENTE già stato usato in questo progetto (non testo libero
  // digitato a mano): se il provider nel frattempo ha cambiato il suo elenco
  // modelli, lo si aggiunge comunque come opzione extra invece di lasciare la
  // select bloccata su "nessun modello disponibile".
  if (![...modelSel.options].some(o => o.value === model)) {
    const opt = document.createElement("option");
    opt.value = model;
    opt.textContent = model;
    modelSel.appendChild(opt);
    modelSel.disabled = false;
    const startBtn = document.getElementById("nj-start-btn");
    if (startBtn) startBtn.disabled = false;
  }
  modelSel.value = model;
}

async function openNewJudgeModal(pid, rid) {
  let providers = [];
  let settings = {};
  try {
    [providers, settings] = await Promise.all([API.listProviders(), API.getSettings()]);
  } catch (_) { /* registro vuoto o non raggiungibile */ }
  _newJudgeProviders = providers || [];
  _newJudgeDefaultModel = _resolveDefaultJudgeModel(settings || {});

  // Giudici già usati altrove nel progetto (quick-select): non essenziale al
  // funzionamento del modale, un fallimento qui non deve bloccarlo.
  let projectJudges = [];
  try {
    projectJudges = await API.listProjectJudges(pid);
  } catch (_) { /* tab Giudici vuoto o non raggiungibile */ }

  const kindLabel = { openai_compatible: "OpenAI-compatible", ollama: "Ollama", google: "Google Gemini" };
  const providerOptions = providers.map(p =>
    `<option value="${p.id}">${esc(p.name)} (${esc(kindLabel[p.kind] || p.kind)})</option>`
  ).join("");

  const quickJudgesHtml = projectJudges.length ? `
    <div class="form-group">
      <label>Giudici già usati in questo progetto</label>
      <div class="btn-row" style="flex-wrap:wrap;gap:6px">
        ${projectJudges.map(j => {
    const providerId = _resolveProviderIdForJudge(j);
    const provArg = providerId != null ? providerId : "null";
    return `<button type="button" class="btn-secondary btn-sm" title="${esc(kindLabel[j.provider_kind] || j.provider_kind)} — usato su ${j.n_runs} run"
              onclick="_selectQuickJudge(${provArg}, '${esc(j.judge_model)}')">${esc(j.judge_model)} <span class="text-muted">(${j.n_runs})</span></button>`;
  }).join("")}
      </div>
      <div class="text-muted" style="font-size:11px;margin-top:4px">
        Click per riusare lo stesso giudice su questa run — utile per confrontarle poi nel tab «Giudici».
      </div>
    </div>
  ` : "";

  openModal(`
    <div class="modal-title">Valuta con un altro giudice</div>
    <p style="font-size:13px;margin-bottom:16px" class="text-muted">
      Crea una nuova valutazione indipendente: quelle esistenti non vengono toccate.
      Riselezionando un giudice <b>già usato</b> su questa run crei una <b>ripetizione</b>,
      che serve a misurarne la stabilità (deviazione standard) nel tab «Giudici».
    </p>
    ${quickJudgesHtml}
    <div class="form-group">
      <label>Provider</label>
      <select id="nj-provider" class="form-control" onchange="_onNewJudgeProviderChange()">
        <option value="">(default — impostazioni Ollama/Google correnti)</option>
        ${providerOptions}
      </select>
    </div>
    <div class="form-group">
      <label>Modello giudice</label>
      <div style="display:flex;gap:8px">
        <select id="nj-model" class="form-control" style="flex:1"></select>
        <button class="btn-secondary btn-sm" onclick="testNewJudgeModel()">Test</button>
      </div>
      <div id="nj-model-hint" class="text-muted" style="font-size:11px;margin-top:4px"></div>
    </div>
    <div class="form-group">
      <label>Etichetta (opzionale)</label>
      <input id="nj-label" class="form-control" placeholder="es. Giudice locale SLM" />
    </div>
    <div class="btn-row">
      <button class="btn-primary" id="nj-start-btn" onclick="confirmNewJudgeEvaluation(${pid}, ${rid})">Avvia valutazione</button>
      <button class="btn-secondary" onclick="closeModal()">Annulla</button>
    </div>
  `);
  _onNewJudgeProviderChange();
}

// Il modello si sceglie SOLO fra quelli dichiarati sul provider (o, per
// "(default)", quello configurato in Impostazioni): niente testo libero, che
// è ciò che permetteva di salvare un nome descrittivo al posto dell'ID API.
function _onNewJudgeProviderChange() {
  const providerId = document.getElementById("nj-provider")?.value;
  const sel = document.getElementById("nj-model");
  const hint = document.getElementById("nj-model-hint");
  const startBtn = document.getElementById("nj-start-btn");
  if (!sel) return;

  let models = [];
  let sourceNote = "";
  if (providerId) {
    const provider = _newJudgeProviders.find(p => String(p.id) === String(providerId));
    models = provider ? (provider.models || []) : [];
    sourceNote = provider ? `Modelli dichiarati sul provider «${provider.name}».` : "";
  } else {
    models = _newJudgeDefaultModel ? [_newJudgeDefaultModel] : [];
    sourceNote = "Modello configurato in Impostazioni → Model per Phase.";
  }

  const available = models.length > 0;
  sel.innerHTML = available
    ? models.map(m => `<option value="${esc(m)}">${esc(m)}</option>`).join("")
    : `<option value="">(nessun modello disponibile)</option>`;
  sel.disabled = !available;
  if (startBtn) startBtn.disabled = !available;

  if (hint) {
    hint.innerHTML = available
      ? `${esc(sourceNote)} Per usarne altri, aggiungili all'elenco «Modelli» del provider in <b>Impostazioni → Provider LLM</b>.`
      : `Questo provider non dichiara nessun modello. Aggiungili all'elenco «Modelli» del provider in <b>Impostazioni → Provider LLM</b>, poi riapri questa finestra.`;
  }
}

async function testNewJudgeModel() {
  const providerId = document.getElementById("nj-provider")?.value;
  const model = document.getElementById("nj-model")?.value?.trim();
  if (!model) { toast("Nessun modello selezionabile per questo provider", "warning"); return; }
  toast("Test del modello giudice in corso…", "info", 2000);
  try {
    const res = await API.testJudgeModel({ provider_id: providerId ? Number(providerId) : null, model });
    if (res.online) {
      toast(`✅ Il giudice "${model}" risponde correttamente`, "success");
    } else {
      toast(`❌ "${model}" non funziona come giudice: ${res.error || "errore sconosciuto"}`, "error", 8000);
    }
  } catch (e) {
    toast(e.message, "error");
  }
}

// Un modello-giudice appena selezionato parte SEMPRE senza rate limits (nessuna
// riga in model_rate_limits finché l'utente non li configura): avviso
// best-effort, non deve bloccare né ritardare l'avvio della valutazione.
async function _warnIfJudgeUnlimited(providerId, judgeModel) {
  try {
    const [settings, rows] = await Promise.all([API.getSettings(), API.listRateLimits()]);
    const kind = settings.llm_provider === "google" ? "google" : "ollama";
    const scopeKey = providerId ? `p${providerId}::${judgeModel}` : `default:${kind}::${judgeModel}`;
    const row = rows.find(r => r.scope_key === scopeKey);
    if (!row || !row.has_limits) {
      toast(`Il giudice "${judgeModel}" non ha rate limits: puoi impostarli in Impostazioni → Rate Limits`, "info", 6000);
    }
  } catch (_) { /* avviso non essenziale */ }
}

async function confirmNewJudgeEvaluation(pid, rid) {
  const providerId = document.getElementById("nj-provider").value;
  const judgeModel = document.getElementById("nj-model").value.trim();
  const label = document.getElementById("nj-label").value.trim();
  if (!judgeModel) {
    toast("Nessun modello selezionabile: aggiungine al provider in Impostazioni → Provider LLM", "error", 6000);
    return;
  }
  closeModal();
  _warnIfJudgeUnlimited(providerId ? Number(providerId) : null, judgeModel);
  const judgeOverride = { provider_id: providerId ? Number(providerId) : null, judge_model: judgeModel };
  if (label) judgeOverride.label = label;
  await startEvaluation(pid, rid, 'new', judgeOverride);
}

async function deleteRun(pid, rid) {
  if (!confirm("Delete this run and all its results?")) return;
  await API.deleteRun(pid, rid);
  toast("Deleted", "info");
  document.getElementById("run-detail-wrap").innerHTML = "";
  await refreshRunsList(pid);
}

// ── Progress polling ──────────────────────────────────────────────────────────

// Global handles: one per type so concurrent runs don't leak pollers.
let _runPollHandle = null;
let _evalPollHandle = null;

function _startRunPolling(pid, rid) {
  if (_runPollHandle) _runPollHandle.stop();
  _runPollHandle = poll(async () => {
    try {
      const state = _getRunViewState(rid);
      const prog = await API.getRunProgress(pid, rid, state.evalVersionId, true);
      const rp = prog.run || {};
      _updateProgressUI(rid, rp, "run");

      state.currentAskQuery = rp.status === "running" ? (rp.current_query || null) : null;

      if (Array.isArray(prog.results)) {
        state.results = _mergeSlimResults(state.results, prog.results);
        state.hasEvals = state.results.some(r => r.answer_correctness != null);
        _refreshRunListRowFromResults(rid, state.results);
      }
      const signature = _resultsSignature(state.results, state.currentAskQuery, state.currentEvalQuery);
      if (signature !== state.lastSignature) {
        state.lastSignature = signature;
        try { _renderResultsSectionInto(pid, rid); } catch (_) { }
      }

      if (rp.status === "done" || rp.status === "error" || rp.status === "cancelled") {
        _runPollHandle = null;
        if (rp.status === "error") {
          toast(rp.error || "Run interrotta per un errore", "error");
        }
        await refreshRunsList(pid);
        await openRunDetail(pid, rid, { skipPollerStart: true });
        return true;
      }
      return false;
    } catch (err) {
      // Never let an exception kill the poller — log and keep going
      console.warn("[runPoller] tick error:", err);
      return false;
    }
  }, 1500);
}

function _startEvalPolling(pid, rid) {
  if (_evalPollHandle) _evalPollHandle.stop();
  _evalPollHandle = poll(async () => {
    try {
      const state = _getRunViewState(rid);
      const prog = await API.getRunProgress(pid, rid, state.evalVersionId, true);
      const ep = prog.eval || {};
      _updateProgressUI(rid, ep, "eval");

      state.currentEvalQuery = ep.status === "running" ? (ep.current_query || null) : null;

      if (Array.isArray(prog.results)) {
        state.results = _mergeSlimResults(state.results, prog.results);
        state.hasEvals = state.results.some(r => r.answer_correctness != null);
        _refreshRunListRowFromResults(rid, state.results);
      }
      const signature = _resultsSignature(state.results, state.currentAskQuery, state.currentEvalQuery);
      if (signature !== state.lastSignature) {
        state.lastSignature = signature;
        // _renderResultsSectionInto aggiorna anche le summary metrics: niente
        // bisogno di chiamarla separatamente qui (era una doppia innerHTML per tick).
        try { _renderResultsSectionInto(pid, rid); } catch (_) { }
      }

      if (ep.status === "done" || ep.status === "error" || ep.status === "cancelled") {
        _evalPollHandle = null;
        if (ep.status === "error") {
          toast(ep.error || "Valutazione interrotta per un errore", "error");
        }
        await refreshRunsList(pid);
        await openRunDetail(pid, rid, { skipPollerStart: true });
        return true;
      }
      return false;
    } catch (err) {
      console.warn("[evalPoller] tick error:", err);
      return false;
    }
  }, 1800);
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
        ${['running', 'starting', 'pending'].includes(prog.status) ? `<button class="btn-danger btn-sm" onclick="cancelJob(${rid}, '${type}')">Stop</button>` : ''}
      </div>
    </div>
    <div class="progress-wrap"><div class="progress-bar" style="width:${pct}%"></div></div>
  `;
}

async function cancelJob(rid, type) {
  // Immediately stop the poller so we don't keep polling a cancelling job
  if (type === 'run' && _runPollHandle) { _runPollHandle.stop(); _runPollHandle = null; }
  if (type === 'eval' && _evalPollHandle) { _evalPollHandle.stop(); _evalPollHandle = null; }

  // Visually disable the stop button immediately to prevent double-click
  const btn = document.querySelector(`[onclick="cancelJob(${rid}, '${type}')"]`);
  if (btn) { btn.disabled = true; btn.textContent = 'Stopping…'; }

  try {
    const data = await API.cancelRunJob(_currentPid, rid, type);
    if (data.status === 'no_active_job') {
      toast('Nessun job attivo da fermare', 'info');
    } else {
      toast('Stop inviato…', 'info');
    }
    // Si attende lo stato REALE del job invece di assumere che 1.5s bastino:
    // una chiamata LLM in volo può richiedere molto di più, e con un timer
    // fisso la UI mostrava uno stato stantio senza più alcun poller attivo
    // (doc/patch.md E5).
    const key = type === 'run' ? 'run' : 'eval';
    for (let i = 0; i < 40; i++) {                 // fino a ~60s
      await new Promise(r => setTimeout(r, 1500));
      let prog;
      try {
        prog = await API.getRunProgress(_currentPid, rid);
      } catch (_) { continue; }
      const st = prog?.[key]?.status;
      if (!st || ['cancelled', 'done', 'error'].includes(st)) {
        toast('Operazione interrotta', 'success');
        break;
      }
      if (i === 3) toast('Attendo la fine della chiamata in corso…', 'info');
    }
    await refreshRunsList(_currentPid);
    await openRunDetail(_currentPid, rid);
  } catch (e) {
    toast('Errore durante lo stop', 'error');
  }
}

// ── Run detail ────────────────────────────────────────────────────────────────

async function openRunDetail(pid, rid, options = {}) {
  const state = _getRunViewState(rid);
  // Si legge anche /progress: serve a sapere se c'è un job ATTIVO da
  // riagganciare. Senza, ricaricando la pagina durante un Evaluate il job
  // continuava lato server ma la UI non lo mostrava mai più (doc/patch.md E1).
  const [runData, summary, progress] = await Promise.all([
    API.getRun(pid, rid, state.evalVersionId),
    API.getRunSummary(pid, rid, state.evalVersionId).catch(() => ({})),
    API.getRunProgress(pid, rid, state.evalVersionId).catch(() => ({})),
  ]);
  const _active = s => s === "running" || s === "pending";
  const { run, results } = runData;
  const wrap = document.getElementById("run-detail-wrap");

  const selectedResults = results.filter(_isSelectedResult);
  const evalState = _getSelectedEvalState(results);
  const hasEvals = results.some(r => r.answer_correctness != null);
  const isRunning = run.status === "running";
  // Una run chiusa è valutabile anche se non tutto è andato a buon fine: gli item
  // in 'success' ci sono comunque. Restringere a "completed" lasciava senza
  // pulsante Evaluate proprio le run parziali o con errori.
  // Anche 'cancelled' ed 'error': hanno comunque item in 'success' da valutare.
  // Escluso solo 'running', dove il set di risultati sta ancora cambiando.
  const isComplete = run.status !== "running";

  const askBtnText = selectedResults.some(r => r.status !== "pending") ? "Re-Ask" : "Ask";
  const evalBtnText = evalState.evaluatedAnswered.length > 0 ? "Re-Evaluate" : "Evaluate";

  state.results = results;
  state.hasEvals = hasEvals;
  // Fase 3: la versione realmente risolta dal server (default se non era
  // stata scelta esplicitamente) diventa la "corrente" — così i prossimi
  // poll/refresh restano sulla stessa, invece di ricadere ogni volta sul
  // default lato server.
  state.evalVersionId = runData.eval_version_id || null;
  state.evalVersions = runData.eval_versions || [];
  state.currentAskQuery = _active(progress.run?.status) ? (progress.run.current_query || null) : null;
  state.currentEvalQuery = _active(progress.eval?.status) ? (progress.eval.current_query || null) : null;

  wrap.innerHTML = `
    <div class="card">
      <div class="panel-header">
        <div>
          <span class="panel-title">${esc(run.name)}</span>
          <span style="margin-left:10px">${statusBadge(run.status)}</span>
        </div>
        <div class="btn-row">
          ${!isRunning ? `<button class="btn-primary btn-sm" onclick="executeRun(${pid}, ${rid})">▶ ${askBtnText}</button>` : ""}
          ${isComplete ? `<button class="btn-secondary btn-sm" onclick="startEvaluation(${pid}, ${rid})">▶ ${evalBtnText}</button>` : ""}
          <button class="btn-danger btn-sm" onclick="emergencyResetJobs(${pid}, ${rid})">Emergency Reset Jobs</button>
          <button class="btn-secondary btn-sm" onclick="refreshRunQuestions(${pid}, ${rid})">Refresh Questions</button>
          <button class="btn-secondary btn-sm" id="export-btn-${rid}" onclick="exportRunData(${pid}, ${rid}, false)">Export Q&A</button>
          ${hasEvals ? `<button class="btn-secondary btn-sm" id="export-eval-btn-${rid}" onclick="exportRunData(${pid}, ${rid}, true)">Export evaluation</button>` : ""}
          ${state.evalVersions.length > 1 ? `<button class="btn-secondary btn-sm" onclick="exportRunMultiJudge(${pid}, ${rid})">Export tutti i giudici</button>` : ""}
        </div>
      </div>

      <!-- Run metadata chips -->
      <div class="btn-row" style="margin-bottom:16px;flex-wrap:wrap">
        ${_chipHtml("model", `model: ${run.rag_model || "—"}`)}
        ${_chipHtml("embed", `embed: ${run.embedding_model || "—"}`)}
        ${_chipHtml("top_k", `top_k: ${run.top_k || "—"}`)}
        ${_chipHtml("endpoint", `endpoint: ${run.endpoint || "—"}`)}
      </div>

      <!-- Fase 3: selettore valutazione (quale giudice mostrare) -->
      ${state.evalVersions.length > 0 ? `
      <div class="btn-row" style="margin-bottom:16px;align-items:center;flex-wrap:wrap">
        <label class="text-muted" style="font-size:11px">VALUTAZIONE</label>
        <select class="form-control" style="width:auto;max-width:460px" onchange="switchEvalVersion(${pid}, ${rid}, this.value)">
          ${state.evalVersions.map(v => `
            <option value="${v.id}" ${v.id === state.evalVersionId ? "selected" : ""}>
              ${esc(v.label)}${v.is_baseline ? " (baseline)" : ""} — ${v.n_scored} valutati${v.n_scored_failed ? ` (${v.n_scored_failed} falliti)` : ""}
            </option>
          `).join("")}
        </select>
        ${state.evalVersions.length > 1 ? `<button class="btn-secondary btn-sm" onclick="confirmDeleteEvalVersion(${pid}, ${rid}, ${state.evalVersionId})">Cancella questa valutazione</button>` : ""}
      </div>` : ""}

      <!-- Item saltati per errore del giudice nell'ultima valutazione: un job può
           terminare "done" con 0 valutati/N saltati (es. modello giudice invalido) senza
           che nulla lo segnali se non si apre il terminale — questo banner lo rende visibile. -->
      ${(() => {
        const cur = state.evalVersions.find(v => v.id === state.evalVersionId);
        if (!cur || !cur.n_skipped) return "";
        return `<div class="text-muted" style="font-size:12px;margin:-8px 0 16px">
          ⚠ ${cur.n_skipped} item saltat${cur.n_skipped === 1 ? "o" : "i"} per errore del giudice
          nell'ultima valutazione (controlla il terminale per il dettaglio).
          <a href="#" onclick="openNewJudgeModal(${pid}, ${rid}); return false;">Prova un altro giudice</a>.
        </div>`;
      })()}

      <!-- Progress area -->
      <div id="progress-run-${rid}"></div>
      <div id="progress-eval-${rid}"></div>

      <!-- Summary metrics -->
      <div id="summary-metrics-${rid}">${_renderSummaryMetrics(summary)}</div>

      <!-- Results table -->
      <div id="results-section-${rid}"></div>
    </div>
  `;

  _renderResultsSectionInto(pid, rid);
  // Firma coerente con quanto appena renderizzato: evita un re-render
  // identico e sprecato al primo tick del poller subito dopo questo caricamento.
  state.lastSignature = _resultsSignature(state.results, state.currentAskQuery, state.currentEvalQuery);

  // Riaggancia i poller dei job effettivamente attivi. skipPollerStart evita di
  // rilanciarli quando questa funzione è chiamata da dentro un tick del poller.
  if (!options.skipPollerStart) {
    if (isRunning || _active(progress.run?.status)) _startRunPolling(pid, rid);
    if (_active(progress.eval?.status)) _startEvalPolling(pid, rid);
  }
}

function _renderResultsSectionInto(pid, rid) {
  const state = _getRunViewState(rid);
  const target = document.getElementById(`results-section-${rid}`);
  if (!target) return;

  try {
    target.innerHTML = _renderResultsSection(pid, rid, state.results, state.hasEvals, state.filter, state.sort, state.categoryFilter, state.currentAskQuery, state.currentEvalQuery);
  } catch (err) {
    console.error("[_renderResultsSectionInto] render error:", err);
    return; // don't wipe expanded state on error
  }

  // Il dettaglio è renderizzato pigramente (vedi toggleResultDetail): ogni riga
  // detail-N nasce vuota. Qui si ripopolano e riapronono SOLO quelle tracciate
  // come espanse in state.expandedIds — non tutte, e non via query sul DOM
  // precedente (che qui non esiste già più, essendo stato appena sovrascritto).
  state.expandedIds.forEach(id => {
    const row = document.getElementById(`detail-${id}`);
    if (!row) return;
    if (row.dataset.detailPending) _populateResultDetail(pid, rid, id, row);
    row.style.display = "table-row";
  });

  _updateSummaryMetrics(rid);
}

function _renderResultsSection(pid, rid, results, hasEvals, filter, sort, categoryFilter, currentAskQuery, currentEvalQuery) {
  const visible = _visibleResultsForView(results, filter, sort, categoryFilter);
  const selectedCount = visible.filter(_isSelectedResult).length;
  const allSelected = visible.length > 0 && selectedCount === visible.length;
  const categories = _getCategoryOptions(results);

  return `
    <div class="panel-header" style="margin-bottom:12px;gap:12px;align-items:flex-end;flex-wrap:wrap">
      <div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap">
        <button class="btn-secondary btn-sm" onclick="setRunSelection(${pid}, ${rid}, true)">Select All</button>
        <button class="btn-secondary btn-sm" onclick="setRunSelection(${pid}, ${rid}, false)">Deselect All</button>
        <button class="btn-secondary btn-sm" onclick="selectRunUnprocessed(${pid}, ${rid})">Select Unprocessed</button>
        <span class="text-muted" style="font-size:12px">Selected ${selectedCount}/${visible.length}</span>
      </div>
      <div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap">
        <label class="text-muted" style="font-size:11px">Filter</label>
        <select class="form-control" style="width:auto" onchange="setRunProcessFilter(${pid}, ${rid}, this.value)">
          <option value="all" ${filter === "all" ? "selected" : ""}>All</option>
          <option value="processed" ${filter === "processed" ? "selected" : ""}>Processed</option>
          <option value="unprocessed" ${filter === "unprocessed" ? "selected" : ""}>Unprocessed</option>
        </select>
        <label class="text-muted" style="font-size:11px">Category</label>
        <select class="form-control" style="width:auto" onchange="setRunCategoryFilter(${pid}, ${rid}, this.value)">
          <option value="all" ${categoryFilter === "all" ? "selected" : ""}>All</option>
          ${categories.map(cat => `
            <option value="${esc(cat)}" ${categoryFilter === cat ? "selected" : ""}>${esc(cat)}</option>
          `).join("")}
        </select>
        <label class="text-muted" style="font-size:11px">Sort</label>
        <select class="form-control" style="width:auto" onchange="setRunProcessSort(${pid}, ${rid}, this.value)">
          <option value="default" ${sort === "default" ? "selected" : ""}>Default</option>
          <option value="processed_first" ${sort === "processed_first" ? "selected" : ""}>Processed first</option>
          <option value="unprocessed_first" ${sort === "unprocessed_first" ? "selected" : ""}>Unprocessed first</option>
        </select>
      </div>
    </div>
    ${_renderResultsTable(pid, rid, visible, allSelected, currentAskQuery, currentEvalQuery)}
  `;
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
    </div>
    ${s.invalid_eval_count > 0 ? `
      <div class="text-muted" style="font-size:11px;margin:-12px 0 20px">
        ⚠ ${s.invalid_eval_count} valutazion${s.invalid_eval_count === 1 ? "e" : "i"} non riuscit${s.invalid_eval_count === 1 ? "a" : "e"}
        (punteggio −1): esclus${s.invalid_eval_count === 1 ? "a" : "e"} dalle medie.
        Usa «Rivaluta metriche sospette» per riprovarl${s.invalid_eval_count === 1 ? "a" : "e"}.
      </div>` : ""}`;
}

function _mean(values) {
  const clean = values.filter(v => v != null && !Number.isNaN(v));
  if (!clean.length) return null;
  const sum = clean.reduce((a, b) => a + b, 0);
  return sum / clean.length;
}

function _computeSummaryFromResults(results) {
  if (!results.length) {
    return {
      avg_correctness: null,
      avg_relevance: null,
      avg_faithfulness: null,
      avg_answer_relevance: null,
      avg_latency: null,
      evaluated_count: 0,
      total_count: 0,
    };
  }

  // _score() scarta anche il sentinella -1 (valutazione fallita): è un dato
  // mancante, non un punteggio 0-100. Senza questo la media mostrata a schermo
  // non coincide con quella esportata (vedi exporter._clean_score).
  const _score = v => (v != null && v >= 0);
  // "Evaluated" conta le righe con una valutazione, incluse le fallite: sono
  // state tentate, non sono pending. Le invalide si mostrano a parte.
  const evaluated = results.filter(r => r.answer_correctness != null);
  const invalidCount = results.filter(
    r => [r.answer_correctness, r.context_relevance, r.faithfulness, r.answer_relevance]
      .some(v => v != null && v < 0)
  ).length;
  const correctnessVals = results.map(r => r.answer_correctness).filter(_score);
  const relevanceVals = results.map(r => r.context_relevance).filter(_score);
  const faithfulnessVals = results.map(r => r.faithfulness).filter(_score);
  const answerRelVals = results.map(r => r.answer_relevance).filter(_score);
  const latencyVals = results.map(r => r.latency_sec).filter(v => v != null);

  return {
    avg_correctness: _mean(correctnessVals),
    avg_relevance: _mean(relevanceVals),
    avg_faithfulness: _mean(faithfulnessVals),
    avg_answer_relevance: _mean(answerRelVals),
    avg_latency: _mean(latencyVals),
    evaluated_count: evaluated.length,
    invalid_eval_count: invalidCount,
    total_count: results.length,
  };
}

function _updateSummaryMetrics(rid) {
  const state = _getRunViewState(rid);
  const visible = _visibleResultsForView(state.results, state.filter, state.sort, state.categoryFilter);
  const selected = visible.filter(_isSelectedResult);
  const summary = _computeSummaryFromResults(selected);
  const wrap = document.getElementById(`summary-metrics-${rid}`);
  if (wrap) {
    wrap.innerHTML = _renderSummaryMetrics(summary);
  }
}

// ── Results table ─────────────────────────────────────────────────────────────

function _renderResultsTable(pid, rid, results, allSelected, currentAskQuery, currentEvalQuery) {
  if (!results.length) return '<div class="empty-state">No results yet</div>';

  // Responsive: on small screens collapse some columns
  return `
    <div class="results-table-wrap">
      <table class="data-table results-table">
        <thead>
          <tr>
            <th><input type="checkbox" ${allSelected ? "checked" : ""} onchange="setRunSelection(${pid}, ${rid}, this.checked)" title="Select/Deselect all" /></th>
            <th>#</th>
            <th>Query</th>
            <th>Category</th>
            <th class="col-hide-sm">Ask</th>
            <th class="col-hide-sm">Eval</th>
            <th class="col-hide-sm">Latency</th>
            <th>Actions</th>
          </tr>
        </thead>
        <tbody>
          ${results.map((r, i) => {
    // Il backend tronca a 100 char (`query[:100]`) prima di pubblicare
    // current_query nel progress: si confronta con lo stesso troncamento
    // per capire se questa è la riga in elaborazione in questo momento.
    const qTrunc = (r.query || "").slice(0, 100);
    const isCurrentAsk = !!currentAskQuery && qTrunc === currentAskQuery;
    const isCurrentEval = !!currentEvalQuery && qTrunc === currentEvalQuery;
    const rowClass = [
      r.status === 'error' ? 'row-error' : '',
      isCurrentAsk ? 'row-processing-ask' : '',
      isCurrentEval ? 'row-processing-eval' : '',
    ].filter(Boolean).join(' ');
    return `
            <tr class="${rowClass}">
              <td><input type="checkbox" ${_isSelectedResult(r) ? "checked" : ""} onchange="toggleResultSelection(${pid}, ${rid}, ${r.id}, this.checked)" /></td>
              <td class="text-mono text-muted">${i + 1}</td>
              <td class="col-query">
                <span style="display:flex;align-items:center;gap:6px;min-width:0">
                  ${isCurrentAsk ? _processingIcon('ask') : ""}${isCurrentEval ? _processingIcon('eval') : ""}
                  <span class="truncate query-truncate" style="min-width:0;flex:1" title="${esc(r.query)}">${esc(r.query)}</span>
                </span>
              </td>
              <td>${esc(_normalizeCategory(r))}</td>
              <td class="col-hide-sm">${getIcon(r.status, 'ask')}</td>
              <td class="col-hide-sm">${getIcon(r.answer_correctness != null ? 'success' : 'pending', 'eval')}</td>
              <td class="col-hide-sm text-mono">${r.latency_sec != null ? r.latency_sec.toFixed(2) + "s" : "—"}</td>
              <td>
                <button class="btn-secondary btn-sm" onclick="toggleResultDetail(${pid}, ${rid}, ${r.id})">Detail</button>
              </td>
            </tr>
            <tr id="detail-${r.id}" style="display:none" data-detail-pending="1">
              <td colspan="8" style="padding:0"></td>
            </tr>
          `;
  }).join("")}
        </tbody>
      </table>
    </div>
  `;
}

// ── Result detail (expanded row) ──────────────────────────────────────────────

/* ── Per-field format override state: Map<fieldId, formatKey> ── */
const _fieldFormatOverride = new Map();

/* ── Copy to clipboard helper ── */
function copyToClipboard(text, btnEl) {
  navigator.clipboard.writeText(text).then(() => {
    const orig = btnEl.innerHTML;
    btnEl.innerHTML = `<svg width="10" height="10" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3"><polyline points="20 6 9 17 4 12"/></svg>`;
    btnEl.classList.add('copy-btn-success');
    setTimeout(() => { btnEl.innerHTML = orig; btnEl.classList.remove('copy-btn-success'); }, 1600);
  }).catch(() => toast('Copia non riuscita', 'error'));
}

/* ── Main copy button (header-level, shows icon + label) ── */
function _copyBtn(rawText) {
  const encoded = btoa(unescape(encodeURIComponent(rawText)));
  return `<button class="copy-btn" title="Copia testo raw"
    onclick="copyToClipboard(decodeURIComponent(escape(atob('${encoded}'))), this)">
    <svg width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5">
      <rect x="9" y="9" width="13" height="13" rx="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/>
    </svg> Copia
  </button>`;
}

/* ── Inline micro copy button (for individual JSON values) ── */
function _microCopyBtn(rawText) {
  const encoded = btoa(unescape(encodeURIComponent(rawText)));
  return `<button class="copy-btn-micro" title="Copia"
    onclick="event.stopPropagation();copyToClipboard(decodeURIComponent(escape(atob('${encoded}'))), this)">
    <svg width="9" height="9" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5">
      <rect x="9" y="9" width="13" height="13" rx="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/>
    </svg>
  </button>`;
}

/* ── Format detection ── */
function _detectFormat(str) {
  if (!str) return 'raw';
  const t = str.trim();

  // Strict JSON
  if (t.startsWith('{') || t.startsWith('[')) {
    try { JSON.parse(t); return 'json'; } catch (_) { }
  }

  // Python-style dict/list (single quotes)
  if (t.startsWith("{'") || t.startsWith("['")) {
    const j = t.replace(/'/g, '"').replace(/\bTrue\b/g, 'true').replace(/\bFalse\b/g, 'false').replace(/\bNone\b/g, 'null');
    try { JSON.parse(j); return 'json'; } catch (_) { }
  }

  // XML / HTML
  if (t.startsWith('<') && t.includes('>') && t.includes('</')) return 'xml';

  // CSV: at least 2 lines with consistent comma count (>=2 cols)
  const lines = t.split('\n').filter(l => l.trim());
  if (lines.length >= 2) {
    const cols = lines[0].split(',').length;
    if (cols >= 2 && lines.slice(0, 5).every(l => l.split(',').length === cols)) return 'csv';
  }

  // Markdown-lite
  if (/^#{1,3} /m.test(t) || /\*\*.+\*\*/m.test(t)) return 'markdown';

  return 'raw';
}

function _pyDictToJson(str) {
  const j = str.trim()
    .replace(/'/g, '"')
    .replace(/\bTrue\b/g, 'true')
    .replace(/\bFalse\b/g, 'false')
    .replace(/\bNone\b/g, 'null');
  try { return JSON.parse(j); } catch (_) { return null; }
}

/* ── All available view modes ── */
const _VIEW_MODES = [
  { key: 'raw', label: 'Raw' },
  { key: 'json', label: 'JSON' },
  { key: 'xml', label: 'XML' },
  { key: 'csv', label: 'CSV' },
  { key: 'markdown', label: 'MD' },
];

/* ── Format switcher tabs ── */
function _formatSwitcher(fieldId, activeFmt) {
  return `<div class="fmt-switcher" id="fmt-switcher-${fieldId}">
    ${_VIEW_MODES.map(m => `
      <button
        class="fmt-tab ${activeFmt === m.key ? 'fmt-tab-active' : ''}"
        onclick="_switchFieldFormat('${fieldId}', '${m.key}')"
        title="Visualizza come ${m.label}"
      >${m.label}</button>
    `).join('')}
  </div>`;
}

/* ── Switch handler: updates override map and re-renders the field body ── */
function _switchFieldFormat(fieldId, newFmt) {
  _fieldFormatOverride.set(fieldId, newFmt);

  // Update tab active states
  const switcher = document.getElementById(`fmt-switcher-${fieldId}`);
  if (switcher) {
    switcher.querySelectorAll('.fmt-tab').forEach(btn => {
      btn.classList.toggle('fmt-tab-active', btn.textContent.trim().toLowerCase() === newFmt || btn.textContent.trim() === newFmt);
    });
    // Re-match by onclick attribute to be safe
    switcher.querySelectorAll('.fmt-tab').forEach(btn => {
      const match = btn.getAttribute('onclick').includes(`'${newFmt}'`);
      btn.classList.toggle('fmt-tab-active', match);
    });
  }

  // Re-render just the body div
  const bodyEl = document.getElementById(`fmt-body-${fieldId}`);
  if (bodyEl) {
    const raw = decodeURIComponent(escape(atob(bodyEl.dataset.raw || '')));
    bodyEl.innerHTML = _renderBodyForFormat(raw, newFmt);
  }
}

/* ── Renders the content area for a given format ── */
function _renderBodyForFormat(raw, fmt) {
  if (!raw) return `<span class="text-muted">—</span>`;
  raw = raw.trim(); // ← rimuove leading/trailing whitespace e newline nascosti

  if (fmt === 'json') {
    // Try strict JSON first, then python dict
    let parsed = null;
    try { parsed = JSON.parse(raw); } catch (_) { }
    if (parsed === null) parsed = _pyDictToJson(raw);
    if (parsed !== null) {
      return `<div class="json-viewer">${_renderJsonValue(parsed, 0)}</div>`;
    }
    return `<div class="fmt-error">⚠ Non è JSON valido</div><pre class="answer-pre">${esc(raw)}</pre>`;
  }

  if (fmt === 'xml') {
    return _renderXml(raw);
  }

  if (fmt === 'csv') {
    const result = _renderCsv(raw);
    return result || `<div class="fmt-error">⚠ Non sembra CSV valido</div><pre class="answer-pre">${esc(raw)}</pre>`;
  }

  if (fmt === 'markdown') {
    return _renderMarkdownLite(raw);
  }

  // 'raw' or fallback
  return `<pre class="answer-pre">${esc(raw)}</pre>`;
}

/* ── Master answer field renderer — now with switcher ── */
function _renderAnswerField(raw, fieldId, showFormatSwitcher = true) {
  if (!raw) return `<span class="text-muted">—</span>`;
  raw = raw.trim(); // ← pulisce il testo prima di qualsiasi elaborazione

  const autoFmt = _detectFormat(raw);
  const activeFmt = showFormatSwitcher ? (_fieldFormatOverride.get(fieldId) || autoFmt) : 'raw';
  const encoded = btoa(unescape(encodeURIComponent(raw)));

  return `
    ${showFormatSwitcher ? _formatSwitcher(fieldId, activeFmt) : ''}
    <div class="fmt-body" id="fmt-body-${fieldId}" data-raw="${encoded}">
      ${_renderBodyForFormat(raw, activeFmt)}
    </div>
  `;
}

/* ── JSON renderer (with inline micro-copy on string values) ── */
function _renderJsonValue(val, depth) {
  depth = depth || 0;
  if (val === null) return `<span class="json-null">null</span>`;
  if (typeof val === 'boolean') return `<span class="json-bool">${val}</span>`;
  if (typeof val === 'number') return `<span class="json-num">${val}</span>`;
  if (typeof val === 'string') {
    const copyIcon = val.length > 0 ? _microCopyBtn(val) : '';
    if (val.length > 60) {
      return `<span class="json-str-wrap">${copyIcon}<span class="json-str json-str-block">${esc(val)}</span></span>`;
    }
    return `<span class="json-str-wrap">${copyIcon}<span class="json-str">"${esc(val)}"</span></span>`;
  }
  if (Array.isArray(val)) {
    if (val.length === 0) return `<span class="json-empty">[]</span>`;
    // Array of objects → mini-cards (e.g. sources list)
    if (typeof val[0] === 'object' && val[0] !== null) {
      return `<div class="json-card-list">
        ${val.map((item, idx) => `
          <div class="json-card">
            <div class="json-card-idx">#${idx + 1}</div>
            ${_renderJsonValue(item, depth + 1)}
          </div>
        `).join('')}
      </div>`;
    }
    return `<div class="json-array">
      ${val.map((item, idx) => `
        <div class="json-array-item">
          <span class="json-idx">[${idx}]</span>
          <div class="json-array-val">${_renderJsonValue(item, depth + 1)}</div>
        </div>
      `).join('')}
    </div>`;
  }
  if (typeof val === 'object') {
    const keys = Object.keys(val);
    if (keys.length === 0) return `<span class="json-empty">{}</span>`;
    return `<div class="json-obj${depth > 0 ? ' json-obj-nested' : ''}">
      ${keys.map(k => `
        <div class="json-field">
          <span class="json-key">${esc(k)}</span>
          <div class="json-field-val">${_renderJsonValue(val[k], depth + 1)}</div>
        </div>
      `).join('')}
    </div>`;
  }
  return `<span>${esc(String(val))}</span>`;
}

/* ── XML renderer ── */
function _syntaxHighlightXml(xmlStr) {
  return esc(xmlStr)
    .replace(/(&lt;\/?)([\w:.-]+)/g, '$1<span class="xml-tag">$2</span>')
    .replace(/([\w:.-]+)(=&quot;)/g, '<span class="xml-attr">$1</span>$2')
    .replace(/(&quot;[^&]*&quot;)/g, '<span class="xml-val">$1</span>');
}

function _renderXml(str) {
  try {
    const parser = new DOMParser();
    const doc = parser.parseFromString(str.trim(), 'application/xml');
    if (doc.querySelector('parsererror')) throw new Error();
    return `<div class="xml-viewer"><pre class="xml-pre">${_syntaxHighlightXml(str.trim())}</pre></div>`;
  } catch (_) {
    return `<div class="fmt-error">⚠ Non è XML valido</div><pre class="answer-pre">${esc(str)}</pre>`;
  }
}

/* ── CSV renderer ── */
function _renderCsv(str) {
  const lines = str.trim().split('\n').filter(l => l.trim());
  if (lines.length < 2) return null;
  const headers = lines[0].split(',').map(h => h.trim().replace(/^"|"$/g, ''));
  const rows = lines.slice(1).map(l => l.split(',').map(c => c.trim().replace(/^"|"$/g, '')));
  return `<div class="csv-viewer">
    <table class="csv-table">
      <thead><tr>${headers.map(h => `<th>${esc(h)}</th>`).join('')}</tr></thead>
      <tbody>${rows.map(r => `<tr>${r.map(c => `<td>${esc(c)}</td>`).join('')}</tr>`).join('')}</tbody>
    </table>
  </div>`;
}

/* ── Markdown-lite renderer ── */
function _renderMarkdownLite(str) {
  const html = esc(str)
    .replace(/^### (.+)$/gm, '<h4 class="md-h4">$1</h4>')
    .replace(/^## (.+)$/gm, '<h3 class="md-h3">$1</h3>')
    .replace(/^# (.+)$/gm, '<h2 class="md-h2">$1</h2>')
    .replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>')
    .replace(/\*(.+?)\*/g, '<em>$1</em>')
    .replace(/`(.+?)`/g, '<code class="md-code">$1</code>')
    .replace(/\n/g, '<br>');
  return `<div class="md-viewer">${html}</div>`;
}



function _renderResultDetail(pid, rid, r, hasEvals) {
  const contexts = Array.isArray(r.retrieved_contexts) ? r.retrieved_contexts : [];

  const getBarColor = (val) => {
    if (val === 0) return 'var(--red)';
    if (val <= 40) return 'var(--red)';
    if (val <= 75) return 'var(--yellow)';
    return 'var(--green)';
  };

  const renderBar = (label, val) => {
    if (val == null) return "";
    const pct = Math.max(0, Math.min(100, val));
    const color = getBarColor(pct);
    const fillStyle = pct === 0
      ? `width:3px; background:${color}`
      : `width:${pct}%; background:${color}`;
    const isZero = pct === 0;
    return `
      <div class="bar-row ${isZero ? 'bar-row-zero' : ''}">
        <div class="bar-label">${label}</div>
        <div class="bar-track"><div class="bar-fill" style="${fillStyle}"></div></div>
        <div class="bar-val ${isZero ? 'bar-val-zero' : ''}">${Math.round(pct)}</div>
      </div>
    `;
  };

  return `
    <div class="result-row-expanded">

      <!-- Full query -->
      <div class="detail-section">
        <div class="detail-field-header">
          <div class="detail-section-label">
            <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5"><circle cx="11" cy="11" r="8"/><path d="m21 21-4.35-4.35"/></svg>
            Query
          </div>
          ${r.query ? _copyBtn(r.query) : ''}
        </div>
        <div class="detail-query-text">${esc(r.query || '')}</div>
      </div>

      <!-- Traccia dell'esecuzione: quanti tentativi, cosa era fallito, quando -->
      ${(r.attempt_count > 1 || r.last_error || r.answered_at) ? `
        <div style="font-size:10px;color:var(--text-3);font-family:var(--mono);margin-bottom:10px">
          ${r.answered_at ? `risposta: ${esc(String(r.answered_at).slice(0, 19).replace('T', ' '))}` : ''}
          ${r.attempt_count > 1 ? ` · <span style="color:var(--yellow)">${r.attempt_count} tentativi</span>` : ''}
          ${r.last_error ? `<div style="margin-top:4px;color:var(--yellow)">⚠ errore precedente: ${esc(String(r.last_error).slice(0, 220))}</div>` : ''}
        </div>` : ''}

      <!-- Expected vs Generated -->
      <div class="detail-answers-grid">
        <div class="detail-answer-col">
          <div class="detail-field-header">
            <div class="detail-section-label detail-label-expected">
              <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5"><path d="M9 11l3 3L22 4"/><path d="M21 12v7a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11"/></svg>
              Expected Answer
              <span class="detail-label-hint">(golden dataset)</span>
            </div>
            ${r.expected_answer ? _copyBtn(r.expected_answer) : ''}
          </div>
          <div class="detail-answer-box detail-answer-expected">
            ${_renderAnswerField(r.expected_answer, 'exp-' + r.id, false)}
          </div>
        </div>
        <div class="detail-answer-col">
          <div class="detail-field-header" style="justify-content: space-between; display: flex; width: 100%;">
            <div style="display:flex; align-items:center; gap: 8px;">
              <div class="detail-section-label detail-label-generated" style="margin-bottom:0;">
                <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5"><polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2"/></svg>
                Generated Answer
                <span class="detail-label-hint">(RAG output)</span>
              </div>
            </div>
            <div style="display:flex; gap: 8px; align-items:center;">
                ${r.raw_response ? `<button class="copy-btn" onclick="const el = document.getElementById('raw-res-${r.id}'); el.style.display = el.style.display === 'none' ? 'block' : 'none';">RAW Response</button>` : ''}
                ${r.generated_answer ? _copyBtn(r.generated_answer) : ''}
            </div>
          </div>
          <div class="detail-answer-box detail-answer-generated">
            ${_renderAnswerField(r.generated_answer, 'gen-' + r.id)}
          </div>
          ${r.raw_response ? `
          <div id="raw-res-${r.id}" style="display: none; margin-top: 12px; border-radius: 8px; overflow: hidden;">
            <div class="detail-answer-box" style="background: color-mix(in srgb, var(--purple, #8b5cf6) 8%, var(--bg-1, #fff)); border-color: color-mix(in srgb, var(--purple, #8b5cf6) 25%, var(--border)); padding: 0;">
              <div style="padding: 10px 12px; border-bottom: 1px solid var(--border); text-align: right;">
                ${_copyBtn(typeof r.raw_response === 'object' ? JSON.stringify(r.raw_response, null, 2) : String(r.raw_response))}
              </div>
              <pre class="answer-pre" style="margin: 0; padding: 10px 12px; white-space: pre-wrap; font-family: monospace; background: transparent;">${esc(typeof r.raw_response === 'object' ? JSON.stringify(r.raw_response, null, 2) : String(r.raw_response))}</pre>
            </div>
          </div>
          ` : ''}
        </div>
      </div>

      <!-- Retrieved contexts count & list -->
      <div class="detail-section">
        <div class="detail-field-header" style="cursor: pointer; user-select: none;" onclick="const content = this.nextElementSibling; const icon = this.querySelector('.toggle-icon'); if(content.style.display === 'none') { content.style.display = 'block'; icon.style.transform = 'rotate(180deg)'; } else { content.style.display = 'none'; icon.style.transform = 'rotate(0deg)'; }">
          <div class="detail-section-label" style="display: flex; align-items: center; width: 100%;">
            <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" style="margin-right: 6px;"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/></svg>
            Retrieved Contexts (${contexts.length})
            <div style="flex-grow: 1;"></div>
            <svg class="toggle-icon" width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" style="transition: transform 0.2s;"><polyline points="6 9 12 15 18 9"/></svg>
          </div>
        </div>
        <div style="display: none; margin-top: 8px;">
          ${contexts.length ? _renderJsonValue(contexts, 0) : '<div class="text-muted" style="padding:6px 0">No contexts retrieved</div>'}
        </div>
      </div>

      <!-- Eval bars -->
      ${hasEvals && r.answer_correctness != null ? `
        <div class="detail-section">
          <div class="detail-section-label">
            <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5"><polyline points="22 12 18 12 15 21 9 3 6 12 2 12"/></svg>
            Evaluation Scores
          </div>
          <div class="eval-bars-grid">
            ${renderBar("Correctness", r.answer_correctness)}
            ${renderBar("Ctx Relevance", r.context_relevance)}
            ${renderBar("Faithfulness", r.faithfulness)}
            ${renderBar("Ans Relevance", r.answer_relevance)}
          </div>
          <div style="margin-top:8px; font-size:10px; color:var(--text-3); font-family:var(--mono);">
            Giudice: ${esc(r.evaluator_model || "—")}${r.judge_temperature != null ? ` · temp ${r.judge_temperature}` : ""}${r.judge_attempts ? ` · ${r.judge_attempts} tentativ${r.judge_attempts === 1 ? "o" : "i"}` : ""}${r.judge_prompt_hash ? ` · prompt ${esc(r.judge_prompt_hash)}` : ""}
          </div>
          ${r.judge_raw_response ? `
            <details style="margin-top:8px">
              <summary style="cursor:pointer;font-size:11px;color:var(--text-3)">
                Risposta grezza del giudice
              </summary>
              <pre class="answer-pre" style="margin-top:6px">${esc(r.judge_raw_response)}</pre>
            </details>` : ""}
        </div>
      ` : ""}

      <!-- Action buttons -->
      <div class="detail-section btn-row" style="margin-top: 16px; border-top: 1px solid var(--border-2); padding-top: 12px; display: flex; gap: 8px;">
        <button class="btn-danger btn-sm" onclick="clearResultEvaluation(${pid}, ${rid}, ${r.id})">Rimuovi Valutazione</button>
        <button class="btn-danger btn-sm" onclick="clearResultGeneratedAnswer(${pid}, ${rid}, ${r.id})">Cancella Risposta (+ Valutazione)</button>
        <button class="btn-danger btn-sm" onclick="removeResultFromRun(${pid}, ${rid}, ${r.id})">Rimuovi Domanda dalla Run</button>
      </div>

    </div>
  `;
}

async function toggleResultDetail(pid, rid, resultId) {
  const row = document.getElementById(`detail-${resultId}`);
  if (!row) return;
  const state = _getRunViewState(rid);

  if (row.style.display === "none") {
    row.style.display = "table-row";
    state.expandedIds.add(resultId);
    if (row.dataset.detailPending) await _populateResultDetail(pid, rid, resultId, row);
  } else {
    row.style.display = "none";
    state.expandedIds.delete(resultId);
  }
}

// Popola pigramente il contenuto (finora vuoto) di una riga di dettaglio. Se
// la riga in cache non ha mai avuto risposta/contesti — item completato
// mentre il poller era in modalità slim, vedi _mergeSlimResults — li recupera
// con una singola GET prima di renderizzare, invece di aspettare il prossimo
// fetch pieno (che con Evaluate in corso può non arrivare mai).
async function _populateResultDetail(pid, rid, resultId, row) {
  const state = _getRunViewState(rid);
  const idx = state.results.findIndex(x => Number(x.id) === Number(resultId));
  if (idx === -1) return;
  let r = state.results[idx];

  if (r.status === "success" && r.generated_answer == null) {
    const td = row.querySelector("td");
    td.innerHTML = '<div class="text-muted" style="padding:10px 14px;font-size:12px">Caricamento dettaglio…</div>';
    try {
      const full = await API.getRunResult(pid, rid, resultId, state.evalVersionId);
      // Ricalcola l'indice: un tick del poller può aver sostituito state.results
      // mentre questa fetch era in volo.
      const idx2 = state.results.findIndex(x => Number(x.id) === Number(resultId));
      r = { ...(idx2 !== -1 ? state.results[idx2] : r), ...full };
      if (idx2 !== -1) state.results[idx2] = r;
    } catch (err) {
      td.innerHTML = '<div class="text-muted" style="padding:10px 14px;font-size:12px">Impossibile caricare il dettaglio.</div>';
      return;
    }
  }

  row.querySelector("td").innerHTML = _renderResultDetail(pid, rid, r, state.hasEvals);
  delete row.dataset.detailPending;
}

async function emergencyResetJobs(pid, rid) {
  const ok = confirm(
    "Questa operazione forza lo stop di tutti i job della run (running/pending) e li marca come errore. Continuare?"
  );
  if (!ok) return;

  try {
    const res = await API.resetRunJobs(pid, rid);
    await refreshRunsList(pid);
    await openRunDetail(pid, rid);
    toast(`Jobs resettati: ${res.updated || 0}`, "success");
  } catch (e) {
    toast("Reset jobs fallito", "error");
  }
}

// ── Export ────────────────────────────────────────────────────────────────────

async function exportRunData(pid, rid, withEval) {
  const btnId = withEval ? `export-eval-btn-${rid}` : `export-btn-${rid}`;
  const btn = document.getElementById(btnId);
  const originalText = btn ? btn.textContent : null;

  if (btn) {
    btn.disabled = true;
    btn.textContent = 'Download...';
  }

  try {
    const state = _getRunViewState(rid);
    const data = await API.exportRunData(pid, rid, withEval, state.evalVersionId);
    const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `run_${rid}${withEval ? '_evaluated' : ''}_${Date.now()}.json`;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
    toast('Dati esportati con successo', 'success');
  } catch (e) {
    toast('Errore di rete durante l\'esportazione', 'error');
  } finally {
    if (btn) {
      btn.disabled = false;
      btn.textContent = originalText;
    }
  }
}

async function exportRunMultiJudge(pid, rid) {
  try {
    const data = await API.exportRunMultiJudge(pid, rid);
    const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `run_${rid}_multi_judge_${Date.now()}.json`;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
    toast('Export multi-giudice completato', 'success');
  } catch (e) {
    toast(e.message || 'Errore durante l\'esportazione', 'error');
  }
}

function setRunProcessFilter(pid, rid, value) {
  const state = _getRunViewState(rid);
  state.filter = value;
  _renderResultsSectionInto(pid, rid);
}

async function setRunCategoryFilter(pid, rid, value) {
  const state = _getRunViewState(rid);
  state.categoryFilter = value;
  _renderResultsSectionInto(pid, rid);

  try {
    await API.updateRunSelection(pid, rid, { selected: false });
    const visible = _visibleResultsForView(state.results, state.filter, state.sort, state.categoryFilter);
    const ids = visible.map(r => r.id);
    if (ids.length) {
      await API.updateRunSelection(pid, rid, { selected: true, result_ids: ids });
    }
    await refreshRunsList(pid);
    await openRunDetail(pid, rid);
  } catch (e) {
    toast(e.message, "error");
  }
}

function setRunProcessSort(pid, rid, value) {
  const state = _getRunViewState(rid);
  state.sort = value;
  _renderResultsSectionInto(pid, rid);
}

async function setRunSelection(pid, rid, selected) {
  try {
    const state = _getRunViewState(rid);
    const categoryFilter = state.categoryFilter || "all";
    if (categoryFilter !== "all") {
      const visible = _visibleResultsForView(state.results, state.filter, state.sort, categoryFilter);
      const ids = visible.map(r => r.id);
      if (!ids.length) return;
      await API.updateRunSelection(pid, rid, { selected, result_ids: ids });
    } else {
      await API.updateRunSelection(pid, rid, { selected });
    }
    await refreshRunsList(pid);
    await openRunDetail(pid, rid);
  } catch (e) {
    toast(e.message, "error");
  }
}

async function toggleResultSelection(pid, rid, resultId, selected) {
  try {
    await API.updateRunSelection(pid, rid, { selected, result_ids: [resultId] });
    const state = _getRunViewState(rid);
    state.results = state.results.map(r => r.id === resultId ? { ...r, is_selected: selected ? 1 : 0 } : r);
    _renderResultsSectionInto(pid, rid);
    await refreshRunsList(pid);
    _updateSummaryMetrics(rid);
  } catch (e) {
    toast(e.message, "error");
  }
}

async function selectRunUnprocessed(pid, rid) {
  try {
    const res = await API.selectRunUnprocessed(pid, rid);
    toast(`Selected ${res.updated || 0} unprocessed questions`, "info");
    await refreshRunsList(pid);
    await openRunDetail(pid, rid);
  } catch (e) {
    toast(e.message, "error");
  }
}

async function processUnprocessedFromAskModal(pid, rid) {
  try {
    const res = await API.selectRunUnprocessed(pid, rid);
    closeModal();
    toast(`Selected ${res.updated || 0} unprocessed questions`, "info");
    await executeRun(pid, rid, "resume");
  } catch (e) {
    toast(e.message, "error");
  }
}

async function executeSelectedFromAskModal(pid, rid) {
  closeModal();
  await executeRun(pid, rid, "selected");
}

async function retryErrorsFromAskModal(pid, rid) {
  try {
    const runData = await API.getRun(pid, rid);
    const errorIds = runData.results.filter(r => r.status === "error").map(r => r.id);
    if (!errorIds.length) {
      closeModal();
      toast("Nessun item in errore da riprocessare", "info");
      return;
    }
    await API.updateRunSelection(pid, rid, { selected: false });
    await API.updateRunSelection(pid, rid, { selected: true, result_ids: errorIds });
    closeModal();
    toast(`Selezionati ${errorIds.length} item in errore`, "info");
    await executeRun(pid, rid, "selected");
  } catch (e) {
    toast(e.message, "error");
  }
}

async function reEvalSuspiciousFromModal(pid, rid) {
  try {
    const runData = await API.getRun(pid, rid);
    const suspiciousResults = runData.results
      .filter(r => r.status === "success")
      .filter(r => [r.answer_correctness, r.context_relevance, r.faithfulness, r.answer_relevance]
        .some(v => v === -1 || v === 0 || v === 1))
      .map(r => ({ id: r.id, query: r.query }));

    if (!suspiciousResults.length) {
      closeModal();
      toast("Nessun item con metriche sospette", "info");
      return;
    }

    closeModal();
    showRunResultSelectionModal({
      title: "Rivaluta metriche sospette",
      results: suspiciousResults,
      preSelectedIds: new Set(suspiciousResults.map(r => r.id)),
      onConfirm: async (selectedIds) => {
        if (!selectedIds.length) {
          toast("Nessun item selezionato", "warning");
          return;
        }
        await API.updateRunSelection(pid, rid, { selected: false });
        await API.updateRunSelection(pid, rid, { selected: true, result_ids: selectedIds });
        toast(`Selezionati ${selectedIds.length} item sospetti`, "info");
        await startEvaluation(pid, rid, "overwrite");
      }
    });
  } catch (e) {
    toast(e.message, "error");
  }
}

async function refreshRunQuestions(pid, rid) {
  try {
    const [runData, golden] = await Promise.all([
      API.getRun(pid, rid),
      API.listGoldenQuestions(pid)
    ]);

    const allGoldenIds = golden.map(q => q.id);
    const goldenIdSet = new Set(allGoldenIds);
    const runGoldenIds = new Set(
      runData.results
        .map(r => r.golden_item_id)
        .filter(id => id != null)
        .map(id => Number(id))
        .filter(id => Number.isFinite(id))
    );

    const orphanCount = runData.results.filter(r => {
      const gid = r.golden_item_id;
      return gid == null || !goldenIdSet.has(gid);
    }).length;

    showQuestionSelectionModal(pid, {
      title: "Aggiorna domande della run",
      preSelectedIds: new Set(allGoldenIds),
      showAutoSync: true,
      goldenQuestions: golden,
      onConfirm: async (selectedIds) => {
        const selectedSet = new Set(selectedIds);
        const toAdd = selectedIds.filter(id => !runGoldenIds.has(id));
        const toRemove = Array.from(runGoldenIds).filter(id => !selectedSet.has(id));
        const removedCount = toRemove.length + orphanCount;

        if (removedCount > 0) {
          const orphanMsg = orphanCount > 0
            ? `, oltre a ${orphanCount} domande non piu presenti nel golden`
            : "";
          if (!confirm(`Stai per rimuovere ${toRemove.length} domande dalla run${orphanMsg}. Continuare?`)) {
            return;
          }
        }

        try {
          await API.setRunQuestions(pid, rid, { question_ids: selectedIds });
          toast(`Run aggiornata: +${toAdd.length} aggiunte, -${removedCount} rimosse.`, "success");
          await refreshRunsList(pid);
          await openRunDetail(pid, rid);
        } catch (e) {
          toast(e.message, "error");
        }
      },
      onAutoSync: async () => {
        const res = await API.syncRunQuestions(pid, rid, { remove_orphans: false });

        if ((res.orphans_count || 0) > 0) {
          openModal(`
            <div class="modal-title">Sync Questions: domande non piu nel golden</div>
            <p style="font-size: 14px; margin-bottom: 16px;">Aggiunte nuove domande: <b>${res.added || 0}</b>.</p>
            <p style="font-size: 14px; margin-bottom: 20px;">Sono presenti <b>${res.orphans_count}</b> domande nella run che non esistono piu nel golden dataset. Vuoi eliminarle dalla run o mantenerle solo qui?</p>
            <div class="btn-row" style="flex-direction: column; gap: 10px;">
              <button class="btn-danger" style="width:100%" onclick="confirmRemoveOrphanRunQuestions(${pid}, ${rid});">Elimina dalla run</button>
              <button class="btn-secondary" style="width:100%" onclick="keepOrphanRunQuestions(${pid}, ${rid}, ${res.added || 0}, ${res.orphans_count || 0});">Mantieni solo nella run</button>
            </div>
          `);
          return;
        }

        toast(`Sync completata: +${res.added || 0} nuove domande`, "success");
        await refreshRunsList(pid);
        await openRunDetail(pid, rid);
      }
    });
  } catch (e) {
    toast(e.message, "error");
  }
}

async function confirmRemoveOrphanRunQuestions(pid, rid) {
  try {
    const res = await API.syncRunQuestions(pid, rid, { remove_orphans: true });
    closeModal();
    toast(`Sync completata: +${res.added || 0}, rimosse ${res.removed || 0} domande`, "success");
    await refreshRunsList(pid);
    await openRunDetail(pid, rid);
  } catch (e) {
    toast(e.message, "error");
  }
}

async function keepOrphanRunQuestions(pid, rid, added, orphanCount) {
  closeModal();
  toast(`Sync completata: +${added || 0}; mantenute ${orphanCount || 0} domande solo nella run`, "info");
  await refreshRunsList(pid);
  await openRunDetail(pid, rid);
}

// ── Clear / Delete Actions ──────────────────────────────────────────────────

async function clearResultEvaluation(pid, rid, resultId) {
  if (!confirm("Sei sicuro di voler rimuovere la valutazione per questa domanda?")) return;
  try {
    await API.clearResultEvaluation(pid, rid, resultId);
    toast("Valutazione rimossa", "success");
    await openRunDetail(pid, rid);
  } catch (e) {
    toast("Errore di rete", "error");
  }
}

async function clearResultGeneratedAnswer(pid, rid, resultId) {
  if (!confirm("Sei sicuro di voler rimuovere la risposta generata? ATTENZIONE: Questo eliminerà anche la relativa valutazione per questa domanda.")) return;
  try {
    await API.clearResultAnswer(pid, rid, resultId);
    toast("Risposta e valutazione rimosse", "success");
    await openRunDetail(pid, rid);
  } catch (e) {
    toast("Errore di rete", "error");
  }
}

async function removeResultFromRun(pid, rid, resultId) {
  if (!confirm("Sei sicuro di voler rimuovere questa domanda dalla list della run? (Verrà eliminata per sempre da questa esecuzione).")) return;
  try {
    await API.deleteRunResult(pid, rid, resultId);
    toast("Domanda rimossa dalla run", "success");
    await refreshRunsList(pid);
    await openRunDetail(pid, rid);
  } catch (e) {
    toast("Errore di rete", "error");
  }
}