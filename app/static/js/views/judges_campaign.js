/* Campagna di meta-valutazione dei giudici (Cap. 4 Parte II della tesi):
   reticolo giudice × generatore su un substrato congelato all'avvio.
   services/judge_campaign.py + services/judge_stats.py sul backend. */

let _campaignState = { pid: null, campaigns: [], runs: [], providers: [], projectJudges: [], settings: {} };
let _newCampaignSpecs = []; // [{judge_model, provider_kind, provider_id}]
let _newCampaignPreflight = null;
let _campaignPollTimer = null;
let _campaignCollapsedGroups = new Set(); // chiavi di gruppo (provider) collassate nel selettore giudici
let _campaignDefaultJudgeModel = "";
let _campaignDefaultKind = "ollama";

async function renderCampaignSection(pid) {
  const el = document.getElementById("jc-campaign-section");
  if (!el) return;
  el.innerHTML = `<div class="spinner"></div>`;

  let campaigns = [], runs = [], providers = [], projectJudges = [], settings = {};
  try {
    [campaigns, runs, providers, projectJudges, settings] = await Promise.all([
      API.listJudgeCampaigns(pid),
      API.listRuns(pid),
      API.listProviders().catch(() => []),
      API.listProjectJudges(pid).catch(() => []),
      API.getSettings().catch(() => ({})),
    ]);
  } catch (e) {
    el.innerHTML = `<div class="empty-state">Errore nel caricamento della campagna: ${esc(e.message)}</div>`;
    return;
  }
  _campaignState = { pid, campaigns, runs, providers, projectJudges, settings };

  el.innerHTML = `
    <div class="panel-header">
      <span class="panel-title">Campagna di meta-valutazione</span>
      <button class="btn-primary btn-sm" onclick="openNewCampaignModal()">Nuova campagna</button>
    </div>
    <div class="text-muted" style="font-size:12px;margin-bottom:12px">
      Reticolo completo giudice × generatore sulle risposte già archiviate: i modelli già testati
      come generatori vengono riusati come giudici. Il substrato viene <b>congelato</b> alla
      creazione, così il bilanciamento fra celle resta garantito qualunque cosa succeda dopo alla
      selezione delle righe. Le celle 'self' (un modello che giudica se stesso) sono usate per
      stimare il bias di auto-valutazione, non per l'accordo.
    </div>
    ${campaigns.length
      ? _renderCampaignList(campaigns)
      : `<div class="empty-state">Nessuna campagna ancora. Crea la prima con «Nuova campagna».</div>`}
    <div id="jc-campaign-detail" style="margin-top:16px"></div>
  `;
}

function _campaignStatusBadge(status) {
  const map = { draft: "status-pending", running: "status-running", paused: "status-error", done: "status-completed", error: "status-error" };
  return `<span class="status-badge ${map[status] || ""}">${esc(status)}</span>`;
}

function _renderCampaignList(campaigns) {
  return `
    <div class="results-table-wrap">
      <table class="data-table">
        <thead><tr><th>Nome</th><th>Stato</th><th>Creata</th><th></th></tr></thead>
        <tbody>
          ${campaigns.map(c => `
            <tr>
              <td>${esc(c.name)}</td>
              <td><span id="jc-camp-list-badge-${c.id}">${_campaignStatusBadge(c.status)}</span></td>
              <td class="text-mono">${esc((c.created_at || "").replace("T", " ").replace("Z", ""))}</td>
              <td class="btn-row">
                <button class="btn-secondary btn-sm" onclick="openCampaignDetail(${c.id})">Apri</button>
                <button class="btn-secondary btn-sm" onclick="openRenameCampaignModal(${c.id})">Rinomina</button>
                <button class="btn-danger btn-sm" onclick="openDeleteCampaignModal(${c.id})">Elimina</button>
              </td>
            </tr>`).join("")}
        </tbody>
      </table>
    </div>
  `;
}

// ── Rinomina ed eliminazione ─────────────────────────────────────────────
// Il disegno di una campagna (substrato, celle, giudici) è congelato per
// costruzione: l'unico campo modificabile è il nome. Tutto il resto si
// cambia solo creando una campagna nuova.

function openRenameCampaignModal(campaignId) {
  const campaign = (_campaignState.campaigns || []).find(c => c.id === campaignId);
  openModal(`
    <div class="modal-title">Rinomina campagna #${campaignId}</div>
    <div class="form-group">
      <label>Nome</label>
      <input type="text" id="jc-rename-input" class="form-control"
             value="${esc(campaign ? campaign.name : "")}" maxlength="200">
    </div>
    <div class="btn-row" style="margin-top:12px">
      <button class="btn-primary" onclick="confirmRenameCampaign(${campaignId})">Salva</button>
      <button class="btn-secondary" onclick="closeModal()">Annulla</button>
    </div>
  `);
  const input = document.getElementById("jc-rename-input");
  input.focus();
  input.select();
  input.addEventListener("keydown", e => {
    if (e.key === "Enter") confirmRenameCampaign(campaignId);
  });
}

async function confirmRenameCampaign(campaignId) {
  const name = document.getElementById("jc-rename-input").value.trim();
  if (!name) { toast("Il nome non può essere vuoto", "warning"); return; }
  try {
    await API.renameCampaign(_campaignState.pid, campaignId, name);
    closeModal();
    toast("Campagna rinominata", "success");
    await renderCampaignSection(_campaignState.pid);
  } catch (e) { toast(e.message, "error"); }
}

async function openDeleteCampaignModal(campaignId) {
  openModal(`<div class="modal-title">Elimina campagna</div><div class="spinner"></div>`);
  let pre;
  try {
    pre = await API.campaignDeletionPreview(_campaignState.pid, campaignId);
  } catch (e) {
    openModal(`
      <div class="modal-title">Elimina campagna</div>
      <div class="empty-state">Errore: ${esc(e.message)}</div>
      <div class="btn-row" style="margin-top:12px"><button class="btn-secondary" onclick="closeModal()">Chiudi</button></div>
    `);
    return;
  }

  if (pre.blockers.length) {
    openModal(`
      <div class="modal-title">Elimina campagna</div>
      <div class="empty-state" style="border-color:var(--red);color:var(--red)">
        ${pre.blockers.map(b => esc(b)).join("<br>")}
      </div>
      <div class="btn-row" style="margin-top:12px"><button class="btn-secondary" onclick="closeModal()">Chiudi</button></div>
    `);
    return;
  }

  // Le valutazioni NON sono figlie della campagna: sopravvivono all'eliminazione
  // a meno che non si chieda esplicitamente il contrario. Vanno mostrate come
  // scelta, perché sono l'unico dato non riproducibile senza rifare i calcoli.
  const baselineNote = pre.baseline_versions.length
    ? `<div class="text-muted" style="font-size:12px;margin-top:6px">
         ${pre.baseline_versions.length} versione/i marcata/e come baseline non verrà cancellata in nessun caso:
         è ciò che legge l'export legacy delle run.
       </div>`
    : "";

  openModal(`
    <div class="modal-title">Elimina «${esc(pre.name)}» (#${pre.campaign_id})</div>
    <div class="text-muted" style="font-size:12px;margin-bottom:10px">
      Verranno eliminati <b>${pre.n_cells}</b> celle e il substrato congelato di
      <b>${pre.n_items}</b> item. Il disegno sperimentale non è ricostruibile dopo.
    </div>
    <div class="card" style="padding:10px;margin-bottom:10px">
      <label style="display:flex;gap:8px;align-items:flex-start;cursor:pointer">
        <input type="checkbox" id="jc-delete-purge" style="margin-top:3px">
        <span>
          <b>Cancella anche le ${pre.n_evaluations} valutazioni</b>
          (${pre.n_versions} versioni di giudizio prodotte dalla campagna).
          <span class="text-muted" style="font-size:12px">
            Senza la spunta restano sulle run come valutazioni sciolte: continueranno a
            comparire negli export a livello di progetto, ma senza più una campagna
            che le attribuisca a un disegno.
          </span>
        </span>
      </label>
      ${baselineNote}
    </div>
    <div class="text-muted" style="font-size:12px;margin-bottom:10px;color:var(--red)">
      Azione irreversibile.
    </div>
    <div class="btn-row" style="margin-top:12px">
      <button class="btn-danger" onclick="confirmDeleteCampaign(${pre.campaign_id})">Elimina</button>
      <button class="btn-secondary" onclick="closeModal()">Annulla</button>
    </div>
  `);
}

async function confirmDeleteCampaign(campaignId) {
  const purge = document.getElementById("jc-delete-purge").checked;
  try {
    const res = await API.deleteCampaign(_campaignState.pid, campaignId, purge);
    closeModal();
    toast(
      res.n_versions_deleted
        ? `Campagna eliminata — ${res.n_versions_deleted} versioni di giudizio cancellate`
        : `Campagna eliminata — ${res.n_versions_kept} versioni di giudizio conservate sulle run`,
      "success",
    );
    await renderJudgesTab(_campaignState.pid);
  } catch (e) { toast(e.message, "error"); }
}

// ── Creazione campagna ───────────────────────────────────────────────────

function openNewCampaignModal() {
  const { runs, providers, projectJudges, settings } = _campaignState;
  // Suggerimento di partenza: un giudice per ciascun rag_model distinto fra
  // le run del progetto, risolto a un provider registrato quando possibile —
  // è il caso normale della metodologia (riusare gli stessi modelli generatori).
  const ragModels = Array.from(new Set(runs.map(r => r.rag_model).filter(Boolean)));
  _newCampaignSpecs = ragModels.map(m => {
    const match = providers.find(p => (p.models || []).includes(m));
    return { judge_model: m, provider_kind: match ? match.kind : "ollama", provider_id: match ? match.id : null };
  });
  if (!_newCampaignSpecs.length && projectJudges.length) {
    _newCampaignSpecs = [{ judge_model: projectJudges[0].judge_model, provider_kind: projectJudges[0].provider_kind, provider_id: null }];
  }
  _newCampaignPreflight = null;
  _campaignCollapsedGroups = new Set();
  // Stesso modello che verrebbe usato scegliendo "(default)" in Impostazioni
  // (mirror di _resolveDefaultJudgeModel in views/runs.js) — un gruppo in più
  // nel selettore, per non forzare la registrazione di un provider quando il
  // giudice voluto è già il modello di default corrente.
  _campaignDefaultJudgeModel = typeof _resolveDefaultJudgeModel === "function"
    ? _resolveDefaultJudgeModel(settings || {})
    : (settings.evaluator_model || settings.ollama_model || "");
  _campaignDefaultKind = (settings || {}).llm_provider === "google" ? "google" : "ollama";

  openModal(`
    <div class="modal-title">Nuova campagna di meta-valutazione</div>
    <div class="form-group">
      <label>Nome</label>
      <input id="ncamp-name" class="form-control" placeholder="es. Corpus 1 — reticolo completo" />
    </div>
    <div class="form-group">
      <label>Run da includere (i corpora della campagna)</label>
      <div class="results-table-wrap" style="max-height:160px;overflow-y:auto">
        <table class="data-table">
          <tbody>
            ${runs.map(r => `
              <tr>
                <td style="width:24px"><input type="checkbox" class="ncamp-run-cb" value="${r.id}" checked /></td>
                <td>${esc(r.name)}</td>
                <td class="text-mono">${esc(r.rag_model || "—")}</td>
              </tr>`).join("")}
          </tbody>
        </table>
      </div>
    </div>
    <div class="form-group">
      <label>Ripetizioni per cella</label>
      <input id="ncamp-repetitions" type="number" min="1" max="5" value="1" class="form-control" style="width:80px" />
      <div class="text-muted" style="font-size:11px;margin-top:4px">
        Almeno 2 su un sottoinsieme servono a stimare la stabilità test-retest (L2) — può essere
        accodata anche in seguito, dalla diagnostica ripetizioni.
      </div>
    </div>
    <div class="form-group">
      <label>Giudici (di norma: gli stessi modelli già usati come generatori)</label>
      <div class="text-muted" style="font-size:11px;margin-bottom:6px">
        Modelli raggruppati per provider (Impostazioni → Provider LLM). Freccia → per abilitare un
        modello come giudice, freccia ← per disabilitarlo.
      </div>
      <div id="ncamp-judge-selector"></div>
    </div>
    <div id="ncamp-preflight-result"></div>
    <div class="btn-row" style="margin-top:12px">
      <button class="btn-primary" onclick="runCampaignPreflight()">Verifica (preflight)</button>
      <button class="btn-secondary" onclick="closeModal()">Annulla</button>
    </div>
  `);
  _renderJudgeSelector();
}

// ── Selettore giudici a due colonne (disponibili -> selezionati) ──────────

function _judgeGroups() {
  const groups = _campaignState.providers.map(p => ({
    key: `p${p.id}`, id: p.id, kind: p.kind, models: p.models || [],
    label: `${p.name} (${PROVIDER_KIND_LABELS[p.kind] || p.kind})`,
  }));
  if (_campaignDefaultJudgeModel) {
    groups.unshift({
      key: "default", id: null, kind: _campaignDefaultKind, models: [_campaignDefaultJudgeModel],
      label: `Default (Impostazioni — ${PROVIDER_KIND_LABELS[_campaignDefaultKind] || _campaignDefaultKind})`,
    });
  }
  return groups;
}

function _toggleJudgeGroup(key) {
  if (_campaignCollapsedGroups.has(key)) _campaignCollapsedGroups.delete(key);
  else _campaignCollapsedGroups.add(key);
  _renderJudgeSelector();
}

function _moveJudgeToSelected(providerId, kind, model) {
  const already = _newCampaignSpecs.some(s => s.judge_model === model && (s.provider_id ?? null) === providerId);
  if (already) return;
  _newCampaignSpecs.push({ judge_model: model, provider_kind: kind, provider_id: providerId });
  _renderJudgeSelector();
}

function _removeCampaignSpec(i) {
  _newCampaignSpecs.splice(i, 1);
  _renderJudgeSelector();
}

function _renderJudgeSelector() {
  const el = document.getElementById("ncamp-judge-selector");
  if (!el) return;

  const selectedKeys = new Set(_newCampaignSpecs.map(s => `${s.provider_id ?? "default"}::${s.judge_model}`));
  const groups = _judgeGroups();

  const leftHtml = groups.length ? groups.map(g => {
    const collapsed = _campaignCollapsedGroups.has(g.key);
    const available = g.models.filter(m => !selectedKeys.has(`${g.id ?? "default"}::${m}`));
    const idArg = g.id ?? "null";
    return `
      <div class="jsel-group">
        <div class="jsel-group-header" onclick="_toggleJudgeGroup('${g.key}')">
          <span class="jsel-chevron">${collapsed ? "▸" : "▾"}</span>
          <span>${esc(g.label)}</span>
          <span class="text-muted" style="font-size:11px;margin-left:auto">${available.length}</span>
        </div>
        ${collapsed ? "" : (available.length
          ? available.map(m => `
              <div class="jsel-row">
                <button class="jsel-arrow" title="Abilita come giudice" onclick='_moveJudgeToSelected(${idArg}, ${JSON.stringify(g.kind)}, ${JSON.stringify(m)})'>→</button>
                <span class="text-mono">${esc(m)}</span>
              </div>`).join("")
          : `<div class="jsel-empty">${g.id != null ? "Nessun modello dichiarato — aggiungine in Provider LLM" : "—"}</div>`)}
      </div>
    `;
  }).join("") : `<div class="jsel-empty">Nessun provider registrato — vai in Impostazioni → Provider LLM.</div>`;

  const rightHtml = _newCampaignSpecs.length
    ? _newCampaignSpecs.map((s, i) => `
        <div class="jsel-row">
          <button class="jsel-arrow" title="Disabilita" onclick="_removeCampaignSpec(${i})">←</button>
          <span class="text-mono">${esc(s.judge_model)}</span>
          <span class="text-muted" style="font-size:11px;margin-left:auto">${esc(PROVIDER_KIND_LABELS[s.provider_kind] || s.provider_kind)}</span>
        </div>`).join("")
    : `<div class="jsel-empty">Nessun giudice selezionato.</div>`;

  el.innerHTML = `
    <div class="jsel-columns">
      <div class="jsel-col">
        <div class="jsel-col-title">Disponibili</div>
        <div class="jsel-col-body">${leftHtml}</div>
      </div>
      <div class="jsel-col">
        <div class="jsel-col-title">Giudici selezionati</div>
        <div class="jsel-col-body">${rightHtml}</div>
      </div>
    </div>
  `;
}

function _selectedRunIds() {
  return Array.from(document.querySelectorAll(".ncamp-run-cb:checked")).map(cb => Number(cb.value));
}

async function runCampaignPreflight() {
  const pid = _campaignState.pid;
  const runIds = _selectedRunIds();
  const el = document.getElementById("ncamp-preflight-result");
  if (!runIds.length) { toast("Seleziona almeno una run", "warning"); return; }
  if (!_newCampaignSpecs.length) { toast("Aggiungi almeno un giudice", "warning"); return; }

  el.innerHTML = `<div class="spinner"></div>`;
  try {
    const pre = await API.campaignPreflight(pid, { run_ids: runIds, judge_specs: _newCampaignSpecs });
    _newCampaignPreflight = pre;
    el.innerHTML = _renderPreflightResult(pre, runIds);
  } catch (e) {
    el.innerHTML = `<div class="empty-state">Errore: ${esc(e.message)}</div>`;
  }
}

function _affinityChip(aff) {
  const styles = {
    self: "border-color:var(--red);color:var(--red)",
    family: "border-color:var(--yellow);color:var(--yellow)",
    hetero: "border-color:var(--text-3);color:var(--text-3)",
  };
  return `<span class="chip" style="${styles[aff] || ""}">${aff}</span>`;
}

function _renderPreflightResult(pre, runIds) {
  const blockers = pre.blockers.length
    ? `<div class="empty-state" style="border-color:var(--red);color:var(--red)">
        <b>Bloccanti:</b><ul style="margin:6px 0 0 18px">${pre.blockers.map(b => `<li>${esc(b)}</li>`).join("")}</ul>
      </div>` : "";
  const warnings = pre.warnings.length
    ? `<div class="text-muted" style="font-size:12px;margin:8px 0;color:var(--yellow)">
        ${pre.warnings.map(w => `⚠ ${esc(w)}`).join("<br>")}
      </div>` : "";

  const matrix = pre.affinity_matrix.length ? `
    <div class="results-table-wrap" style="margin:10px 0">
      <table class="data-table">
        <thead><tr><th>Giudice</th>${pre.rag_models.map(m => `<th class="text-mono">${esc(m)}</th>`).join("")}</tr></thead>
        <tbody>
          ${pre.affinity_matrix.map(row => `
            <tr>
              <td class="text-mono">${esc(row.judge_model)}</td>
              ${row.cells.map(c => `<td>${_affinityChip(c.affinity)}</td>`).join("")}
            </tr>`).join("")}
        </tbody>
      </table>
    </div>
    <div class="text-muted" style="font-size:11px">
      <span style="color:var(--red)">self</span> = stesso modello (usato per stimare il bias, escluso dall'accordo) ·
      <span style="color:var(--yellow)">family</span> = stesso lignaggio, taglia diversa ·
      <span style="color:var(--text-3)">hetero</span> = nessuna parentela nota.
      Un'affinità sbagliata? Correggila in <b>Impostazioni → Identità modelli</b> e riesegui il preflight.
    </div>
  ` : "";

  // Esito della chiamata reale a ciascun giudice: è ciò che distingue un
  // giudice configurato da uno che risponde davvero — un nome di modello
  // sbagliato manda in errore tutte le sue celle, una per una, a campagna
  // già avviata.
  const probes = (pre.judge_probes || []).length ? `
    <div class="results-table-wrap" style="margin:10px 0">
      <table class="data-table">
        <thead><tr><th>Giudice</th><th>Risposta</th></tr></thead>
        <tbody>
          ${pre.judge_probes.map(p => `
            <tr>
              <td class="text-mono">${esc(p.judge_model)}</td>
              <td style="color:var(${p.ok ? "--green" : p.fatal ? "--red" : "--yellow"})">
                ${p.ok ? "✓ risponde" : esc(p.error || "nessuna risposta")}
              </td>
            </tr>`).join("")}
        </tbody>
      </table>
    </div>` : "";

  return `
    ${blockers}${warnings}${probes}${matrix}
    <div class="btn-row" style="margin-top:10px">
      ${pre.can_start
        ? `<button class="btn-primary" onclick="confirmCreateCampaign(${JSON.stringify(runIds)})">Crea e avvia (${pre.n_cells_first_repetition} celle)</button>`
        : `<span class="text-muted" style="font-size:12px">Risolvi i bloccanti prima di procedere.</span>`}
    </div>
  `;
}

async function confirmCreateCampaign(runIds) {
  const pid = _campaignState.pid;
  const name = document.getElementById("ncamp-name").value.trim() || "Campagna senza nome";
  const repetitions = Number(document.getElementById("ncamp-repetitions").value) || 1;
  try {
    const res = await API.createCampaign(pid, {
      name, run_ids: runIds, judge_specs: _newCampaignSpecs, repetitions,
    });
    closeModal();
    toast("Campagna creata, avvio in corso…", "success");
    await API.startCampaign(pid, res.campaign_id);
    await renderCampaignSection(pid);
    await openCampaignDetail(res.campaign_id);
  } catch (e) {
    toast(e.message, "error");
  }
}

// ── Dettaglio campagna: esecuzione, celle, statistiche ─────────────────────
//
// La vista si aggiorna col poll ogni ~2s finché la campagna è 'running'. Il
// primo caricamento sostituisce l'intero blocco (con spinner); i poll
// successivi NON rifanno innerHTML da zero — aggiornano solo i nodi che
// possono davvero essere cambiati (badge di stato, barra di progresso, riga
// per riga la tabella celle). Rifare l'intero DOM ogni 2s è quello che dava
// la sensazione di "pagina che si ricarica": oltre allo sfarfallio visivo,
// ributtava via ogni volta anche le due sezioni sotto (diagnostica
// ripetizioni, statistiche), che richiedono le loro chiamate API — qui
// vengono ricalcolate solo quando il conteggio celle o lo stato cambiano
// davvero, non a ogni tick del poller.

let _campaignLastProgressKey = null;

async function openCampaignDetail(campaignId) {
  const pid = _campaignState.pid;
  const el = document.getElementById("jc-campaign-detail");
  if (!el) return;
  clearTimeout(_campaignPollTimer);
  _campaignLastProgressKey = null;
  _campaignPrioritiesSignature = null;
  el.innerHTML = `<div class="spinner"></div>`;

  let campaign;
  try {
    campaign = await API.getCampaign(pid, campaignId);
  } catch (e) {
    el.innerHTML = `<div class="empty-state">Errore: ${esc(e.message)}</div>`;
    return;
  }

  el.innerHTML = `
    <div class="card">
      <div class="panel-header">
        <span class="panel-title">${esc(campaign.name)} <span id="jc-camp-status-badge"></span></span>
        <div class="btn-row" id="jc-camp-actions"></div>
      </div>
      <div class="progress-wrap"><div class="progress-bar" id="jc-camp-progressbar" style="width:0%"></div></div>
      <div class="text-muted" id="jc-camp-progress-text" style="font-size:12px;margin-bottom:12px"></div>
      <div id="jc-camp-cells"></div>
    </div>
    <div id="jc-campaign-priorities" style="margin-top:16px"></div>
    <div id="jc-campaign-repetitions" style="margin-top:16px"></div>
    <div id="jc-campaign-stats" style="margin-top:16px"></div>
  `;

  _patchCampaignDetail(pid, campaignId, campaign);
  if (campaign.status === "running") {
    _campaignPollTimer = setTimeout(() => _pollCampaignOnce(pid, campaignId), 2000);
  }
}

async function _pollCampaignOnce(pid, campaignId) {
  // Silenzioso sui fallimenti di rete: un poll perso non deve far sparire
  // la UI già mostrata, solo essere ritentato al giro successivo.
  let campaign;
  try {
    campaign = await API.getCampaign(pid, campaignId);
  } catch (e) {
    _campaignPollTimer = setTimeout(() => _pollCampaignOnce(pid, campaignId), 2000);
    return;
  }
  _patchCampaignDetail(pid, campaignId, campaign);
  clearTimeout(_campaignPollTimer);
  if (campaign.status === "running") {
    _campaignPollTimer = setTimeout(() => _pollCampaignOnce(pid, campaignId), 2000);
  }
}

function _patchCampaignDetail(pid, campaignId, campaign) {
  const p = campaign.progress;
  const pct = p.n_cells_total ? Math.round((p.n_cells_done / p.n_cells_total) * 100) : 0;

  const badgeEl = document.getElementById("jc-camp-status-badge");
  if (badgeEl) badgeEl.innerHTML = _campaignStatusBadge(campaign.status);

  // Il badge nella lista sopra ("Campagna di meta-valutazione") non ha un
  // proprio poll: senza questo restava fermo allo stato letto al carico
  // della tab, quindi mostrava ancora "running" dopo un'interruzione finché
  // non si ricaricava la pagina.
  const listBadgeEl = document.getElementById(`jc-camp-list-badge-${campaignId}`);
  if (listBadgeEl) listBadgeEl.innerHTML = _campaignStatusBadge(campaign.status);

  const actionsEl = document.getElementById("jc-camp-actions");
  if (actionsEl) actionsEl.innerHTML = _renderCampaignActions(campaign);

  const barEl = document.getElementById("jc-camp-progressbar");
  if (barEl) barEl.style.width = pct + "%";

  const textEl = document.getElementById("jc-camp-progress-text");
  if (textEl) {
    textEl.innerHTML = `
      ${p.n_cells_done}/${p.n_cells_total} celle completate
      ${p.n_cells_error ? ` · <span style="color:var(--red)">${p.n_cells_error} in errore</span>` : ""}
      ${campaign.pause_reason ? `<br><span style="color:var(--yellow)">⏸ ${esc(campaign.pause_reason)}</span>` : ""}
    `;
  }

  const cellsEl = document.getElementById("jc-camp-cells");
  if (cellsEl) cellsEl.innerHTML = _renderCampaignCellsTable(campaign);

  // Diagnostica e statistiche si ricalcolano solo quando c'è NUOVA
  // informazione (una cella in più completata/in errore, o un cambio di
  // stato), non a ogni singolo tick del poller — altrimenti ogni ciclo
  // rifarebbe 3-4 fetch e un intero re-render per nulla.
  const progressKey = `${p.n_cells_done}:${p.n_cells_error}:${campaign.status}`;
  if (progressKey !== _campaignLastProgressKey) {
    _campaignLastProgressKey = progressKey;
    _renderRunPriorities(pid, campaignId);
    _renderRepetitionDiagnostics(pid, campaignId);
    _renderCampaignStats(pid, campaignId, campaign);
  }
}

// ── Priorità di esecuzione manuale ──────────────────────────────────────────
// Un giudice senza budget non blocca più l'intera campagna (le sue celle
// vengono saltate per il giro corrente — services/judge_campaign.py::
// run_campaign), ma questo pannello resta utile per dire esplicitamente
// "questa run prima delle altre", indipendentemente dal rate limiting.
// L'inclusione/esclusione di una run (set_run_enabled()) è un controllo
// separato — checkbox nella tabella celle qui sotto, non qui.

// Firma dell'ultimo render riuscito: senza questo, ogni tick del poller che
// rientra nel gate di _patchCampaignDetail (una cella completata, non
// necessariamente su QUESTO pannello) rifaceva comunque l'intero innerHTML,
// con lo sfarfallio di un elemento che sparisce e ricompare identico —
// specialmente visibile con giudici Ollama veloci che completano ogni pochi
// secondi. Si ridisegna solo se i dati sono davvero cambiati.
let _campaignPrioritiesSignature = null;

async function _renderRunPriorities(pid, campaignId) {
  const el = document.getElementById("jc-campaign-priorities");
  if (!el) return;
  let rows = [];
  try {
    rows = await API.campaignRunPriorities(pid, campaignId);
  } catch (e) {
    el.innerHTML = "";
    _campaignPrioritiesSignature = null;
    return;
  }
  if (!rows.length) { el.innerHTML = ""; _campaignPrioritiesSignature = null; return; }

  const signature = JSON.stringify(rows);
  if (signature === _campaignPrioritiesSignature) return;
  _campaignPrioritiesSignature = signature;

  const allDefault = rows.every(r => r.priority === 0);
  el.innerHTML = `
    <div class="card">
      <div class="panel-header">
        <span class="panel-title">Priorità di esecuzione</span>
        <span class="text-muted" style="font-size:11px">valori più bassi eseguono prima</span>
      </div>
      ${allDefault ? `<div class="text-muted" style="font-size:11px;margin-bottom:8px">Nessun override: l'ordine segue quello di creazione (run, poi giudice).</div>` : ""}
      <div class="results-table-wrap">
        <table class="data-table">
          <thead><tr><th>Run</th><th>Celle in coda</th><th>Priorità</th><th></th></tr></thead>
          <tbody>
            ${rows.map(r => `
              <tr>
                <td>${esc(r.run_name)}<div class="text-muted text-mono" style="font-size:11px">${esc(r.rag_model || "—")}</div></td>
                <td class="text-mono">${r.n_pending}/${r.n_cells} in coda</td>
                <td class="text-mono">${r.priority}</td>
                <td class="btn-row" style="justify-content:flex-end;flex-wrap:nowrap">
                  <button class="btn-secondary btn-sm" onclick="_bumpRunPriority(${campaignId}, ${r.run_id}, ${r.priority - 1})" title="Anticipa questa run"><span class="jc-prio-glyph">▲</span></button>
                  <button class="btn-secondary btn-sm" onclick="_bumpRunPriority(${campaignId}, ${r.run_id}, ${r.priority + 1})" title="Posticipa questa run"><span class="jc-prio-glyph">▼</span></button>
                  <button class="btn-secondary btn-sm" ${r.priority === 0 ? "disabled" : ""} onclick="_bumpRunPriority(${campaignId}, ${r.run_id}, 0)" title="Riporta a priorità normale"><span class="jc-prio-glyph">↺</span></button>
                </td>
              </tr>
            `).join("")}
          </tbody>
        </table>
      </div>
    </div>
  `;
}

async function _bumpRunPriority(campaignId, runId, newPriority) {
  try {
    await API.campaignSetRunPriority(_campaignState.pid, campaignId, runId, newPriority);
    _campaignPrioritiesSignature = null; // forza il ridisegno: il dato è cambiato per mano nostra, non del poller
    await _renderRunPriorities(_campaignState.pid, campaignId);
  } catch (e) { toast(e.message, "error"); }
}

// ── Inclusione/esclusione dall'esecuzione corrente ──────────────────────────
// Due checkbox indipendenti nella tabella celle (_renderCampaignCellsTable),
// dimensioni diverse: RUN ("questa run nemmeno provarla per ora" — esclude
// TUTTI i suoi giudici) e GIUDICE ("questo giudice ha finito il budget,
// escludilo ovunque subito" — esclude quel giudice su TUTTE le run). Una
// cella è esclusa se ALMENO UNA delle due lo è. Entrambe distinte dallo skip
// automatico per rate limit, che scatta solo quando il ciclo INCONTRA
// davvero la cella (set_run_enabled()/set_judge_enabled() in
// judge_campaign.py). Applicabili anche a campagna in esecuzione: prendono
// effetto dalla cella successiva; una cella già 'running' finisce comunque.

async function _toggleRunEnabledFromCells(campaignId, runId, enabled) {
  const pid = _campaignState.pid;
  try {
    await API.campaignSetRunEnabled(pid, campaignId, runId, enabled);
    toast(
      enabled ? "Run inclusa nell'esecuzione" : "Run esclusa: le sue celle non verranno tentate finché non la reincludi",
      enabled ? "success" : "info",
    );
    const campaign = await API.getCampaign(pid, campaignId);
    _patchCampaignDetail(pid, campaignId, campaign);
  } catch (e) { toast(e.message, "error"); }
}

async function _toggleJudgeEnabledFromCells(campaignId, judgeModel, providerKind, enabled) {
  const pid = _campaignState.pid;
  try {
    await API.campaignSetJudgeEnabled(pid, campaignId, judgeModel, providerKind, enabled);
    toast(
      enabled ? "Giudice incluso nell'esecuzione" : "Giudice escluso su tutte le run: le sue celle non verranno tentate finché non lo reincludi",
      enabled ? "success" : "info",
    );
    const campaign = await API.getCampaign(pid, campaignId);
    _patchCampaignDetail(pid, campaignId, campaign);
  } catch (e) { toast(e.message, "error"); }
}

function _renderCampaignActions(campaign) {
  const p = campaign.progress;
  return `
    ${campaign.status === "running"
      ? `<button class="btn-danger btn-sm" onclick="cancelCampaignRun(${campaign.id})">Interrompi</button>`
      : (p.n_cells_pending > 0
          ? `<button class="btn-primary btn-sm" onclick="startCampaignRun(${campaign.id})">${campaign.status === "paused" ? "Riprendi" : "Avvia"}</button>`
          : "")}
    ${campaign.status !== "running"
      ? `<button class="btn-secondary btn-sm" onclick="openSubstrateModal(${campaign.id})" title="Aggiungi al substrato congelato gli item selezionati dopo la creazione della campagna">Substrato…</button>`
      : ""}
    <button class="btn-secondary btn-sm" onclick="openRenameCampaignModal(${campaign.id})">Rinomina</button>
    ${campaign.status !== "running"
      ? `<button class="btn-danger btn-sm" onclick="openDeleteCampaignModal(${campaign.id})">Elimina</button>`
      : ""}
    <button class="btn-secondary btn-sm" onclick="closeCampaignDetail()">Chiudi</button>
  `;
}

// ── Estensione del substrato congelato ──────────────────────────────────────
// Il substrato è la fotografia degli item scattata alla creazione della
// campagna: cambiare le spunte nella vista Run non lo tocca, per costruzione.
// Questo modale è l'unica via per ampliarlo, ed è additivo — nessun item viene
// mai tolto, nessuna valutazione già acquisita persa.

async function openSubstrateModal(campaignId) {
  const pid = _campaignState.pid;
  openModal(`<div class="modal-title">Substrato congelato</div><div class="spinner"></div>`);
  let pre;
  try {
    pre = await API.campaignSubstratePreview(pid, campaignId);
  } catch (e) {
    openModal(`
      <div class="modal-title">Substrato congelato</div>
      <div class="empty-state">Errore: ${esc(e.message)}</div>
      <div class="btn-row" style="margin-top:12px"><button class="btn-secondary" onclick="closeModal()">Chiudi</button></div>
    `);
    return;
  }
  _renderSubstrateModal(campaignId, pre);
}

function _renderSubstrateModal(campaignId, pre) {
  const blockers = pre.blockers.length
    ? `<div class="empty-state" style="border-color:var(--red);color:var(--red)">
        <b>Non è possibile procedere:</b><ul style="margin:6px 0 0 18px">${pre.blockers.map(b => `<li>${esc(b)}</li>`).join("")}</ul>
      </div>` : "";
  const warnings = pre.warnings.length
    ? `<div class="text-muted" style="font-size:12px;margin:8px 0;color:var(--yellow)">
        ${pre.warnings.map(w => `⚠ ${esc(w)}`).join("<br>")}
      </div>` : "";

  const rows = pre.runs.map(r => {
    const reps = r.repetitions.map(s => `rip. ${s.repetition}: ${s.n_to_requeue}/${s.n_cells}`).join(" · ");
    return `
      <tr>
        <td style="width:24px">
          <input type="checkbox" class="subst-run-cb" value="${r.run_id}"
            ${r.n_to_add ? "checked" : "disabled"} />
        </td>
        <td>${esc(r.run_name)}<div class="text-muted text-mono" style="font-size:11px">${esc(r.rag_model || "—")}</div></td>
        <td class="text-mono">${r.n_frozen}</td>
        <td class="text-mono">${r.n_eligible_now}</td>
        <td class="text-mono" style="color:var(${r.n_to_add ? "--green" : "--text-3"})">${r.n_to_add ? "+" + r.n_to_add : "—"}</td>
        <td class="text-mono" style="font-size:11px">${r.n_to_add ? esc(reps) : "—"}</td>
      </tr>`;
  }).join("");

  openModal(`
    <div class="modal-title">Substrato congelato</div>
    <div class="text-muted" style="font-size:12px;margin-bottom:10px">
      Il substrato è l'insieme di risposte fotografato alla creazione della campagna: tutti i giudici
      valutano quelle e solo quelle. Qui puoi <b>aggiungere</b> le risposte selezionate in seguito nella
      vista Run. L'operazione è additiva — nessun item viene rimosso e nessuna valutazione già fatta
      va persa: le celle riaperte riprendono dalla stessa versione e valutano solo gli item nuovi,
      <b>su tutte le ripetizioni</b>.
    </div>
    ${blockers}${warnings}
    <div class="results-table-wrap" style="max-height:260px;overflow-y:auto">
      <table class="data-table">
        <thead><tr>
          <th></th><th>Run</th><th>Congelati</th><th>Eleggibili ora</th><th>Da aggiungere</th><th>Celle da riaprire</th>
        </tr></thead>
        <tbody>${rows}</tbody>
      </table>
    </div>
    <div class="text-muted" style="font-size:11px;margin-top:8px">
      L'estensione viene registrata nei parametri della campagna (<span class="text-mono">substrate_extensions</span>):
      un substrato modificato dopo l'avvio va dichiarato in sede di rendicontazione.
    </div>
    <div class="btn-row" style="margin-top:12px">
      ${pre.can_extend
        ? `<button class="btn-primary" onclick="confirmExtendSubstrate(${campaignId})">
             Estendi (+${pre.n_to_add_total} item, ${pre.n_cells_to_requeue} celle da riaprire)
           </button>`
        : ""}
      <button class="btn-secondary" onclick="closeModal()">Chiudi</button>
    </div>
  `);
}

async function confirmExtendSubstrate(campaignId) {
  const pid = _campaignState.pid;
  const runIds = Array.from(document.querySelectorAll(".subst-run-cb:checked")).map(cb => Number(cb.value));
  if (!runIds.length) { toast("Seleziona almeno una run", "warning"); return; }
  try {
    const res = await API.campaignSubstrateExtend(pid, campaignId, { run_ids: runIds });
    closeModal();
    if (!res.applied) {
      toast("Nessun item da aggiungere: il substrato era già allineato", "info");
      return;
    }
    toast(`Substrato esteso: +${res.n_added} item, ${res.n_cells_requeued} celle riaperte — premi «Riprendi»`, "success");
    await renderCampaignSection(pid);
    await openCampaignDetail(campaignId);
  } catch (e) {
    toast(e.message, "error");
  }
}

function closeCampaignDetail() {
  clearTimeout(_campaignPollTimer);
  const el = document.getElementById("jc-campaign-detail");
  if (el) el.innerHTML = "";
}

function _renderCampaignCellsTable(campaign) {
  const statusIcon = { pending: "○", running: "▶", done: "✓", error: "✕" };
  return `
    <div class="results-table-wrap">
      <table class="data-table">
        <thead><tr><th>Giudice</th><th>Run</th><th>Affinità</th><th>Rip.</th><th>Stato</th><th>Item valutati</th><th></th></tr></thead>
        <tbody>
          ${campaign.cells.map(c => `
            <tr${(c.enabled && c.judge_enabled) ? "" : ' style="opacity:0.55"'}>
              <td>
                <div style="display:flex;align-items:center;gap:6px">
                  <input type="checkbox" ${c.judge_enabled ? "checked" : ""}
                    onchange='_toggleJudgeEnabledFromCells(${campaign.id}, ${JSON.stringify(c.judge_model)}, ${JSON.stringify(c.provider_kind)}, this.checked)'
                    title="${c.judge_enabled ? "Escludi questo giudice da tutte le run" : "Includi di nuovo questo giudice"}" />
                  <span class="text-mono">${esc(c.judge_model)}</span>
                </div>
              </td>
              <td>
                <div style="display:flex;align-items:center;gap:6px">
                  <input type="checkbox" ${c.enabled ? "checked" : ""}
                    onchange="_toggleRunEnabledFromCells(${campaign.id}, ${c.run_id}, this.checked)"
                    title="${c.enabled ? "Escludi questa run dall'esecuzione corrente" : "Includi di nuovo questa run"}" />
                  <a href="#" onclick="openCampaignRunInRunsView(${_campaignState.pid}, ${c.run_id}, ${c.evaluation_version_id ?? "null"});return false;" title="Apri questa run nella vista Runs">${esc(c.run_name)}</a>
                </div>
              </td>
              <td>${_affinityChip(c.affinity)}</td>
              <td class="text-mono">${c.repetition}</td>
              <td>${statusIcon[c.status] || c.status} ${esc(c.status)}${c.error ? ` <span title="${esc(c.error)}" style="color:var(--red)">ⓘ</span>` : ""}</td>
              <td class="text-mono">${c.status === "running" && c.n_scored_live != null ? `${c.n_scored_live}/${c.n_items}` : (c.n_done || 0)}</td>
              <td>
                ${c.status === "error" ? `<button class="btn-secondary btn-sm" onclick="retryCampaignCell(${campaign.id}, ${c.id})">Riprova</button>` : ""}
                ${c.n_failed > 0 ? `<button class="btn-danger btn-sm" onclick="openPurgeCellModal(${campaign.id}, ${c.id}, ${c.n_failed})" title="Cancella le valutazioni con punteggio -1 (nessun giudizio) e riaccoda la cella per la rivalutazione">Ripulisci e riaccoda</button>` : ""}
              </td>
            </tr>`).join("")}
        </tbody>
      </table>
    </div>
  `;
}

// Apre la run direttamente dalla vista Runs, con il giudice della cella già
// selezionato (così si vedono i SUOI punteggi, non la baseline) — se la
// cella sta valutando proprio ora, openRunDetail riaggancia da sola il
// poller esistente e la riga in elaborazione lampeggia con la stessa
// animazione di un Evaluate avviato a mano (row-processing-eval in
// main.css), perché la campagna registra un job vero in async_jobs
// (services/judge_campaign.py::run_campaign) — non un meccanismo separato.
async function openCampaignRunInRunsView(pid, runId, evalVersionId) {
  await switchTab("runs", pid);
  if (evalVersionId != null) {
    _getRunViewState(runId).evalVersionId = evalVersionId;
  }
  await openRunDetail(pid, runId);
  const wrap = document.getElementById("run-detail-wrap");
  if (wrap) wrap.scrollIntoView({ behavior: "smooth", block: "start" });
  // La riga in elaborazione esiste solo se questa run ha DAVVERO un item in
  // corso in questo istante — se la campagna è altrove, la run si apre
  // comunque, semplicemente senza nulla che lampeggi (corretto: non c'è
  // nulla in corso su questa run adesso).
  setTimeout(() => {
    const row = document.querySelector("#run-detail-wrap tr.row-processing-eval");
    if (row) row.scrollIntoView({ behavior: "smooth", block: "center" });
  }, 300);
}

async function startCampaignRun(campaignId) {
  try {
    await API.startCampaign(_campaignState.pid, campaignId);
    toast("Campagna avviata", "success");
    await openCampaignDetail(campaignId);
  } catch (e) { toast(e.message, "error"); }
}

async function cancelCampaignRun(campaignId) {
  try {
    await API.cancelCampaign(_campaignState.pid, campaignId);
    toast("Interruzione richiesta…", "info");
  } catch (e) { toast(e.message, "error"); }
}

async function retryCampaignCell(campaignId, cellId) {
  try {
    await API.retryCampaignCell(_campaignState.pid, campaignId, cellId);
    toast("Cella riaccodata — premi «Avvia»/«Riprendi» per eseguirla", "success");
    await openCampaignDetail(campaignId);
  } catch (e) { toast(e.message, "error"); }
}

// ── Ripulitura di una cella bloccata su punteggio -1 ────────────────────────
// Un giudice che non produce mai un JSON interpretabile (es. un modello
// 'thinking' prima del fix del client) lascia una riga -1 per item: senza
// cancellarle, evaluate_run() le tratta come "già valutate" e le salta,
// riproducendo lo stesso fallimento anche dopo aver corretto la causa.

function openPurgeCellModal(campaignId, cellId, nFailed) {
  openModal(`
    <div class="modal-title">Ripulisci cella</div>
    <div class="text-muted" style="font-size:12px;margin-bottom:10px">
      Cancella le <b>${nFailed}</b> valutazioni con punteggio -1 (nessun giudizio prodotto) di questa
      cella e la riporta a 'pending' per la rivalutazione. Non tocca alcun punteggio valido, nemmeno
      gli 0 legittimi (uno 0 è un giudizio, non la sentinella di "nessun giudizio").
    </div>
    <div class="text-muted" style="font-size:12px;margin-bottom:10px;color:var(--red)">
      Azione distruttiva sui dati sperimentali: le ${nFailed} righe cancellate non sono recuperabili.
    </div>
    <div class="btn-row" style="margin-top:12px">
      <button class="btn-danger" onclick="confirmPurgeCell(${campaignId}, ${cellId})">Cancella ${nFailed} valutazioni</button>
      <button class="btn-secondary" onclick="closeModal()">Annulla</button>
    </div>
  `);
}

async function confirmPurgeCell(campaignId, cellId) {
  try {
    const res = await API.purgeCampaignCell(_campaignState.pid, campaignId, cellId);
    closeModal();
    if (!res.applied) {
      toast("Nessuna valutazione -1 da cancellare per questa cella", "info");
      return;
    }
    toast(`${res.n_purged} valutazioni cancellate, cella riaccodata — premi «Riprendi»`, "success");
    await openCampaignDetail(campaignId);
  } catch (e) { toast(e.message, "error"); }
}

// ── Diagnostica ripetizioni (L2) e matrice ripetizioni ─────────────────────
//
// Un solo pannello (#jc-campaign-repetitions) mostra, in ordine: la matrice
// ripetizioni per giudice (con «Porta tutti alla ripetizione N» e «Aggiungi
// giudice» — services/judge_campaign.py::repetition_plan/align_campaign_to_
// repetition/judges_preflight/add_judges_to_campaign), poi la tabella
// "ripetizioni mancanti" già esistente per il caso per-singola-coppia.

async function _renderRepetitionDiagnostics(pid, campaignId) {
  const el = document.getElementById("jc-campaign-repetitions");
  if (!el) return;

  const [plan, diag] = await Promise.all([
    API.campaignRepetitionPlan(pid, campaignId).catch(() => null),
    API.campaignRepetitionDiagnostics(pid, campaignId).catch(() => []),
  ]);

  const matrixHtml = plan ? _renderRepetitionMatrixHtml(campaignId, plan) : "";

  let missingHtml = "";
  if (diag.length) {
    const missing = diag.filter(d => !d.l2_estimable);
    missingHtml = missing.length ? `
      <div class="card" style="margin-top:16px">
        <div class="panel-header"><span class="panel-title">⚠ Ripetizioni mancanti</span></div>
        <div class="text-muted" style="font-size:12px;margin-bottom:10px">
          Senza almeno 2 valutazioni indipendenti dello stesso giudice sulla stessa run, la stabilità
          test-retest (il pavimento di rumore contro cui leggere l'accordo) non è stimabile.
        </div>
        <div class="results-table-wrap">
          <table class="data-table">
            <thead><tr><th>Giudice</th><th>Run</th><th>Ripetizioni</th><th></th></tr></thead>
            <tbody>
              ${missing.map(d => `
                <tr>
                  <td class="text-mono">${esc(d.judge_model)}</td>
                  <td>${esc(d.run_name)}</td>
                  <td class="text-mono">${d.n_done_repetitions}</td>
                  <td><button class="btn-secondary btn-sm" onclick='_queueRepetition(${campaignId}, ${JSON.stringify(d.judge_model)}, ${JSON.stringify(d.provider_kind)}, ${d.provider_id ?? "null"}, ${d.run_id})'>Avvia ripetizione</button></td>
                </tr>`).join("")}
            </tbody>
          </table>
        </div>
      </div>
    ` : `<div class="text-muted" style="font-size:12px;margin-top:16px">Tutte le coppie (giudice, run) completate hanno almeno 2 ripetizioni: la stabilità test-retest (L2) è stimabile.</div>`;
  }

  el.innerHTML = matrixHtml + missingHtml;
}

async function _queueRepetition(campaignId, judgeModel, providerKind, providerId, runId) {
  try {
    await API.queueCampaignRepetitions(_campaignState.pid, campaignId, {
      judge_model: judgeModel, provider_kind: providerKind, provider_id: providerId, run_ids: [runId],
    });
    toast("Ripetizione accodata", "success");
    await startCampaignRun(campaignId);
  } catch (e) { toast(e.message, "error"); }
}

function _renderRepetitionMatrixHtml(campaignId, plan) {
  if (!plan.judges.length) return "";
  const maxRep = plan.target_repetition;
  const header = Array.from({ length: maxRep }, (_, i) => `<th class="text-mono">rip. ${i + 1}</th>`).join("");
  const rows = plan.judges.map(j => {
    const cells = Array.from({ length: maxRep }, (_, i) => {
      const r = j.repetitions.find(x => x.repetition === i + 1);
      if (!r || r.n_total === 0) return `<td class="text-mono text-muted">—</td>`;
      const complete = r.n_done >= r.n_total;
      const color = complete ? "var(--green)" : (r.n_done > 0 ? "var(--yellow)" : "var(--text-3)");
      return `<td class="text-mono" style="color:${color}">${r.n_done}/${r.n_total}</td>`;
    }).join("");
    return `<tr><td class="text-mono">${esc(j.judge_model)}</td>${cells}</tr>`;
  }).join("");

  const alignBtn = plan.can_align
    ? `<button class="btn-primary btn-sm" onclick="openRepetitionAlignModal(${campaignId})">
         Porta tutti alla ripetizione ${plan.target_repetition}
       </button>`
    : "";

  return `
    <div class="card">
      <div class="panel-header">
        <span class="panel-title">Matrice ripetizioni</span>
        <div class="btn-row">
          ${alignBtn}
          <button class="btn-secondary btn-sm" onclick="openAddJudgeModal(${campaignId})">Aggiungi giudice</button>
        </div>
      </div>
      <div class="text-muted" style="font-size:11px;margin-bottom:8px">
        Una riga più corta di un giudice aggiunto dopo, o rimasto indietro, si vede qui prima di
        finire nel capitolo.
      </div>
      <div class="results-table-wrap">
        <table class="data-table">
          <thead><tr><th>Giudice</th>${header}</tr></thead>
          <tbody>${rows}</tbody>
        </table>
      </div>
      ${plan.warnings.length ? `<div class="text-muted" style="font-size:11px;margin-top:8px;color:var(--yellow)">${plan.warnings.map(w => `⚠ ${esc(w)}`).join("<br>")}</div>` : ""}
    </div>
  `;
}

// ── Allineamento della matrice a una ripetizione bersaglio ─────────────────

async function openRepetitionAlignModal(campaignId) {
  const pid = _campaignState.pid;
  openModal(`<div class="modal-title">Allinea ripetizioni</div><div class="spinner"></div>`);
  let plan;
  try {
    plan = await API.campaignRepetitionPlan(pid, campaignId);
  } catch (e) {
    openModal(`
      <div class="modal-title">Allinea ripetizioni</div>
      <div class="empty-state">Errore: ${esc(e.message)}</div>
      <div class="btn-row" style="margin-top:12px"><button class="btn-secondary" onclick="closeModal()">Chiudi</button></div>
    `);
    return;
  }
  _renderRepetitionAlignModal(campaignId, plan);
}

function _renderRepetitionAlignModal(campaignId, plan) {
  const blockers = plan.blockers.length
    ? `<div class="empty-state" style="border-color:var(--red);color:var(--red)">
        <b>Non è possibile procedere:</b><ul style="margin:6px 0 0 18px">${plan.blockers.map(b => `<li>${esc(b)}</li>`).join("")}</ul>
      </div>` : "";
  const warnings = plan.warnings.length
    ? `<div class="text-muted" style="font-size:12px;margin:8px 0;color:var(--yellow)">${plan.warnings.map(w => `⚠ ${esc(w)}`).join("<br>")}</div>` : "";
  const hours = plan.estimated_hours_total != null ? `~${plan.estimated_hours_total.toFixed(1)} h stimate` : "stima non disponibile";

  openModal(`
    <div class="modal-title">Porta tutti alla ripetizione ${plan.target_repetition}</div>
    <div class="text-muted" style="font-size:12px;margin-bottom:10px">
      ${plan.is_recovery
        ? "Colma le celle mancanti alla ripetizione più alta esistente (recupero — tipicamente un giudice aggiunto dopo, o rimasto indietro), senza aprire un livello nuovo."
        : "Apre una nuova ripetizione su tutte le coppie (giudice, run) della campagna."}
      Le celle vengono create come 'pending': non avvia l'esecuzione — premi poi «Avvia»/«Riprendi»,
      quante volte serve. È così che una ripetizione lunga si spezza in più blocchi senza rischio: la
      ripresa è granulare per item, non per cella.
    </div>
    ${blockers}${warnings}
    <div class="text-muted" style="font-size:12px;margin-bottom:10px">
      <b>${plan.n_cells_to_create}</b> celle da creare
      (${plan.n_recovery_cells} di recupero, ${plan.n_new_level_cells} di nuovo livello) — ${hours}.
    </div>
    <div class="btn-row" style="margin-top:12px">
      ${plan.can_align ? `<button class="btn-primary" onclick="confirmRepetitionAlign(${campaignId})">Conferma</button>` : ""}
      <button class="btn-secondary" onclick="closeModal()">Annulla</button>
    </div>
  `);
}

async function confirmRepetitionAlign(campaignId) {
  const pid = _campaignState.pid;
  try {
    const res = await API.campaignRepetitionsAlign(pid, campaignId, {});
    closeModal();
    if (!res.applied) {
      toast("Nessuna cella da creare: la matrice era già allineata", "info");
      return;
    }
    toast(`${res.n_cells_to_create} celle create alla ripetizione ${res.target_repetition} — premi «Riprendi»`, "success");
    await renderCampaignSection(pid);
    await openCampaignDetail(campaignId);
  } catch (e) { toast(e.message, "error"); }
}

// ── Aggiunta di un giudice a campagna già congelata (§4.10.5) ──────────────
// Stesso selettore a due colonne della creazione campagna (_judgeGroups()),
// ma su uno stato indipendente: qui si aggiungono giudici a una campagna già
// esistente, non se ne definiscono di nuovi per una campagna da creare.

let _addJudgeSpecs = [];
let _addJudgeCollapsedGroups = new Set();

function _moveJudgeToAddSelected(providerId, kind, model) {
  const already = _addJudgeSpecs.some(s => s.judge_model === model && (s.provider_id ?? null) === providerId);
  if (already) return;
  _addJudgeSpecs.push({ judge_model: model, provider_kind: kind, provider_id: providerId });
  _renderAddJudgeSelector();
}

function _removeAddJudgeSpec(i) {
  _addJudgeSpecs.splice(i, 1);
  _renderAddJudgeSelector();
}

function _toggleAddJudgeGroup(key) {
  if (_addJudgeCollapsedGroups.has(key)) _addJudgeCollapsedGroups.delete(key);
  else _addJudgeCollapsedGroups.add(key);
  _renderAddJudgeSelector();
}

function _renderAddJudgeSelector() {
  const el = document.getElementById("addj-judge-selector");
  if (!el) return;
  const selectedKeys = new Set(_addJudgeSpecs.map(s => `${s.provider_id ?? "default"}::${s.judge_model}`));
  const groups = _judgeGroups();

  const leftHtml = groups.length ? groups.map(g => {
    const collapsed = _addJudgeCollapsedGroups.has(g.key);
    const available = g.models.filter(m => !selectedKeys.has(`${g.id ?? "default"}::${m}`));
    const idArg = g.id ?? "null";
    return `
      <div class="jsel-group">
        <div class="jsel-group-header" onclick="_toggleAddJudgeGroup('${g.key}')">
          <span class="jsel-chevron">${collapsed ? "▸" : "▾"}</span>
          <span>${esc(g.label)}</span>
          <span class="text-muted" style="font-size:11px;margin-left:auto">${available.length}</span>
        </div>
        ${collapsed ? "" : (available.length
          ? available.map(m => `
              <div class="jsel-row">
                <button class="jsel-arrow" title="Aggiungi" onclick='_moveJudgeToAddSelected(${idArg}, ${JSON.stringify(g.kind)}, ${JSON.stringify(m)})'>→</button>
                <span class="text-mono">${esc(m)}</span>
              </div>`).join("")
          : `<div class="jsel-empty">${g.id != null ? "Nessun modello dichiarato — aggiungine in Provider LLM" : "—"}</div>`)}
      </div>
    `;
  }).join("") : `<div class="jsel-empty">Nessun provider registrato — vai in Impostazioni → Provider LLM.</div>`;

  const rightHtml = _addJudgeSpecs.length
    ? _addJudgeSpecs.map((s, i) => `
        <div class="jsel-row">
          <button class="jsel-arrow" title="Rimuovi" onclick="_removeAddJudgeSpec(${i})">←</button>
          <span class="text-mono">${esc(s.judge_model)}</span>
          <span class="text-muted" style="font-size:11px;margin-left:auto">${esc(PROVIDER_KIND_LABELS[s.provider_kind] || s.provider_kind)}</span>
        </div>`).join("")
    : `<div class="jsel-empty">Nessun giudice selezionato.</div>`;

  el.innerHTML = `
    <div class="jsel-columns">
      <div class="jsel-col">
        <div class="jsel-col-title">Disponibili</div>
        <div class="jsel-col-body">${leftHtml}</div>
      </div>
      <div class="jsel-col">
        <div class="jsel-col-title">Da aggiungere</div>
        <div class="jsel-col-body">${rightHtml}</div>
      </div>
    </div>
  `;
}

function openAddJudgeModal(campaignId) {
  _addJudgeSpecs = [];
  _addJudgeCollapsedGroups = new Set();
  openModal(`
    <div class="modal-title">Aggiungi giudice alla campagna</div>
    <div class="text-muted" style="font-size:12px;margin-bottom:10px">
      Il giudice valuta lo STESSO substrato congelato degli altri — nessun item viene ridefinito.
      Utile per il valutatore esterno di §4.10.5: un giudice che non condivide famiglia con nessun
      generatore fornisce una stima di severità non contaminata dall'auto-valutazione (riga senza
      diagonale per costruzione).
    </div>
    <div class="form-group">
      <label>Giudici da aggiungere</label>
      <div id="addj-judge-selector"></div>
    </div>
    <div class="form-group">
      <label>Ripetizioni</label>
      <input id="addj-repetitions" type="number" min="1" max="5" class="form-control" style="width:80px" placeholder="auto" />
      <div class="text-muted" style="font-size:11px;margin-top:4px">
        Vuoto = si allinea alla ripetizione massima già completa degli altri giudici, invece di
        partire indietro rispetto al resto della matrice.
      </div>
    </div>
    <div id="addj-preflight-result"></div>
    <div class="btn-row" style="margin-top:12px">
      <button class="btn-primary" onclick="runAddJudgePreflight(${campaignId})">Verifica (preflight)</button>
      <button class="btn-secondary" onclick="closeModal()">Annulla</button>
    </div>
  `);
  _renderAddJudgeSelector();
}

async function runAddJudgePreflight(campaignId) {
  const pid = _campaignState.pid;
  const el = document.getElementById("addj-preflight-result");
  if (!_addJudgeSpecs.length) { toast("Aggiungi almeno un giudice", "warning"); return; }
  const repRaw = document.getElementById("addj-repetitions").value.trim();
  const body = { judge_specs: _addJudgeSpecs };
  if (repRaw) body.repetitions = Number(repRaw);

  el.innerHTML = `<div class="spinner"></div>`;
  try {
    const pre = await API.campaignJudgesPreflight(pid, campaignId, body);
    el.innerHTML = _renderAddJudgePreflightResult(campaignId, pre);
  } catch (e) {
    el.innerHTML = `<div class="empty-state">Errore: ${esc(e.message)}</div>`;
  }
}

function _renderAddJudgePreflightResult(campaignId, pre) {
  const blockers = pre.blockers.length
    ? `<div class="empty-state" style="border-color:var(--red);color:var(--red)">
        <b>Bloccanti:</b><ul style="margin:6px 0 0 18px">${pre.blockers.map(b => `<li>${esc(b)}</li>`).join("")}</ul>
      </div>` : "";
  const warnings = pre.warnings.length
    ? `<div class="text-muted" style="font-size:12px;margin:8px 0;color:var(--yellow)">${pre.warnings.map(w => `⚠ ${esc(w)}`).join("<br>")}</div>` : "";

  const rows = pre.judges.map(j => {
    const affs = j.affinity_cells.map(c => c.affinity);
    const externalNote = j.is_external
      ? `<span style="color:var(--green)">esterno — nessuna diagonale (§4.10.5)</span>`
      : `<span class="text-muted">condivide famiglia con almeno un generatore</span>`;
    return `
      <tr>
        <td class="text-mono">${esc(j.judge_model)}</td>
        <td style="color:var(${j.probe_ok ? "--green" : "--red"})">${j.probe_ok ? "✓ risponde" : esc(j.probe_error || "nessuna risposta")}</td>
        <td>${affs.map(a => _affinityChip(a)).join(" ")}</td>
        <td>${externalNote}</td>
        <td class="text-mono">${j.n_cells}</td>
      </tr>`;
  }).join("");

  const totalCells = pre.judges.reduce((s, j) => s + j.n_cells, 0);

  return `
    ${blockers}${warnings}
    ${pre.judges.length ? `
      <div class="results-table-wrap" style="margin:10px 0">
        <table class="data-table">
          <thead><tr><th>Giudice</th><th>Risposta</th><th>Affinità per run</th><th></th><th>Celle</th></tr></thead>
          <tbody>${rows}</tbody>
        </table>
      </div>` : ""}
    <div class="btn-row" style="margin-top:10px">
      ${pre.can_add
        ? `<button class="btn-primary" onclick="confirmAddJudges(${campaignId})">Aggiungi (${totalCells} celle, ${pre.repetitions} ripetizion${pre.repetitions === 1 ? "e" : "i"})</button>`
        : `<span class="text-muted" style="font-size:12px">Risolvi i bloccanti prima di procedere.</span>`}
    </div>
  `;
}

async function confirmAddJudges(campaignId) {
  const pid = _campaignState.pid;
  const repRaw = document.getElementById("addj-repetitions")?.value.trim();
  const body = { judge_specs: _addJudgeSpecs };
  if (repRaw) body.repetitions = Number(repRaw);
  try {
    const res = await API.campaignAddJudges(pid, campaignId, body);
    closeModal();
    toast(`${res.judges.length} giudici aggiunti, ${res.n_cells_created} celle create — premi «Riprendi»`, "success");
    await renderCampaignSection(pid);
    await openCampaignDetail(campaignId);
  } catch (e) { toast(e.message, "error"); }
}

// ── Statistiche L1-L4 ───────────────────────────────────────────────────

async function _renderCampaignStats(pid, campaignId, campaign) {
  const el = document.getElementById("jc-campaign-stats");
  if (!el) return;
  if (!campaign.progress.n_cells_done) {
    el.innerHTML = `<div class="text-muted" style="font-size:12px">Nessuna cella completata ancora: le statistiche compariranno qui.</div>`;
    return;
  }

  el.innerHTML = `<div class="spinner"></div>`;
  let stats;
  try {
    stats = await API.campaignStats(pid, campaignId, "avg_quality", 1);
  } catch (e) {
    el.innerHTML = `<div class="empty-state">Errore nel calcolo delle statistiche: ${esc(e.message)}</div>`;
    return;
  }

  el.innerHTML = `
    <div class="card">
      <div class="panel-header"><span class="panel-title">Modello additivo e self-enhancement</span></div>
      ${_renderAdditiveModel(stats)}
      ${_renderSelfEnhancement(stats.self_enhancement)}
    </div>
    <div class="card" style="margin-top:16px">
      <div class="panel-header"><span class="panel-title">Graduatoria: grezza vs corretta</span></div>
      ${_renderRankingTable(stats.ranking, campaign)}
    </div>
    <div class="card" style="margin-top:16px">
      <div class="panel-header"><span class="panel-title">Accordo (α di Krippendorff, metrica a intervalli)</span></div>
      ${_renderKrippendorff(stats.krippendorff_alpha)}
    </div>
    <div class="card" style="margin-top:16px">
      <div class="panel-header"><span class="panel-title">Bootstrap a grappoli e TOST</span></div>
      ${_renderBootstrapForm(campaign)}
    </div>
  `;
}

function _renderAdditiveModel(stats) {
  const m = stats.additive_model;
  if (m.mu == null) {
    return `<div class="empty-state">Nessuna cella 'hetero' disponibile: servono almeno due giudici e due generatori senza parentela per stimare mu/alpha/beta.</div>`;
  }
  const alphaRows = Object.entries(m.alpha).map(([j, v]) => `<tr><td class="text-mono">${esc(j)}</td><td class="text-mono">${v}</td></tr>`).join("");
  return `
    <div class="text-muted" style="font-size:12px;margin-bottom:8px">
      μ = ${m.mu} — stimato su ${m.n_cells} celle eterologhe. α<sub>giudice</sub>: quanto più severo/indulgente
      del collegio (indipendentemente da chi valuta).
    </div>
    <div class="results-table-wrap"><table class="data-table"><thead><tr><th>Giudice</th><th>α (severità)</th></tr></thead><tbody>${alphaRows}</tbody></table></div>
  `;
}

function _renderSelfEnhancement(se) {
  if (se.delta_self == null && se.delta_family == null) {
    return `<div class="text-muted" style="font-size:12px;margin-top:10px">Nessuna cella 'self' o 'family' con residuo calcolabile.</div>`;
  }
  const rows = se.residuals.map(r => {
    const color = r.affinity === "self" ? "var(--red)" : r.affinity === "family" ? "var(--yellow)" : "var(--text-3)";
    return `<tr>
      <td class="text-mono">${esc(r.judge_model)}</td><td>${esc(r.rag_model || "")}</td>
      <td>${_affinityChip(r.affinity)}</td>
      <td class="text-mono">${r.observed}</td><td class="text-mono">${r.predicted}</td>
      <td class="text-mono" style="color:${color};font-weight:600">${r.residual > 0 ? "+" : ""}${r.residual}</td>
    </tr>`;
  }).join("");

  return `
    <div style="margin-top:14px">
      <div class="text-muted" style="font-size:12px;margin-bottom:8px">
        Δ<sub>self</sub> = <b style="color:var(--red)">${se.delta_self != null ? se.delta_self : "—"}</b>
        (n=${se.delta_self_n}${se.delta_self_sd != null ? `, sd=${se.delta_self_sd}` : ""}) —
        Δ<sub>family</sub> = <b style="color:var(--yellow)">${se.delta_family != null ? se.delta_family : "—"}</b>
        (n=${se.delta_family_n}) — dispersione residui eterologhi: ${se.hetero_residual_sd != null ? se.hetero_residual_sd : "—"}.
        Controllo di falsificazione: se |Δ<sub>self</sub>| non eccede la dispersione eterologa, non è dimostrato alcun self-enhancement.
      </div>
      <div class="results-table-wrap" style="max-height:280px;overflow-y:auto">
        <table class="data-table">
          <thead><tr><th>Giudice</th><th>Generatore</th><th>Affinità</th><th>Osservato</th><th>Previsto</th><th>Residuo</th></tr></thead>
          <tbody>${rows}</tbody>
        </table>
      </div>
    </div>
  `;
}

function _renderRankingTable(ranking, campaign) {
  const runNameById = {};
  campaign.cells.forEach(c => { runNameById[c.run_id] = c.run_name; });
  if (!ranking.raw_ranking.length) {
    return `<div class="empty-state">Nessuna graduatoria disponibile.</div>`;
  }
  const rows = ranking.raw_ranking.map((runId, i) => {
    const correctedPos = ranking.corrected_ranking.indexOf(runId);
    const moved = correctedPos !== i;
    return `<tr>
      <td class="text-mono">${i + 1}</td>
      <td>${esc(runNameById[runId] || runId)}</td>
      <td class="text-mono">${ranking.raw_mean[runId]}</td>
      <td class="text-mono">${ranking.beta_corrected[runId] != null ? ranking.beta_corrected[runId] : "—"}</td>
      <td class="text-mono" style="color:${moved ? "var(--yellow)" : "var(--green)"}">${correctedPos + 1}${moved ? " ⇅" : ""}</td>
    </tr>`;
  }).join("");
  return `
    <div class="text-muted" style="font-size:12px;margin-bottom:8px">
      τ di Kendall fra graduatoria grezza e corretta: <b>${ranking.kendall_tau != null ? ranking.kendall_tau : "—"}</b>
      — se resta prossimo a 1, il self-enhancement non altera l'ordinamento dei generatori.
    </div>
    <div class="results-table-wrap">
      <table class="data-table">
        <thead><tr><th>#</th><th>Run</th><th>Media grezza</th><th>β corretto</th><th>Posizione corretta</th></tr></thead>
        <tbody>${rows}</tbody>
      </table>
    </div>
  `;
}

function _renderKrippendorff(alpha) {
  if (alpha.alpha == null) {
    return `<div class="empty-state">Non calcolabile: servono almeno 2 giudici (celle non 'self') sullo stesso item.</div>`;
  }
  const band = alpha.alpha >= 0.8 ? "score-high" : alpha.alpha >= 0.667 ? "score-mid" : "score-low";
  return `
    <div class="text-muted" style="font-size:12px">
      α = <span class="score-pill ${band}">${alpha.alpha}</span>
      su ${alpha.n_units} item con almeno 2 giudici (${alpha.n_pairable_values} punteggi pairable).
      Soglie convenzionali: ≥0.800 conclusioni piene, ≥0.667 provvisorie (Krippendorff).
      Calcolato escludendo le celle 'self'.
    </div>
  `;
}

function _renderBootstrapForm(campaign) {
  const judges = Array.from(new Set(campaign.cells.filter(c => c.status === "done").map(c => c.judge_model)));
  const runs = Array.from(new Map(campaign.cells.filter(c => c.status === "done").map(c => [c.run_id, c.run_name])).entries());
  if (judges.length === 0 || runs.length < 2) {
    return `<div class="text-muted" style="font-size:12px">Servono almeno un giudice e due run completate per confrontarle.</div>`;
  }
  return `
    <div class="btn-row" style="flex-wrap:wrap;align-items:center;margin-bottom:10px">
      <label class="text-muted" style="font-size:11px">GIUDICE</label>
      <select id="bs-judge" class="form-control" style="width:auto">${judges.map(j => `<option value="${esc(j)}">${esc(j)}</option>`).join("")}</select>
      <label class="text-muted" style="font-size:11px">RUN A</label>
      <select id="bs-run-a" class="form-control" style="width:auto">${runs.map(([id, name]) => `<option value="${id}">${esc(name)}</option>`).join("")}</select>
      <label class="text-muted" style="font-size:11px">RUN B</label>
      <select id="bs-run-b" class="form-control" style="width:auto">${runs.map(([id, name], i) => `<option value="${id}" ${i === 1 ? "selected" : ""}>${esc(name)}</option>`).join("")}</select>
      <label class="text-muted" style="font-size:11px">ε (TOST)</label>
      <input id="bs-epsilon" class="form-control" style="width:70px" placeholder="opz." />
      <button class="btn-secondary btn-sm" onclick="runCampaignBootstrap(${campaign.id})">Calcola</button>
    </div>
    <div id="bs-result"></div>
  `;
}

async function runCampaignBootstrap(campaignId) {
  const pid = _campaignState.pid;
  const judge_model = document.getElementById("bs-judge").value;
  const run_id_a = Number(document.getElementById("bs-run-a").value);
  const run_id_b = Number(document.getElementById("bs-run-b").value);
  const epsRaw = document.getElementById("bs-epsilon").value.trim();
  const el = document.getElementById("bs-result");
  if (run_id_a === run_id_b) { toast("Seleziona due run diverse", "warning"); return; }

  el.innerHTML = `<div class="spinner"></div>`;
  try {
    const body = { judge_model, run_id_a, run_id_b };
    if (epsRaw) body.epsilon = Number(epsRaw);
    const res = await API.campaignBootstrap(pid, campaignId, body);
    if (!res.n_items) {
      el.innerHTML = `<div class="empty-state">Nessuna domanda in comune fra le due run per questo giudice.</div>`;
      return;
    }
    el.innerHTML = `
      <div class="text-muted" style="font-size:12px">
        Differenza osservata: <b>${res.observed_diff}</b> — IC 95% [${res.ci_low}, ${res.ci_high}] su ${res.n_items} domande, ${res.n_boot} ricampionamenti.
        ${res.tost ? `<br>TOST (ε=${res.tost.epsilon}): ${res.tost.equivalent
          ? `<span style="color:var(--green)">equivalenti entro il margine</span>`
          : `<span style="color:var(--red)">non equivalenti entro il margine</span>`}` : ""}
      </div>
    `;
  } catch (e) {
    el.innerHTML = `<div class="empty-state">Errore: ${esc(e.message)}</div>`;
  }
}
