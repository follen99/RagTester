// app/static/js/views/compare.js

async function renderCompareTab(pid) {
  const view = document.getElementById('tab-compare');
  view.innerHTML = `
    <div class="compare-container">
      <div class="compare-sidebar">
        <h3>Seleziona Run da Confrontare</h3>
        <p class="compare-hint">Solo run con valutazione completata. Min. 2.</p>
        <div id="compare-run-list" class="compare-run-list">
          <div class="spinner"></div>
        </div>
        <button class="btn btn-primary" id="compare-generate-btn"
                onclick="generateCompareReport(${pid})" disabled>
          Genera Report
        </button>
        <button class="btn btn-secondary" id="compare-export-btn"
                onclick="exportCompareData(${pid})">
          Export Data
        </button>

        <button class="btn btn-secondary" onclick="exportCompareMetrics(${pid})">
          Export Metrics (JSON/CSV)
        </button>

        <button class="btn btn-secondary" id="compare-pdf-btn"
                onclick="downloadComparePdf()" disabled>
          Scarica PDF
        </button>
        <button class="btn btn-secondary" id="compare-html-btn"
                onclick="downloadCompareHtml()" disabled>
          Scarica HTML
        </button>
      </div>
      <div class="compare-report-area" id="compare-report-area">
        <div class="compare-placeholder">
          <p>Seleziona almeno 2 run e clicca "Genera Report"</p>
        </div>
      </div>
    </div>
  `;
  await refreshComparableRuns(pid);
}

async function refreshComparableRuns(pid) {
  const res = await fetch(`/api/projects/${pid}/compare/runs`);
  const runs = await res.json();
  const list = document.getElementById('compare-run-list');

  if (!runs.length) {
    list.innerHTML = '<p class="empty-state">Nessuna run con valutazione completata.</p>';
    return;
  }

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
  const checked = document.querySelectorAll('.compare-run-checkbox:checked').length;
  const btn = document.getElementById('compare-generate-btn');
  btn.disabled = checked < 2;
  btn.textContent = checked >= 2 ? `Genera Report (${checked} run)` : 'Genera Report';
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
      body: JSON.stringify({ run_ids })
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
      body: JSON.stringify({ run_ids })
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

async function exportCompareMetrics(pid) {
  const checkedBoxes = document.querySelectorAll('.compare-run-checkbox:checked');
  const run_ids = Array.from(checkedBoxes).map(cb => parseInt(cb.value));
  if (run_ids.length === 0) {
    toast('Seleziona almeno una run', 'warning');
    return;
  }

  // Scegli formato: json o csv
  const fmt = confirm("Vuoi esportare in CSV? (OK = CSV, Cancel = JSON)") ? 'csv' : 'json';
  const res = await fetch(`/api/projects/${pid}/compare/export-metrics`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ run_ids, format: fmt })
  });

  if (!res.ok) {
    toast('Errore export', 'error');
    return;
  }

  const blob = await res.blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = fmt === 'csv' ? `compare_metrics_${Date.now()}.csv` : `compare_metrics_${Date.now()}.json`;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  URL.revokeObjectURL(url);
  toast('Export completato', 'success');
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

