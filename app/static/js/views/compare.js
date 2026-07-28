// app/static/js/views/compare.js

// Cache delle identità-giudice del progetto (Fase 3): usata per popolare il
// selettore giudice e per risolvere, run per run, quale evaluation_version_id
// usare quando l'utente sceglie un giudice diverso dalla baseline.
let _compareJudges = [];

async function renderCompareTab(pid) {
  const view = document.getElementById('tab-compare');
  view.innerHTML = `
    <div class="compare-container">
      <div class="compare-sidebar">
        <h3>Seleziona Run da Confrontare</h3>
        <p class="compare-hint">Solo run con valutazione completata. Min. 2.</p>
        <button class="btn btn-secondary btn-sm" id="compare-selectall-btn"
                onclick="toggleSelectAllRuns()" style="display:none">
          Seleziona tutte
        </button>
        <div id="compare-run-list" class="compare-run-list">
          <div class="spinner"></div>
        </div>

        <h4 class="compare-group-title">Giudice</h4>
        <select id="compare-judge-select" class="form-control" onchange="updateCompareButton()">
          <option value="">Baseline (default per ogni run)</option>
        </select>
        <p class="compare-hint">
          Rigenera report ed export con un giudice diverso dalla baseline. Una run senza
          questo giudice usa comunque la propria baseline.
        </p>

        <h4 class="compare-group-title">Report visuale</h4>
        <button class="btn btn-primary" id="compare-generate-btn"
                onclick="generateCompareReport(${pid})" disabled>
          Genera Report
        </button>
        <button class="btn btn-secondary" id="compare-pdf-btn"
                onclick="downloadComparePdf()" disabled>
          Scarica PDF
        </button>
        <button class="btn btn-secondary" id="compare-html-btn"
                onclick="downloadCompareHtml()" disabled>
          Scarica HTML
        </button>

        <h4 class="compare-group-title">Export dati</h4>
        <button class="btn btn-secondary" onclick="exportAiDigest(${pid})">
          Digest AI (.md)
        </button>
        <p class="compare-hint">Metriche pre-aggregate per analisi quantitativa con AI.</p>

        <button class="btn btn-secondary" onclick="exportAggregateCsv(${pid})">
          Metriche (.csv)
        </button>
        <p class="compare-hint">Una riga per run, 10 metriche. Per foglio di calcolo / pandas.</p>

        <button class="btn btn-secondary" id="compare-export-btn"
                onclick="exportCompareData(${pid})">
          Dati grezzi (.json)
        </button>
        <p class="compare-hint">Dump completo (risposte + contesti). Per script esterni.</p>
      </div>
      <div class="compare-report-area" id="compare-report-area">
        <div class="compare-placeholder">
          <p>Seleziona almeno 2 run e clicca "Genera Report"</p>
        </div>
      </div>
    </div>
  `;
  await refreshComparableRuns(pid);
  await _loadCompareJudges(pid);
}

async function _loadCompareJudges(pid) {
  try {
    _compareJudges = await API.listProjectJudges(pid);
  } catch (_) {
    _compareJudges = [];
  }
  _refreshCompareJudgeSelector();
}

// Ripopola il selettore con solo i giudici applicati ad ALMENO una delle run
// selezionate — altrimenti la lista sarebbe vuota o fuorviante per selezioni ridotte.
function _refreshCompareJudgeSelector() {
  const sel = document.getElementById('compare-judge-select');
  if (!sel) return;
  const current = sel.value;
  const checkedIds = new Set(
    Array.from(document.querySelectorAll('.compare-run-checkbox:checked')).map(cb => Number(cb.value))
  );
  const relevant = _compareJudges.filter(j => j.applications.some(a => checkedIds.has(a.run_id)));
  sel.innerHTML = `<option value="">Baseline (default per ogni run)</option>` +
    relevant.map(j => `<option value="${esc(j.judge_model)}" ${j.judge_model === current ? "selected" : ""}>${esc(j.judge_model)}</option>`).join('');
}

// Per il giudice scelto, mappa ogni run selezionata sul proprio
// evaluation_version_id — una run priva di quel giudice resta fuori dalla
// mappa e l'export/report ricade sulla sua baseline (comportamento di default
// lato server quando la chiave manca).
function _resolveCompareVersionMap(judgeModel) {
  if (!judgeModel) return {};
  const judge = _compareJudges.find(j => j.judge_model === judgeModel);
  if (!judge) return {};
  const map = {};
  judge.applications.forEach(a => { map[a.run_id] = a.version_id; });
  return map;
}

function _currentCompareVersionMap() {
  const sel = document.getElementById('compare-judge-select');
  return _resolveCompareVersionMap(sel ? sel.value : "");
}

async function refreshComparableRuns(pid) {
  const res = await fetch(`/api/projects/${pid}/compare/runs`);
  const runs = await res.json();
  const list = document.getElementById('compare-run-list');
  const selectAllBtn = document.getElementById('compare-selectall-btn');

  if (!runs.length) {
    list.innerHTML = '<p class="empty-state">Nessuna run con valutazione completata.</p>';
    if (selectAllBtn) selectAllBtn.style.display = 'none';
    return;
  }

  if (selectAllBtn) selectAllBtn.style.display = '';

  list.innerHTML = runs.map(r => `
    <label class="compare-run-item">
      <input type="checkbox" class="compare-run-checkbox" value="${r.id}"
             onchange="updateCompareButton()">
      <div class="compare-run-info">
        <span class="compare-run-name">${esc(r.name)}</span>
        <span class="compare-run-meta">${esc(r.rag_model || '—')} · ${r.eval_count} eval</span>
        <span class="compare-run-date">${new Date(r.created_at).toLocaleDateString('it-IT')}</span>
      </div>
    </label>
  `).join('');
}

function updateCompareButton() {
  const boxes = document.querySelectorAll('.compare-run-checkbox');
  const checked = document.querySelectorAll('.compare-run-checkbox:checked').length;
  const btn = document.getElementById('compare-generate-btn');
  btn.disabled = checked < 2;
  btn.textContent = checked >= 2 ? `Genera Report (${checked} run)` : 'Genera Report';

  const selectAllBtn = document.getElementById('compare-selectall-btn');
  if (selectAllBtn) {
    const allSelected = boxes.length > 0 && checked === boxes.length;
    selectAllBtn.textContent = allSelected ? 'Deseleziona tutte' : 'Seleziona tutte';
  }

  _refreshCompareJudgeSelector();
}

function toggleSelectAllRuns() {
  const boxes = document.querySelectorAll('.compare-run-checkbox');
  const allSelected = boxes.length > 0 &&
    document.querySelectorAll('.compare-run-checkbox:checked').length === boxes.length;
  boxes.forEach(cb => { cb.checked = !allSelected; });
  updateCompareButton();
}

async function generateCompareReport(pid) {
  const checkedBoxes = document.querySelectorAll('.compare-run-checkbox:checked');
  const run_ids = Array.from(checkedBoxes).map(cb => parseInt(cb.value));

  const area = document.getElementById('compare-report-area');
  area.innerHTML = '<div class="spinner" style="margin:4rem auto"></div>';

  const btn = document.getElementById('compare-generate-btn');
  btn.disabled = true;
  btn.textContent = 'Generazione...';

  const pdfBtn = document.getElementById('compare-pdf-btn');
  if (pdfBtn) pdfBtn.disabled = true;

  const htmlBtn = document.getElementById('compare-html-btn');
  if (htmlBtn) htmlBtn.disabled = true;

  try {
    const res = await fetch(`/api/projects/${pid}/compare/report`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ run_ids, evaluation_version_ids: _currentCompareVersionMap() })
    });

    if (!res.ok) {
      const err = await res.json();
      toast(err.error || 'Errore nella generazione del report', 'error');
      area.innerHTML = '<div class="compare-placeholder"><p>Errore nella generazione.</p></div>';
      return;
    }

    const html = await res.text();

    // iframe con allow-scripts: obbligatorio per Chart.js CDN. Vedere Nota 4.
    // allow-modals: obbligatorio per usare window.print() all'interno dell'iframe
    const iframe = document.createElement('iframe');
    iframe.id = 'compare-report-iframe';
    iframe.className = 'compare-iframe';
    iframe.sandbox = 'allow-scripts allow-same-origin allow-modals allow-downloads';
    area.innerHTML = '';
    area.appendChild(iframe);

    iframe.contentDocument.open();
    iframe.contentDocument.write(html);
    iframe.contentDocument.close();

    // Chart.js è sincrono ma i canvas vengono disegnati dopo onload.
    // Delay 600ms necessario per auto-resize corretto. Vedere Nota 5.
    iframe.addEventListener('load', () => {
      if (pdfBtn) pdfBtn.disabled = false;
      if (htmlBtn) htmlBtn.disabled = false;
      setTimeout(() => {
        try {
          const h = iframe.contentDocument.body.scrollHeight;
          if (h > 100) iframe.style.height = h + 'px';
        } catch (e) { }
      }, 600);
    });

  } finally {
    updateCompareButton();
  }
}

async function exportCompareData(pid) {
  const checkedBoxes = document.querySelectorAll('.compare-run-checkbox:checked');
  const run_ids = Array.from(checkedBoxes).map(cb => parseInt(cb.value));

  if (run_ids.length === 0) {
    toast('Seleziona almeno una run per esportare i dati', 'warning');
    return;
  }

  const exportBtn = document.getElementById('compare-export-btn');
  const originalText = exportBtn.textContent;
  exportBtn.disabled = true;
  exportBtn.textContent = 'Download...';

  try {
    const res = await fetch(`/api/projects/${pid}/compare/export-data`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ run_ids, evaluation_version_ids: _currentCompareVersionMap() })
    });

    if (!res.ok) {
      const err = await res.json();
      toast(err.error || 'Errore nell\'esportazione', 'error');
      return;
    }

    const data = await res.json();
    const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `rag_compare_export_${Date.now()}.json`;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
    toast('Dati esportati con successo', 'success');
  } catch (e) {
    toast('Errore di rete durante l\'esportazione', 'error');
  } finally {
    exportBtn.disabled = false;
    exportBtn.textContent = originalText;
  }
}

// Scarica una risposta testuale (md/csv) da un endpoint POST compare.
async function _downloadCompareFile(pid, path, filename, mime, okMsg) {
  const checkedBoxes = document.querySelectorAll('.compare-run-checkbox:checked');
  const run_ids = Array.from(checkedBoxes).map(cb => parseInt(cb.value));
  if (run_ids.length === 0) {
    toast('Seleziona almeno una run', 'warning');
    return;
  }

  const res = await fetch(`/api/projects/${pid}/compare/${path}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ run_ids, evaluation_version_ids: _currentCompareVersionMap() })
  });

  if (!res.ok) {
    toast('Errore export', 'error');
    return;
  }

  const blob = new Blob([await res.text()], { type: mime });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  URL.revokeObjectURL(url);
  toast(okMsg, 'success');
}

function exportAiDigest(pid) {
  return _downloadCompareFile(
    pid, 'export-ai-digest', `rag_ai_digest_${Date.now()}.md`,
    'text/markdown', 'Digest AI esportato'
  );
}

function exportAggregateCsv(pid) {
  return _downloadCompareFile(
    pid, 'export-aggregate-csv', `rag_aggregate_metrics_${Date.now()}.csv`,
    'text/csv', 'Metriche CSV esportate'
  );
}

function downloadComparePdf() {
  const iframe = document.getElementById('compare-report-iframe');
  if (iframe && iframe.contentWindow) {
    iframe.contentWindow.focus();
    iframe.contentWindow.print();
  } else {
    toast('Genera prima il report per scaricare il PDF', 'warning');
  }
}

function downloadCompareHtml() {
  const iframe = document.getElementById('compare-report-iframe');
  if (iframe && iframe.contentDocument) {
    const htmlContent = "<!DOCTYPE html>\n" + iframe.contentDocument.documentElement.outerHTML;
    const blob = new Blob([htmlContent], { type: 'text/html' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `rag_compare_report_${Date.now()}.html`;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
  } else {
    toast("Genera prima il report per scaricare l'HTML", 'warning');
  }
}

