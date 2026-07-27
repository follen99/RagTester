/* UI utilities: toasts, modals, generic helpers */

// ── Icons ─────────────────────────────────────────────────────────────────────
function getIconSettings(size = 14) {
  return `<svg xmlns="http://www.w3.org/2000/svg" width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" class="lucide lucide-settings"><path d="M12.22 2h-.44a2 2 0 0 0-2 2v.18a2 2 0 0 1-1 1.73l-.43.25a2 2 0 0 1-2 0l-.15-.08a2 2 0 0 0-2.73.73l-.22.38a2 2 0 0 0 .73 2.73l.15.1a2 2 0 0 1 1 1.72v.51a2 2 0 0 1-1 1.74l-.15.09a2 2 0 0 0-.73 2.73l.22.38a2 2 0 0 0 2.73.73l.15-.08a2 2 0 0 1 2 0l.43.25a2 2 0 0 1 1 1.73V20a2 2 0 0 0 2 2h.44a2 2 0 0 0 2-2v-.18a2 2 0 0 1 1-1.73l.43-.25a2 2 0 0 1 2 0l.15.08a2 2 0 0 0 2.73-.73l.22-.39a2 2 0 0 0-.73-2.73l-.15-.08a2 2 0 0 1-1-1.74v-.5a2 2 0 0 1 1-1.74l.15-.09a2 2 0 0 0 .73-2.73l-.22-.38a2 2 0 0 0-2.73-.73l-.15.08a2 2 0 0 1-2 0l-.43-.25a2 2 0 0 1-1-1.73V4a2 2 0 0 0-2-2z"/><circle cx="12" cy="12" r="3"/></svg>`;
}

// ── Toast ────────────────────────────────────────────────────────────────────
function toast(msg, type = "info", duration = 3500) {
  const el = document.createElement("div");
  el.className = `toast ${type}`;
  el.textContent = msg;
  document.getElementById("toast-container").appendChild(el);
  setTimeout(() => el.remove(), duration);
}

// ── Modal ─────────────────────────────────────────────────────────────────────
function openModal(html) {
  document.getElementById("modal-content").innerHTML = html;
  document.getElementById("modal-overlay").classList.remove("hidden");
}

function closeModal() {
  document.getElementById("modal-overlay").classList.add("hidden");
  document.getElementById("modal-content").innerHTML = "";
}

document.getElementById("modal-overlay").addEventListener("click", (e) => {
  if (e.target === document.getElementById("modal-overlay")) closeModal();
});

// ── View switching ────────────────────────────────────────────────────────────
function showView(id) {
  document.querySelectorAll(".view").forEach((v) => v.classList.remove("active"));
  document.getElementById(id).classList.add("active");
}

// ── Score formatting ──────────────────────────────────────────────────────────
function scorePill(val) {
  if (val == null) return '<span class="text-muted">—</span>';
  const n = Number(val);
  const cls = n >= 80 ? "score-high" : n >= 50 ? "score-mid" : "score-low";
  return `<span class="score-pill ${cls}">${n}</span>`;
}

// Etichette leggibili per gli stati "onesti" di fine run: la stringa grezza
// (es. "completed_with_errors") è pensata per il DB, non per l'interfaccia.
const _STATUS_LABELS = {
  completed_with_errors: { text: "con errori", title: "Tutte le domande sono state poste, ma alcune sono fallite" },
  partial: { text: "parziale", title: "Non tutte le domande sono state poste al RAG" },
};

function statusBadge(status) {
  const meta = _STATUS_LABELS[status];
  const label = meta ? meta.text : status;
  const title = meta ? ` title="${esc(meta.title)}"` : "";
  return `<span class="status-badge status-${esc(status)}"${title}>${esc(label)}</span>`;
}

// ── Download JSON ─────────────────────────────────────────────────────────────
function downloadJson(data, filename) {
  const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url; a.download = filename; a.click();
  URL.revokeObjectURL(url);
}

// ── Escape HTML ───────────────────────────────────────────────────────────────
function esc(str) {
  return String(str ?? "")
    .replace(/&/g, "&amp;").replace(/</g, "&lt;")
    .replace(/>/g, "&gt;").replace(/"/g, "&quot;");
}

// ── Polling helper ────────────────────────────────────────────────────────────
function poll(fn, intervalMs = 1500) {
  let stopped = false;
  const tick = async () => {
    if (stopped) return;
    let done;
    try {
      done = await fn();
    } catch (err) {
      // Un'eccezione non deve uccidere silenziosamente il poller: si logga e
      // si riprova al tick successivo.
      console.warn("[poll] errore nel tick:", err);
      done = false;
    }
    // Ricontrollo DOPO l'await: se nel frattempo è stato chiamato .stop(), il
    // tick in volo non deve né riprogrammarsi né far proseguire il chiamante.
    // Senza questo un tick già partito completava comunque e sovrascriveva
    // quello che l'utente aveva appena fatto (doc/patch.md E4).
    if (stopped) return;
    if (!done) setTimeout(tick, intervalMs);
  };
  tick();
  return { stop: () => { stopped = true; }, get stopped() { return stopped; } };
}

// ── RAG Endpoint Testing ──────────────────────────────────────────────────────
/**
 * Testa la connettività a un endpoint RAG.
 * @param {string} endpoint - URL dell'endpoint da testare
 */
async function testEndpoint(endpoint) {
  if (!endpoint) {
    toast('Endpoint non specificato', 'warning');
    return false;
  }

  toast('Test connessione in corso...', 'info', 2500);

  try {
    const res = await fetch('/api/utils/test-rag', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ endpoint })
    });
    const data = await res.json();
    if (data.ok) {
      const latency = data.latency_ms != null ? ` (${data.latency_ms} ms)` : "";
      toast(`✅ Online${latency}`, 'success');
      return true;
    }
  } catch (e) {
    /* ignore, handled below */
  }

  toast('❌ Endpoint irraggiungibile', 'error');
  return false;
}
