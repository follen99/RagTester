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

const RATE_PRESET_NONE = "none";
let _ratePresets = [];

function _parseRatePresets(raw) {
  if (!raw) return [];
  try {
    const parsed = JSON.parse(raw);
    if (!Array.isArray(parsed)) return [];
    return parsed
      .filter(p => p && typeof p.name === "string" && p.name.trim())
      .map(p => ({
        name: p.name.trim(),
        tpm: Number(p.tpm) || 0,
        rpm: Number(p.rpm) || 0,
        rpd: Number(p.rpd) || 0,
      }));
  } catch {
    return [];
  }
}

function _renderRatePresetOptions(presets, current) {
  const opts = [`<option value="${RATE_PRESET_NONE}" ${current === RATE_PRESET_NONE ? "selected" : ""}>No limits (0/0/0)</option>`];
  presets.forEach(preset => {
    const selected = preset.name === current ? "selected" : "";
    opts.push(`<option value="${esc(preset.name)}" ${selected}>${esc(preset.name)}</option>`);
  });
  return opts.join("");
}

function _syncRatePresetSelect(current) {
  const select = document.getElementById("s-llm-rate-preset");
  if (!select) return;
  select.innerHTML = _renderRatePresetOptions(_ratePresets, current || RATE_PRESET_NONE);
}

function applyRatePreset(name) {
  const tpm = document.getElementById("s-llm-tpm");
  const rpm = document.getElementById("s-llm-rpm");
  const rpd = document.getElementById("s-llm-rpd");
  if (!tpm || !rpm || !rpd) return;
  if (!name || name === RATE_PRESET_NONE) {
    tpm.value = 0;
    rpm.value = 0;
    rpd.value = 0;
    return;
  }
  const preset = _ratePresets.find(p => p.name === name);
  if (!preset) return;
  tpm.value = preset.tpm;
  rpm.value = preset.rpm;
  rpd.value = preset.rpd;
}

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

// ── LLM provider registry (Fase 3) ────────────────────────────────────────────
// Affiancato a llm_provider/ollama_*/google_* sopra, non sostitutivo: serve a
// selezionare provider indipendenti per ruolo (giudice, generatore dataset),
// soprattutto per usare famiglie diverse da quella del RAG sotto test.

const PROVIDER_KIND_LABELS = {
  openai_compatible: "OpenAI-compatible",
  ollama: "Ollama",
  google: "Google Gemini",
};

function _providerKindOptions(current) {
  return Object.entries(PROVIDER_KIND_LABELS)
    .map(([k, label]) => `<option value="${k}" ${k === current ? "selected" : ""}>${label}</option>`)
    .join("");
}

function _renderProvidersTable(providers) {
  if (!providers.length) {
    return `<div class="text-muted" style="font-size:12px;margin-bottom:12px">Nessun provider registrato.</div>`;
  }
  return `
    <div class="results-table-wrap" style="margin-bottom:12px">
      <table class="data-table">
        <thead><tr><th>Nome</th><th>Tipo</th><th>Base URL</th><th>API Key</th><th></th></tr></thead>
        <tbody>
          ${providers.map(p => `
            <tr>
              <td>${esc(p.name)}</td>
              <td>${esc(PROVIDER_KIND_LABELS[p.kind] || p.kind)}</td>
              <td class="col-mono truncate" style="max-width:220px">${esc(p.base_url || "—")}</td>
              <td class="col-mono">${p.api_key ? esc(p.api_key) : "—"}</td>
              <td class="btn-row" style="justify-content:flex-end">
                <button class="btn-secondary btn-sm" onclick="testProviderConnection(${p.id})">Test</button>
                <button class="btn-secondary btn-sm" onclick="openEditProviderModal(${p.id})">Edit</button>
                <button class="btn-danger btn-sm" onclick="deleteProviderConfirm(${p.id}, '${esc(p.name)}')">Delete</button>
              </td>
            </tr>
          `).join("")}
        </tbody>
      </table>
    </div>
  `;
}

function _providerRoleOptions(providers, current) {
  const opts = [`<option value="" ${!current ? "selected" : ""}>(default — impostazioni sopra)</option>`];
  providers.forEach(p => {
    opts.push(`<option value="${p.id}" ${String(p.id) === String(current) ? "selected" : ""}>${esc(p.name)} (${esc(PROVIDER_KIND_LABELS[p.kind] || p.kind)})</option>`);
  });
  return opts.join("");
}

function _providerFormHtml(p) {
  const editing = !!p;
  return `
    <div class="modal-title">${editing ? "Modifica provider" : "Nuovo provider"}</div>
    <div class="form-group">
      <label>Nome</label>
      <input id="pf-name" class="form-control" value="${editing ? esc(p.name) : ""}" placeholder="es. OpenRouter" />
    </div>
    <div class="form-group">
      <label>Tipo</label>
      <select id="pf-kind" class="form-control" onchange="_onProviderKindChange()">${_providerKindOptions(editing ? p.kind : "openai_compatible")}</select>
    </div>
    <div class="form-group">
      <label>Base URL</label>
      <input id="pf-base-url" class="form-control" value="${editing ? esc(p.base_url || "") : ""}" placeholder="https://openrouter.ai/api/v1" />
      <div id="pf-baseurl-hint" class="text-muted" style="font-size:11px;margin-top:4px;display:${(editing ? p.kind : "openai_compatible") === "google" ? "block" : "none"}">
        I modelli Google non richiedono una Base URL personalizzata: lascia questo campo vuoto.
      </div>
    </div>
    <div class="form-group">
      <label>API Key</label>
      <input id="pf-api-key" type="password" class="form-control" value="${editing && p.api_key ? esc(p.api_key) : ""}" placeholder="${editing && p.api_key ? "••••••••" : "Lascia vuoto se non richiesta"}" />
    </div>
    <div class="form-group">
      <label>Modelli (uno per riga)</label>
      <textarea id="pf-models" class="form-control" rows="3" placeholder="meta-llama/llama-3.1-70b-instruct">${editing ? esc((p.models || []).join("\n")) : ""}</textarea>
      <div class="text-muted" style="font-size:11px;margin-top:4px">
        Sono i modelli che potrai poi selezionare come giudice in «Valuta con un altro giudice».
        Usa l'<b>ID esatto</b> dell'API (senza spazi), es. <code>gemma-4-31b-it</code>.
      </div>
    </div>
    <div class="btn-row">
      <button class="btn-primary" onclick="${editing ? `saveProviderEdit(${p.id})` : "saveNewProvider()"}">Salva</button>
      <button class="btn-secondary" onclick="closeModal()">Annulla</button>
    </div>
  `;
}

function _onProviderKindChange() {
  const kind = document.getElementById("pf-kind")?.value;
  const hint = document.getElementById("pf-baseurl-hint");
  if (hint) hint.style.display = kind === "google" ? "block" : "none";
}

function openAddProviderModal() {
  openModal(_providerFormHtml(null));
}

async function openEditProviderModal(id) {
  try {
    const providers = await API.listProviders();
    const p = providers.find(x => x.id === id);
    if (!p) { toast("Provider non trovato", "error"); return; }
    openModal(_providerFormHtml(p));
  } catch (e) {
    toast(e.message, "error");
  }
}

async function saveNewProvider() {
  const name = document.getElementById("pf-name").value.trim();
  const kind = document.getElementById("pf-kind").value;
  const base_url = document.getElementById("pf-base-url").value.trim();
  const api_key = document.getElementById("pf-api-key").value;
  const models = document.getElementById("pf-models").value.split("\n").map(s => s.trim()).filter(Boolean);
  if (!name) { toast("Il nome è obbligatorio", "error"); return; }
  try {
    await API.createProvider({ name, kind, base_url, api_key, models });
    closeModal();
    toast("Provider creato", "success");
    renderSettingsView();
  } catch (e) {
    toast(e.message, "error");
  }
}

async function saveProviderEdit(id) {
  const name = document.getElementById("pf-name").value.trim();
  const kind = document.getElementById("pf-kind").value;
  const base_url = document.getElementById("pf-base-url").value.trim();
  const api_key = document.getElementById("pf-api-key").value;
  const models = document.getElementById("pf-models").value.split("\n").map(s => s.trim()).filter(Boolean);
  if (!name) { toast("Il nome è obbligatorio", "error"); return; }
  try {
    // api_key mascherata (contiene '*') -> non sovrascrivere, stesso trattamento di google_api_key.
    const payload = { name, kind, base_url, models };
    if (api_key && !api_key.includes("*")) payload.api_key = api_key;
    await API.updateProvider(id, payload);
    closeModal();
    toast("Provider aggiornato", "success");
    renderSettingsView();
  } catch (e) {
    toast(e.message, "error");
  }
}

async function deleteProviderConfirm(id, name) {
  if (!window.confirm(`Cancellare il provider "${name}"? Le valutazioni già eseguite non vengono toccate.`)) return;
  try {
    await API.deleteProvider(id);
    toast("Provider cancellato", "success");
    renderSettingsView();
  } catch (e) {
    toast(e.message, "error");
  }
}

async function testProviderConnection(id) {
  toast("Test di connettività in corso…", "info", 2000);
  try {
    const res = await API.testProvider(id);
    if (res.online) {
      const n = (res.models || []).length;
      // tested_model è valorizzato solo per i provider Google (nessun endpoint di sola
      // connettività): renderlo esplicito evita di leggere "Online" come conferma di un
      // modello diverso da quello che si intende davvero usare come giudice.
      const modelNote = res.tested_model ? ` (testato con: ${res.tested_model})` : "";
      toast(`✅ Online${n ? ` — ${n} modelli` : ""}${modelNote}`, "success");
    } else {
      toast(`❌ Non raggiungibile: ${res.error || "errore sconosciuto"}`, "error", 6000);
    }
  } catch (e) {
    toast(e.message, "error");
  }
}

// Testa il modello ESATTO impostato come Evaluator (Model per Phase), con lo stesso
// provider (registro, se selezionato in "PROVIDER GIUDICE") che verrebbe usato davvero
// in valutazione — a differenza del Test sul provider, che per Google può testare un
// modello diverso da quello poi realmente usato come giudice.
async function testEvaluatorModel() {
  const model = document.getElementById("s-eval-model")?.value?.trim();
  if (!model) {
    toast("Imposta prima un modello nel campo Evaluator", "warning");
    return;
  }
  const providerId = document.getElementById("s-judge-provider")?.value || null;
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

  const [settings, providers] = await Promise.all([
    API.getSettings(),
    API.listProviders().catch(() => []),
  ]);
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
    "question_gen_provider_id",
    "judge_provider_id",
    "eval_temperature",
    "eval_top_p",
    "default_top_k",
    "llm_tpm",
    "llm_rpm",
    "llm_rpd",
    "llm_rate_preset",
    "llm_rate_presets",
  ]);
  const extraSettings = Object.entries(settings).filter(([k]) => !knownKeys.has(k));

  _ratePresets = _parseRatePresets(settings.llm_rate_presets);
  const currentPreset = settings.llm_rate_preset || RATE_PRESET_NONE;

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
          <button class="btn-secondary btn-sm" onclick="testEvaluatorModel()">Test</button>
        </div>
      </div>

      <!-- LLM provider registry (Fase 3) -->
      <div class="settings-section">
        <div class="settings-section-title">Provider LLM</div>
        <div class="text-muted" style="margin-bottom:12px;font-size:12px">
          Affiancato al provider sopra: aggiunge endpoint OpenAI-compatible (OpenRouter, Groq,
          vLLM/LM Studio locali, ecc.) selezionabili per ruolo — soprattutto utile per il giudice,
          che deve poter essere di una famiglia diversa dal RAG sotto test.
        </div>
        ${_renderProvidersTable(providers)}
        <div class="btn-row" style="margin-bottom:16px">
          <button class="btn-secondary btn-sm" onclick="openAddProviderModal()">+ Nuovo provider</button>
        </div>
        <div class="settings-row">
          <label>PROVIDER GIUDICE</label>
          <select id="s-judge-provider" class="form-control" data-setting-key="judge_provider_id">
            ${_providerRoleOptions(providers, settings.judge_provider_id)}
          </select>
        </div>
        <div class="settings-row">
          <label>PROVIDER DATASET</label>
          <select id="s-qgen-provider" class="form-control" data-setting-key="question_gen_provider_id">
            ${_providerRoleOptions(providers, settings.question_gen_provider_id)}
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

      <!-- Rate limits -->
      <div class="settings-section">
        <div class="settings-section-title">Rate Limits</div>
        <div class="text-muted" style="margin-bottom:12px;font-size:12px">
          Set 0 to disable a limit.
        </div>
        <div class="settings-row">
          <label>PRESET</label>
          <select id="s-llm-rate-preset" class="form-control" data-setting-key="llm_rate_preset">
            ${_renderRatePresetOptions(_ratePresets, currentPreset)}
          </select>
          <button class="btn-secondary btn-sm" onclick="toggleRatePresetMenu()">Manage</button>
          <div id="rate-preset-menu" class="dropdown" style="display:none;position:relative">
            <div class="dropdown-menu" style="position:absolute;right:0;top:6px">
              <button class="dropdown-item" onclick="addRatePreset()">Add preset</button>
              <button class="dropdown-item" onclick="editRatePreset()">Edit selected</button>
              <button class="dropdown-item" onclick="removeRatePreset()">Remove selected</button>
            </div>
          </div>
        </div>
        <div class="settings-row">
          <label>TPM</label>
          <input id="s-llm-tpm" type="number" min="0" class="form-control" data-setting-key="llm_tpm" value="${settings.llm_tpm || 0}" />
        </div>
        <div class="settings-row">
          <label>RPM</label>
          <input id="s-llm-rpm" type="number" min="0" class="form-control" data-setting-key="llm_rpm" value="${settings.llm_rpm || 0}" />
        </div>
        <div class="settings-row">
          <label>RPD</label>
          <input id="s-llm-rpd" type="number" min="0" class="form-control" data-setting-key="llm_rpd" value="${settings.llm_rpd || 0}" />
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
  bindRatePresetControls();
}

function bindRatePresetControls() {
  const select = document.getElementById("s-llm-rate-preset");
  if (select) {
    select.addEventListener("change", () => applyRatePreset(select.value));
  }
}

function toggleRatePresetMenu() {
  const menu = document.getElementById("rate-preset-menu");
  if (!menu) return;
  const next = menu.style.display === "none" ? "block" : "none";
  menu.style.display = next;
  if (next === "block") {
    const close = (e) => {
      if (!menu.contains(e.target)) {
        menu.style.display = "none";
        document.removeEventListener("click", close);
      }
    };
    setTimeout(() => document.addEventListener("click", close), 0);
  }
}

function _promptNumber(label, value) {
  const raw = window.prompt(label, String(value ?? 0));
  if (raw === null) return null;
  const num = Number(raw);
  return Number.isFinite(num) && num >= 0 ? Math.floor(num) : 0;
}

function addRatePreset() {
  const name = window.prompt("Preset name");
  if (!name || !name.trim()) return;
  const tpm = _promptNumber("TPM", 0);
  if (tpm === null) return;
  const rpm = _promptNumber("RPM", 0);
  if (rpm === null) return;
  const rpd = _promptNumber("RPD", 0);
  if (rpd === null) return;
  _ratePresets.push({ name: name.trim(), tpm, rpm, rpd });
  _syncRatePresetSelect(name.trim());
  const select = document.getElementById("s-llm-rate-preset");
  if (select) select.value = name.trim();
  applyRatePreset(name.trim());
}

function editRatePreset() {
  const select = document.getElementById("s-llm-rate-preset");
  if (!select || select.value === RATE_PRESET_NONE) return;
  const preset = _ratePresets.find(p => p.name === select.value);
  if (!preset) return;
  const name = window.prompt("Preset name", preset.name);
  if (!name || !name.trim()) return;
  const tpm = _promptNumber("TPM", preset.tpm);
  if (tpm === null) return;
  const rpm = _promptNumber("RPM", preset.rpm);
  if (rpm === null) return;
  const rpd = _promptNumber("RPD", preset.rpd);
  if (rpd === null) return;
  preset.name = name.trim();
  preset.tpm = tpm;
  preset.rpm = rpm;
  preset.rpd = rpd;
  _syncRatePresetSelect(preset.name);
  if (select) select.value = preset.name;
  applyRatePreset(preset.name);
}

function removeRatePreset() {
  const select = document.getElementById("s-llm-rate-preset");
  if (!select || select.value === RATE_PRESET_NONE) return;
  const target = select.value;
  const ok = window.confirm(`Remove preset "${target}"?`);
  if (!ok) return;
  _ratePresets = _ratePresets.filter(p => p.name !== target);
  _syncRatePresetSelect(RATE_PRESET_NONE);
  select.value = RATE_PRESET_NONE;
  applyRatePreset(RATE_PRESET_NONE);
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

  data.llm_rate_presets = JSON.stringify(_ratePresets);

  try {
    await API.saveSettings(data);
    toast("Settings saved", "success");
  } catch (e) {
    toast(e.message, "error");
  }
}
