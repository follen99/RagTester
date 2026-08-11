/* Judges tab: confronto/accordo fra giudici (Fase 3) */

const _JUDGE_METRIC_LABELS = {
  answer_correctness: "Correctness",
  context_relevance: "Context Rel.",
  faithfulness: "Faithfulness",
  answer_relevance: "Answer Rel.",
  avg_quality: "Avg Quality",
};

let _judgesViewState = { pid: null, judges: [] };

async function renderJudgesTab(pid) {
  const view = document.getElementById("tab-judges");
  view.innerHTML = `<div class="spinner"></div>`;

  let judges = [];
  try {
    judges = await API.listProjectJudges(pid);
  } catch (e) {
    view.innerHTML = `<div class="empty-state">Errore nel caricamento dei giudici: ${esc(e.message)}</div>`;
    return;
  }

  _judgesViewState = { pid, judges };

  if (!judges.length) {
    view.innerHTML = `<div class="empty-state">Nessuna valutazione trovata in questo progetto. Esegui Evaluate su almeno una run.</div>`;
    return;
  }

  const judgeOptions = judges.map(j =>
    `<option value="${esc(j.judge_model)}">${esc(j.judge_model)}</option>`
  ).join("");

  view.innerHTML = `
    <div class="card" style="margin-bottom:16px" id="jc-campaign-section"></div>

    <div class="card" style="margin-bottom:16px">
      <div class="panel-header">
        <span class="panel-title">Export per analisi esterna</span>
      </div>
      <div class="text-muted" style="font-size:12px;margin-bottom:12px">
        α di Krippendorff e κ pesato restano fuori dal tool (scelte metodologiche non banali):
        questi export sono il formato per calcolarli con pandas/scipy/krippendorff fuori dall'app.
      </div>
      <div class="btn-row" style="margin-bottom:10px;align-items:center">
        <label class="text-muted" style="font-size:11px">AMBITO</label>
        <select id="jc-export-scope" class="form-control" style="width:auto">
          <option value="">Tutto il progetto</option>
        </select>
      </div>
      <div class="text-muted" style="font-size:12px;margin-bottom:12px" id="jc-export-scope-hint">
        Sull'intero progetto entrano anche baseline storiche, valutazioni manuali e campagne
        precedenti, e la ripetizione è dedotta dall'ordine cronologico delle versioni.
        Per analizzare una campagna selezionala qui: le ripetizioni diventano quelle del
        disegno e il digest guadagna la sezione L1-L4.
      </div>
      <div class="btn-row">
        <button class="btn-secondary btn-sm" onclick="exportJudgeScoresCsv()">Punteggi per item (.csv)</button>
        <button class="btn-secondary btn-sm" onclick="exportJudgeAgreementCsv()">Accordo fra coppie (.csv)</button>
        <button class="btn-secondary btn-sm" onclick="exportJudgeReliabilityCsv()">Affidabilità (.csv)</button>
        <button class="btn-secondary btn-sm" onclick="exportJudgeStabilityCsv()">Stabilità test-retest (.csv)</button>
        <button class="btn-secondary btn-sm" onclick="exportJudgeDigestMd()">Digest completo (.md)</button>
      </div>
    </div>

    <div class="card" style="margin-bottom:16px">
      <div class="panel-header"><span class="panel-title">Stabilità del giudice (test-retest)</span></div>
      <div class="text-muted" style="font-size:12px;margin-bottom:12px">
        Quanto lo <b>stesso</b> giudice varia rivalutando gli stessi identici item. È il pavimento
        di rumore contro cui va letto l'accordo fra giudici diversi: un disaccordo fra A e B più
        piccolo della variabilità di A con sé stesso non è una differenza di giudizio, è rumore.
        Per misurarla serve valutare due o più volte la stessa run con lo stesso giudice
        («Valuta con un altro giudice» → riseleziona lo stesso modello: viene creata una ripetizione).
      </div>
      <div id="jc-stability-result"><div class="spinner"></div></div>
    </div>

    <div class="card" style="margin-bottom:16px">
      <div class="panel-header"><span class="panel-title">Affidabilità operativa</span></div>
      <div class="text-muted" style="font-size:12px;margin-bottom:12px">
        Un giudice che non produce un giudizio valido non è utilizzabile a prescindere da
        quanto concordi quando ci riesce — è metà della risposta a "l'SLM può fare da giudice?".
      </div>
      ${_renderJudgeReliabilityTable(judges)}
    </div>

    <div class="card" style="margin-bottom:16px">
      <div class="panel-header"><span class="panel-title">Accordo fra giudici</span></div>
      <div class="btn-row" style="margin-bottom:12px;flex-wrap:wrap;align-items:center">
        <label class="text-muted" style="font-size:11px">GIUDICE A</label>
        <select id="jc-judge-a" class="form-control" style="width:auto" onchange="_onJudgePairChange()">${judgeOptions}</select>
        <label class="text-muted" style="font-size:11px">GIUDICE B</label>
        <select id="jc-judge-b" class="form-control" style="width:auto" onchange="_onJudgePairChange()">${judgeOptions}</select>
        <label class="text-muted" style="font-size:11px">RAGGRUPPA PER</label>
        <select id="jc-groupby" class="form-control" style="width:auto" onchange="_onJudgePairChange()">
          <option value="">Nessuno</option>
          <option value="run">Run (modello RAG)</option>
          <option value="category">Categoria</option>
        </select>
      </div>
      <div id="jc-agreement-result"></div>
    </div>

    <div class="card">
      <div class="panel-header"><span class="panel-title">Item con maggior disaccordo</span></div>
      <div class="btn-row" style="margin-bottom:12px;align-items:center">
        <label class="text-muted" style="font-size:11px">METRICA</label>
        <select id="jc-disagree-metric" class="form-control" style="width:auto" onchange="_onJudgePairChange()">
          ${Object.entries(_JUDGE_METRIC_LABELS).map(([k, label]) => `<option value="${k}">${label}</option>`).join("")}
        </select>
      </div>
      <div id="jc-disagreements-result"></div>
    </div>
  `;

  // Preseleziona due giudici distinti se disponibili, per mostrare subito un confronto reale.
  const selA = document.getElementById("jc-judge-a");
  const selB = document.getElementById("jc-judge-b");
  if (judges.length > 1) selB.value = judges[1].judge_model;

  await _onJudgePairChange();
  await _renderStabilitySection(pid, judges);
  await renderCampaignSection(pid); // views/judges_campaign.js
  _fillExportScopeSelect();
}

// Le campagne sono caricate da renderCampaignSection: il selettore di ambito
// va popolato dopo, non nell'innerHTML iniziale.
function _fillExportScopeSelect() {
  const sel = document.getElementById("jc-export-scope");
  if (!sel || typeof _campaignState === "undefined") return;
  (_campaignState.campaigns || []).forEach(c => {
    const opt = document.createElement("option");
    opt.value = String(c.id);
    opt.textContent = `Campagna #${c.id} — ${c.name}`;
    sel.appendChild(opt);
  });
}

function _exportScope() {
  const sel = document.getElementById("jc-export-scope");
  const campaign_id = sel && sel.value ? Number(sel.value) : null;
  return { campaign_id, suffix: campaign_id ? `campaign_${campaign_id}` : String(_judgesViewState.pid) };
}

function _renderJudgeReliabilityTable(judges) {
  return `
    <div class="results-table-wrap">
      <table class="data-table">
        <thead>
          <tr><th>Giudice</th><th>Provider</th><th>Run</th><th>Copertura</th><th>Falliti</th><th>Secondi giudizi</th><th>Tentativi medi</th></tr>
        </thead>
        <tbody>
          ${judges.map(j => {
            const r = j.reliability || {};
            return `<tr>
              <td class="text-mono">${esc(j.judge_model)}</td>
              <td>${esc(j.provider_kind)}</td>
              <td class="text-mono">${r.n_runs || 0}</td>
              <td class="text-mono">${r.coverage_pct != null ? r.coverage_pct + "%" : "—"} <span class="text-muted">(${r.n_scored || 0}/${r.n_eligible || 0})</span></td>
              <td class="text-mono">${r.n_failed || 0}</td>
              <td class="text-mono">${r.n_second_opinions || 0}</td>
              <td class="text-mono">${r.mean_attempts != null ? r.mean_attempts : "—"}</td>
            </tr>`;
          }).join("")}
        </tbody>
      </table>
    </div>
  `;
}

// Due giudici sono confrontabili solo run per run (ogni evaluation_versions
// appartiene a UNA run): l'unione delle run in cui ENTRAMBI sono stati
// applicati è il confronto sull'intero corpus richiesto dall'utente.
function _buildPairsForJudges(judgeAModel, judgeBModel) {
  const judges = _judgesViewState.judges;
  const ja = judges.find(j => j.judge_model === judgeAModel);
  const jb = judges.find(j => j.judge_model === judgeBModel);
  if (!ja || !jb) return [];
  const runsB = new Map(jb.applications.map(a => [a.run_id, a.version_id]));
  const pairs = [];
  ja.applications.forEach(a => {
    if (runsB.has(a.run_id)) {
      pairs.push({ run_id: a.run_id, version_a: a.version_id, version_b: runsB.get(a.run_id) });
    }
  });
  return pairs;
}

async function _onJudgePairChange() {
  const pid = _judgesViewState.pid;
  const judgeA = document.getElementById("jc-judge-a").value;
  const judgeB = document.getElementById("jc-judge-b").value;
  const groupBy = document.getElementById("jc-groupby").value || null;
  const metric = document.getElementById("jc-disagree-metric").value;

  const agreementEl = document.getElementById("jc-agreement-result");
  const disagreeEl = document.getElementById("jc-disagreements-result");

  if (judgeA === judgeB) {
    agreementEl.innerHTML = `<div class="text-muted" style="font-size:12px">Seleziona due giudici diversi.</div>`;
    disagreeEl.innerHTML = "";
    return;
  }

  const pairs = _buildPairsForJudges(judgeA, judgeB);
  if (!pairs.length) {
    agreementEl.innerHTML = `<div class="empty-state">Nessuna run è stata valutata da ENTRAMBI i giudici selezionati.</div>`;
    disagreeEl.innerHTML = "";
    return;
  }

  agreementEl.innerHTML = `<div class="spinner"></div>`;
  disagreeEl.innerHTML = `<div class="spinner"></div>`;

  try {
    const [agreement, disagreements] = await Promise.all([
      API.judgeAgreement(pid, { pairs, group_by: groupBy }),
      API.judgeDisagreements(pid, { pairs, metric, limit: 20 }),
    ]);
    agreementEl.innerHTML = _renderAgreementResult(agreement, pairs.length);
    disagreeEl.innerHTML = _renderDisagreementsTable(disagreements);
  } catch (e) {
    agreementEl.innerHTML = `<div class="empty-state">Errore: ${esc(e.message)}</div>`;
    disagreeEl.innerHTML = "";
  }
}

function _fmtJudgeStat(v, decimals = 1) {
  return v == null ? "—" : Number(v).toFixed(decimals);
}

function _renderJudgeStatsRow(label, stats) {
  stats = stats || {};
  const rho = stats.spearman_rho;
  const rhoClass = rho == null ? "" : rho >= 0.7 ? "score-high" : rho >= 0.4 ? "score-mid" : "score-low";
  return `<tr>
    <td>${label}</td>
    <td class="text-mono">${stats.n_pairs || 0}</td>
    <td class="text-mono">${_fmtJudgeStat(stats.mean_delta)}</td>
    <td class="text-mono">${_fmtJudgeStat(stats.mae)}</td>
    <td class="text-mono">${_fmtJudgeStat(stats.sd_delta)}</td>
    <td class="text-mono">${stats.pct_within_10 != null ? stats.pct_within_10 + "%" : "—"}</td>
    <td>${rho != null ? `<span class="score-pill ${rhoClass}">${_fmtJudgeStat(rho, 3)}</span>` : "—"}</td>
  </tr>`;
}

function _renderJudgeStatsTable(byMetric, title) {
  return `
    ${title ? `<div style="font-weight:600;margin:14px 0 6px;font-size:13px">${esc(title)}</div>` : ""}
    <div class="results-table-wrap">
      <table class="data-table">
        <thead>
          <tr><th>Metrica</th><th>N coppie</th><th>Bias (B−A)</th><th>MAE</th><th>Dev.std Δ</th><th>Entro ±10</th><th>ρ Spearman</th></tr>
        </thead>
        <tbody>
          ${Object.entries(_JUDGE_METRIC_LABELS).map(([key, label]) => _renderJudgeStatsRow(label, byMetric[key])).join("")}
        </tbody>
      </table>
    </div>
  `;
}

function _renderAgreementResult(result, nRuns) {
  let html = `<div class="text-muted" style="font-size:12px;margin-bottom:8px">
    Confronto sull'unione di ${nRuns} run valutate da entrambi i giudici.
    Bias e MAE sono su scala 0-100; ρ di Spearman è la misura decisiva per "i due giudici ordinano
    gli item allo stesso modo" — un bias alto ma ρ alto resta correggibile, un ρ basso no.
  </div>`;
  html += _renderJudgeStatsTable(result.overall, null);
  const groupKeys = Object.keys(result.groups || {});
  if (groupKeys.length) {
    groupKeys.forEach(k => {
      html += _renderJudgeStatsTable(result.groups[k], `Gruppo: ${esc(k)}`);
    });
  }
  return html;
}

function _renderDisagreementsTable(items) {
  if (!items.length) return `<div class="empty-state">Nessun item in comune per questa metrica.</div>`;
  return `
    <div class="results-table-wrap">
      <table class="data-table">
        <thead><tr><th>Domanda</th><th>Categoria</th><th>A</th><th>B</th><th>Δ</th></tr></thead>
        <tbody>
          ${items.map(it => `
            <tr>
              <td class="truncate" style="max-width:360px" title="${esc(it.query || "")}">${esc(it.query || "")}</td>
              <td>${esc(it.category || "—")}</td>
              <td class="text-mono">${it.score_a}</td>
              <td class="text-mono">${it.score_b}</td>
              <td class="text-mono">${it.delta > 0 ? "+" : ""}${it.delta}</td>
            </tr>
          `).join("")}
        </tbody>
      </table>
    </div>
  `;
}

// ── Stabilità test-retest ─────────────────────────────────────────────────────

async function _renderStabilitySection(pid, judges) {
  const el = document.getElementById("jc-stability-result");
  if (!el) return;

  const repeatable = judges.filter(j => (j.max_repetitions || 0) >= 2);
  if (!repeatable.length) {
    el.innerHTML = `<div class="empty-state">
      Nessun giudice ha ancora ripetizioni. Per misurare la stabilità, valuta la stessa run
      almeno due volte con lo stesso giudice.
    </div>`;
    return;
  }

  try {
    const results = await Promise.all(
      repeatable.map(j => API.judgeSelfConsistency(pid, {
        judge_model: j.judge_model, provider_kind: j.provider_kind,
      }))
    );
    el.innerHTML = results.map(_renderStabilityForJudge).join("");
  } catch (e) {
    el.innerHTML = `<div class="empty-state">Errore: ${esc(e.message)}</div>`;
  }
}

function _renderStabilityForJudge(sc) {
  if (!sc || !sc.n_runs_with_repetitions) return "";
  const ov = sc.overall || {};
  const agg = ov.aggregate || {};

  const metricRows = Object.entries(_JUDGE_METRIC_LABELS).map(([key, label]) => {
    const s = ov[key] || {};
    return `<tr>
      <td>${label}</td>
      <td class="text-mono">${s.n_items || 0}</td>
      <td class="text-mono">${_fmtJudgeStat(s.mean_item_stdev, 2)}</td>
      <td class="text-mono">${_fmtJudgeStat(s.max_item_stdev, 2)}</td>
    </tr>`;
  }).join("");

  const runRows = (sc.runs || []).map(r => `<tr>
    <td>${esc(r.run_name || "—")}</td>
    <td class="text-mono">${esc(r.rag_model || "—")}</td>
    <td class="text-mono">${r.n_repetitions}</td>
    <td class="text-mono">${(r.avg_quality_per_repetition || []).join(" · ")}</td>
    <td class="text-mono">${_fmtJudgeStat(r.avg_quality_stdev, 3)}</td>
    <td class="text-mono">${_fmtJudgeStat(r.avg_quality_range, 3)}</td>
  </tr>`).join("");

  return `
    <div style="margin-bottom:20px">
      <div style="font-weight:600;margin-bottom:6px;font-size:13px">
        ${esc(sc.judge_model)} <span class="text-muted">— ${sc.n_runs_with_repetitions} run con ripetizioni</span>
      </div>
      <div class="text-muted" style="font-size:12px;margin-bottom:8px">
        Dev.std dell'Avg Quality aggregata fra ripetizioni:
        <b>${_fmtJudgeStat(agg.mean_avg_quality_stdev, 3)}</b>
        (max ${_fmtJudgeStat(agg.max_avg_quality_stdev, 3)}) —
        è la variabilità del numero che finisce nelle tabelle.
      </div>
      <div class="results-table-wrap" style="margin-bottom:10px">
        <table class="data-table">
          <thead><tr><th>Metrica</th><th>N item</th><th>Dev.std media per item</th><th>Dev.std max</th></tr></thead>
          <tbody>${metricRows}</tbody>
        </table>
      </div>
      <div class="results-table-wrap">
        <table class="data-table">
          <thead><tr><th>Run</th><th>Modello RAG</th><th>Rip.</th><th>Avg Quality per ripetizione</th><th>Dev.std</th><th>Escursione</th></tr></thead>
          <tbody>${runRows}</tbody>
        </table>
      </div>
    </div>
  `;
}

// ── Export (§7.5) ─────────────────────────────────────────────────────────────

function _allJudgedRunIds() {
  const ids = new Set();
  _judgesViewState.judges.forEach(j => j.applications.forEach(a => ids.add(a.run_id)));
  return Array.from(ids);
}

async function exportJudgeScoresCsv() {
  const pid = _judgesViewState.pid;
  const { campaign_id, suffix } = _exportScope();
  const run_ids = _allJudgedRunIds();
  if (!run_ids.length) { toast("Nessuna run valutata da esportare", "warning"); return; }
  try {
    await downloadJudgeExport(pid, "export-scores-csv", { run_ids, campaign_id },
      `judge_scores_${suffix}.csv`, "text/csv");
    toast("Punteggi per item esportati", "success");
  } catch (e) { toast(e.message, "error"); }
}

async function exportJudgeAgreementCsv() {
  const pid = _judgesViewState.pid;
  const { campaign_id, suffix } = _exportScope();
  try {
    await downloadJudgeExport(pid, "export-agreement-csv", { campaign_id },
      `judge_agreement_${suffix}.csv`, "text/csv");
    toast("Accordo fra coppie esportato", "success");
  } catch (e) { toast(e.message, "error"); }
}

async function exportJudgeReliabilityCsv() {
  const pid = _judgesViewState.pid;
  const { campaign_id, suffix } = _exportScope();
  try {
    await downloadJudgeExport(pid, "export-reliability-csv", { campaign_id },
      `judge_reliability_${suffix}.csv`, "text/csv");
    toast("Affidabilità esportata", "success");
  } catch (e) { toast(e.message, "error"); }
}

async function exportJudgeStabilityCsv() {
  const pid = _judgesViewState.pid;
  const { campaign_id, suffix } = _exportScope();
  try {
    await downloadJudgeExport(pid, "export-stability-csv", { campaign_id },
      `judge_stability_${suffix}.csv`, "text/csv");
    toast("Stabilità test-retest esportata", "success");
  } catch (e) { toast(e.message, "error"); }
}

async function exportJudgeDigestMd() {
  const pid = _judgesViewState.pid;
  const { campaign_id, suffix } = _exportScope();
  try {
    // Con campaign_id il digest calcola anche L1-L4 (bootstrap incluso): qualche
    // secondo di attesa, il toast lo dichiara invece di lasciare il pulsante muto.
    if (campaign_id) toast("Digest con statistica L1-L4 in preparazione…", "info");
    await downloadJudgeExport(pid, "export-digest-md", { campaign_id },
      `judge_digest_${suffix}.md`, "text/markdown");
    toast("Digest esportato", "success");
  } catch (e) { toast(e.message, "error"); }
}
