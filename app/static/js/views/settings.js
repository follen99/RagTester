/* Settings view */

async function renderSettingsView() {
  showView("view-settings");
  document.querySelectorAll(".nav-project").forEach(el => el.classList.remove("active"));

  const settings = await API.getSettings();
  const view = document.getElementById("view-settings");

  view.innerHTML = `
    <div class="settings-layout">
      <div class="settings-section">
        <div class="settings-section-title">LLM Provider</div>
        <div class="settings-row">
          <label>PROVIDER</label>
          <select id="s-provider" class="form-control" onchange="onProviderChange()">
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
          <input id="s-ollama-url" class="form-control" value="${esc(settings.ollama_base_url || "")}" />
          <button class="btn-secondary btn-sm" onclick="checkOllamaStatus()">Test</button>
        </div>
        <div class="settings-row">
          <label>DEFAULT MODEL</label>
          <select id="s-ollama-model" class="form-control">
            <option value="${esc(settings.ollama_model || "")}">${esc(settings.ollama_model || "loading…")}</option>
          </select>
          <button class="btn-secondary btn-sm" onclick="refreshOllamaModels()">↻</button>
        </div>
        <div class="settings-row">
          <label>EMBEDDING MODEL</label>
          <input id="s-ollama-embed" class="form-control" value="${esc(settings.ollama_embed_model || "")}" />
        </div>
      </div>

      <!-- Google section -->
      <div class="settings-section" id="s-google-section" style="${settings.llm_provider !== "google" ? "opacity:0.4;pointer-events:none" : ""}">
        <div class="settings-section-title">Google Gemini</div>
        <div class="settings-row">
          <label>API KEY</label>
          <input id="s-google-key" class="form-control" type="password" placeholder="${settings.google_api_key ? "••••••••" : "Enter API key"}" />
        </div>
        <div class="settings-row">
          <label>DEFAULT MODEL</label>
          <select id="s-google-model" class="form-control">
            ${["gemini-2.0-flash","gemini-2.0-flash-lite","gemini-1.5-pro","gemini-1.5-flash"].map(m =>
              `<option value="${m}" ${settings.google_model === m ? "selected" : ""}>${m}</option>`
            ).join("")}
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
          <input id="s-qgen-model" class="form-control" value="${esc(settings.question_gen_model || "")}" placeholder="(default)" />
        </div>
        <div class="settings-row">
          <label>EVALUATOR</label>
          <input id="s-eval-model" class="form-control" value="${esc(settings.evaluator_model || "")}" placeholder="(default)" />
        </div>
      </div>

      <!-- Evaluation params -->
      <div class="settings-section">
        <div class="settings-section-title">Evaluation Parameters</div>
        <div class="settings-row">
          <label>TEMPERATURE</label>
          <input id="s-temp" type="number" step="0.05" min="0" max="1" class="form-control" value="${settings.eval_temperature || 0.2}" />
        </div>
        <div class="settings-row">
          <label>TOP-P</label>
          <input id="s-topp" type="number" step="0.05" min="0" max="1" class="form-control" value="${settings.eval_top_p || 0.95}" />
        </div>
        <div class="settings-row">
          <label>DEFAULT TOP-K</label>
          <input id="s-topk" type="number" min="1" max="50" class="form-control" value="${settings.default_top_k || 8}" />
        </div>
      </div>

      <div class="btn-row">
        <button class="btn-primary" onclick="saveSettings()">Save Settings</button>
      </div>
    </div>
  `;

  checkOllamaStatus();
  refreshOllamaModels();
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
  const sel = document.getElementById("s-ollama-model");
  if (!sel) return;
  try {
    const res = await API.ollamaModels();
    if (res.models && res.models.length) {
      const current = sel.value;
      sel.innerHTML = res.models.map(m =>
        `<option value="${esc(m)}" ${m === current ? "selected" : ""}>${esc(m)}</option>`
      ).join("");
    }
  } catch { /* Ollama offline, keep current value */ }
}

async function saveSettings() {
  const apiKeyInput = document.getElementById("s-google-key")?.value?.trim();
  const data = {
    llm_provider:       document.getElementById("s-provider")?.value,
    ollama_base_url:    document.getElementById("s-ollama-url")?.value?.trim(),
    ollama_model:       document.getElementById("s-ollama-model")?.value,
    ollama_embed_model: document.getElementById("s-ollama-embed")?.value?.trim(),
    google_model:       document.getElementById("s-google-model")?.value,
    question_gen_model: document.getElementById("s-qgen-model")?.value?.trim(),
    evaluator_model:    document.getElementById("s-eval-model")?.value?.trim(),
    eval_temperature:   document.getElementById("s-temp")?.value,
    eval_top_p:         document.getElementById("s-topp")?.value,
    default_top_k:      document.getElementById("s-topk")?.value,
  };
  if (apiKeyInput) data.google_api_key = apiKeyInput;

  try {
    await API.saveSettings(data);
    toast("Settings saved", "success");
  } catch (e) {
    toast(e.message, "error");
  }
}
