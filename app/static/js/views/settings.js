/* Settings view */

const GOOGLE_MODELS = [
  "gemini-2.0-flash",
  "gemini-2.0-flash-lite",
  "gemini-1.5-pro",
  "gemini-1.5-flash",
];

let _ollamaModelCache = {
  models: [],
  llm_models: [],
  embedding_models: [],
};

function _renderOptions(models, current, includeEmpty = false) {
  const items = Array.from(new Set(models.filter(Boolean)));
  if (current && !items.includes(current)) {
    items.unshift(current);
  }

  const opts = [];
  if (includeEmpty) {
    const selected = !current ? "selected" : "";
    opts.push(`<option value="" ${selected}>(default)</option>`);
  }
  opts.push(...items.map(m => `<option value="${esc(m)}" ${m === current ? "selected" : ""}>${esc(m)}</option>`));
  return opts.join("");
}

function _refreshPhaseModelDropdowns() {
  const provider = document.getElementById("s-provider")?.value || "ollama";
  const qgenSel = document.getElementById("s-qgen-model");
  const evalSel = document.getElementById("s-eval-model");
  if (!qgenSel || !evalSel) return;

  const currentQgen = qgenSel.value;
  const currentEval = evalSel.value;
  const models = provider === "google"
    ? GOOGLE_MODELS
    : (_ollamaModelCache.llm_models?.length ? _ollamaModelCache.llm_models : _ollamaModelCache.models);

  qgenSel.innerHTML = _renderOptions(models || [], currentQgen, true);
  evalSel.innerHTML = _renderOptions(models || [], currentEval, true);
}

async function renderSettingsView() {
  showView("view-settings");
  document.querySelectorAll(".nav-project").forEach(el => el.classList.remove("active"));

  const settings = await API.getSettings();
  const view = document.getElementById("view-settings");
  const knownKeys = new Set([
    "llm_provider",
    "ollama_base_url",
    "ollama_model",
    "ollama_embed_model",
    "google_api_key",
    "google_model",
    "question_gen_model",
    "evaluator_model",
    "eval_temperature",
    "eval_top_p",
    "default_top_k",
  ]);
  const extraSettings = Object.entries(settings).filter(([k]) => !knownKeys.has(k));

  view.innerHTML = `
    <div class="settings-layout">
      <div class="settings-section">
        <div class="settings-section-title">LLM Provider</div>
        <div class="settings-row">
          <label>PROVIDER</label>
          <select id="s-provider" class="form-control" data-setting-key="llm_provider" onchange="onProviderChange()">
            <option value="ollama" ${settings.llm_provider === "ollama" ? "selected" : ""}>Ollama (local)</option>
            <option value="google" ${settings.llm_provider === "google" ? "selected" : ""}>Google Gemini (cloud)</option>
          </select>
        </div>
      </div>

      <!-- Ollama section -->
      <div class="settings-section" id="s-ollama-section" style="${settings.llm_provider !== "ollama" ? "opacity:0.4;pointer-events:none" : ""}">
        <div class="settings-section-title">
          Ollama
          <span id="ollama-status-dot" class="status-dot" style="margin-left:8px;vertical-align:middle"></span>
          <span id="ollama-status-text" class="text-muted" style="font-size:11px;margin-left:6px"></span>
        </div>
        <div class="settings-row">
          <label>BASE URL</label>
          <input id="s-ollama-url" class="form-control" data-setting-key="ollama_base_url" value="${esc(settings.ollama_base_url || "")}" />
          <button class="btn-secondary btn-sm" onclick="checkOllamaStatus()">Test</button>
        </div>
        <div class="settings-row">
          <label>DEFAULT MODEL</label>
          <select id="s-ollama-model" class="form-control" data-setting-key="ollama_model">
            <option value="${esc(settings.ollama_model || "")}">${esc(settings.ollama_model || "loading…")}</option>
          </select>
          <button class="btn-secondary btn-sm" onclick="refreshOllamaModels()">↻</button>
        </div>
        <div class="settings-row">
          <label>EMBEDDING MODEL</label>
          <select id="s-ollama-embed" class="form-control" data-setting-key="ollama_embed_model">
            <option value="${esc(settings.ollama_embed_model || "")}">${esc(settings.ollama_embed_model || "loading…")}</option>
          </select>
        </div>
      </div>

      <!-- Google section -->
      <div class="settings-section" id="s-google-section" style="${settings.llm_provider !== "google" ? "opacity:0.4;pointer-events:none" : ""}">
        <div class="settings-section-title">Google Gemini</div>
        <div class="settings-row">
          <label>API KEY</label>
          <input id="s-google-key" class="form-control" data-setting-key="google_api_key" type="password" value="${settings.google_api_key ? esc(settings.google_api_key) : ""}" placeholder="${settings.google_api_key ? "••••••••" : "Enter API key"}" />
        </div>
        <div class="settings-row">
          <label>DEFAULT MODEL</label>
          <select id="s-google-model" class="form-control" data-setting-key="google_model">
            ${_renderOptions(GOOGLE_MODELS, settings.google_model, false)}
          </select>
        </div>
      </div>

      <!-- Per-role model overrides -->
      <div class="settings-section">
        <div class="settings-section-title">Model per Phase</div>
        <div class="text-muted" style="margin-bottom:12px;font-size:12px">
          Leave blank to use the default model above.
        </div>
        <div class="settings-row">
          <label>QUESTION GEN</label>
          <select id="s-qgen-model" class="form-control" data-setting-key="question_gen_model">
            <option value="${esc(settings.question_gen_model || "")}">${settings.question_gen_model ? esc(settings.question_gen_model) : "(default)"}</option>
          </select>
        </div>
        <div class="settings-row">
          <label>EVALUATOR</label>
          <select id="s-eval-model" class="form-control" data-setting-key="evaluator_model">
            <option value="${esc(settings.evaluator_model || "")}">${settings.evaluator_model ? esc(settings.evaluator_model) : "(default)"}</option>
          </select>
        </div>
      </div>

      <!-- Evaluation params -->
      <div class="settings-section">
        <div class="settings-section-title">Evaluation Parameters</div>
        <div class="settings-row">
          <label>TEMPERATURE</label>
          <input id="s-temp" type="number" step="0.05" min="0" max="1" class="form-control" data-setting-key="eval_temperature" value="${settings.eval_temperature || 0.2}" />
        </div>
        <div class="settings-row">
          <label>TOP-P</label>
          <input id="s-topp" type="number" step="0.05" min="0" max="1" class="form-control" data-setting-key="eval_top_p" value="${settings.eval_top_p || 0.95}" />
        </div>
        <div class="settings-row">
          <label>DEFAULT TOP-K</label>
          <input id="s-topk" type="number" min="1" max="50" class="form-control" data-setting-key="default_top_k" value="${settings.default_top_k || 8}" />
        </div>
      </div>

      ${extraSettings.length ? `
      <div class="settings-section">
        <div class="settings-section-title">Advanced Settings (DB)</div>
        <div class="text-muted" style="margin-bottom:12px;font-size:12px">
          Direct key/value editor for additional rows from settings table.
        </div>
        ${extraSettings.map(([key, value]) => `
          <div class="settings-row">
            <label>${esc(key).toUpperCase()}</label>
            <input class="form-control" data-setting-key="${esc(key)}" value="${esc(value || "")}" />
          </div>
        `).join("")}
      </div>
      ` : ""}

      <div class="btn-row">
        <button class="btn-primary" onclick="saveSettings()">Save Settings</button>
      </div>
    </div>
  `;

  checkOllamaStatus();
  refreshOllamaModels();
  _refreshPhaseModelDropdowns();
}

function onProviderChange() {
  const provider = document.getElementById("s-provider").value;
  const ollamaSection = document.getElementById("s-ollama-section");
  const googleSection = document.getElementById("s-google-section");
  if (ollamaSection) {
    ollamaSection.style.opacity = provider === "ollama" ? "1" : "0.4";
    ollamaSection.style.pointerEvents = provider === "ollama" ? "" : "none";
  }
  if (googleSection) {
    googleSection.style.opacity = provider === "google" ? "1" : "0.4";
    googleSection.style.pointerEvents = provider === "google" ? "" : "none";
  }
  _refreshPhaseModelDropdowns();
}

async function checkOllamaStatus() {
  const dot = document.getElementById("ollama-status-dot");
  const txt = document.getElementById("ollama-status-text");
  if (!dot) return;
  try {
    const res = await API.ollamaStatus();
    dot.className = `status-dot ${res.online ? "online" : "offline"}`;
    txt.textContent = res.online ? "online" : "offline";
  } catch {
    if (dot) dot.className = "status-dot offline";
    if (txt) txt.textContent = "unreachable";
  }
}

async function refreshOllamaModels() {
  const llmSel = document.getElementById("s-ollama-model");
  const embedSel = document.getElementById("s-ollama-embed");
  if (!llmSel || !embedSel) return;
  try {
    const res = await API.ollamaModels();
    _ollamaModelCache = {
      models: res.models || [],
      llm_models: res.llm_models || res.models || [],
      embedding_models: res.embedding_models || res.models || [],
    };

    llmSel.innerHTML = _renderOptions(_ollamaModelCache.llm_models, llmSel.value, false);
    embedSel.innerHTML = _renderOptions(_ollamaModelCache.embedding_models, embedSel.value, false);
    _refreshPhaseModelDropdowns();
  } catch { /* Ollama offline, keep current value */ }
}

async function saveSettings() {
  const data = {};
  document.querySelectorAll("#view-settings [data-setting-key]").forEach((el) => {
    const key = el.dataset.settingKey;
    if (!key) return;

    const value = typeof el.value === "string" ? el.value.trim() : el.value;
    if (key === "google_api_key") {
      if (!value) return;
      if (value.includes("*")) return;
    }
    data[key] = value;
  });

  try {
    await API.saveSettings(data);
    toast("Settings saved", "success");
  } catch (e) {
    toast(e.message, "error");
  }
}
