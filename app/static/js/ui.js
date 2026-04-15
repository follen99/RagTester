/* UI utilities: toasts, modals, generic helpers */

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

function statusBadge(status) {
  return `<span class="status-badge status-${status}">${status}</span>`;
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
    const done = await fn();
    if (!done) setTimeout(tick, intervalMs);
  };
  tick();
  return { stop: () => { stopped = true; } };
}
