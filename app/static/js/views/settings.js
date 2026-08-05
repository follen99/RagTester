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

// Select usato SOLO dal menu "Manage" della libreria preset (Add/Edit/Remove),
// non per applicare valori a nessun campo: quello lo fa il select dentro il
// modale di un singolo modello-giudice (vedi _applyRatePresetToModal).
function _syncRatePresetSelect(current) {
  const select = document.getElementById("rl-manage-preset-select");
  if (!select) return;
  select.innerHTML = _renderRatePresetOptions(_ratePresets, current || RATE_PRESET_NONE);
}

// Applica un preset ai tre campi del modale «Rate limits» di un singolo
// modello-giudice (vedi openRateLimitsModal) — unico punto che scrive
// tpm/rpm/rpd, dato che ora non esiste più un set di campi globali.
function _applyRatePresetToModal(name) {
  const tpm = document.getElementById("rl-tpm");
  const rpm = document.getElementById("rl-rpm");
  const rpd = document.getElementById("rl-rpd");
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
          ${providers.map(p => {
            // n_keys > 1 => rotazione attiva (vedi generate_with_limits in
            // llm_client.py): il "+N" segnala a colpo d'occhio quali provider
            // stanno moltiplicando i rate limit, senza dover aprire Edit.
            const nKeys = (p.api_keys || []).length;
            const keyLabel = p.api_key ? esc(p.api_key) + (nKeys > 1 ? ` <span class="text-muted">(+${nKeys - 1})</span>` : "") : "—";
            return `
            <tr>
              <td>${esc(p.name)}</td>
              <td>${esc(PROVIDER_KIND_LABELS[p.kind] || p.kind)}</td>
              <td class="col-mono truncate" style="max-width:220px">${esc(p.base_url || "—")}</td>
              <td class="col-mono">${keyLabel}</td>
              <td class="btn-row" style="justify-content:flex-end">
                <button class="btn-secondary btn-sm" onclick="testProviderConnection(${p.id})">Test</button>
                <button class="btn-secondary btn-sm" onclick="openEditProviderModal(${p.id})">Edit</button>
                <button class="btn-danger btn-sm" onclick="deleteProviderConfirm(${p.id}, '${esc(p.name)}')">Delete</button>
              </td>
            </tr>
          `;
          }).join("")}
        </tbody>
      </table>
    </div>
  `;
}

function _renderModelAliasesTable(aliases) {
  if (!aliases.length) {
    return `<div class="text-muted" style="font-size:12px;margin-bottom:12px">Nessun override: tutte le identità sono derivate automaticamente dal nome.</div>`;
  }
  return `
    <div class="results-table-wrap" style="margin-bottom:12px">
      <table class="data-table">
        <thead><tr><th>Nome grezzo</th><th>Famiglia</th><th>Base ID</th><th>Variante</th><th></th></tr></thead>
        <tbody>
          ${aliases.map(a => `
            <tr>
              <td class="text-mono">${esc(a.raw_name)}</td>
              <td class="text-mono">${esc(a.family)}</td>
              <td class="text-mono">${esc(a.base_id)}</td>
              <td class="text-mono">${esc(a.variant || "—")}</td>
              <td class="btn-row" style="justify-content:flex-end">
                <button class="btn-danger btn-sm" onclick="deleteModelAliasConfirm('${esc(a.raw_name)}')">Delete</button>
              </td>
            </tr>
          `).join("")}
        </tbody>
      </table>
    </div>
  `;
}

async function openAddModelAliasModal() {
  openModal(`
    <div class="modal-title">Correggi identità modello</div>
    <div class="form-group">
      <label>Nome esatto (come compare in rag_model/judge_model)</label>
      <input id="ma-raw" class="form-control" placeholder="es. tripolskypetr/gemma4-uncensored-aggressive:latest" />
    </div>
    <div class="btn-row" style="margin-bottom:12px">
      <button class="btn-secondary btn-sm" onclick="_previewModelAlias()">Anteprima derivazione automatica</button>
    </div>
    <div id="ma-preview" class="text-muted" style="font-size:12px;margin-bottom:12px"></div>
    <div class="form-group">
      <label>Famiglia (lignaggio — usata per l'affinità 'family')</label>
      <input id="ma-family" class="form-control" placeholder="es. gemma4" />
    </div>
    <div class="form-group">
      <label>Base ID (famiglia+taglia+variante — usato per l'affinità 'self')</label>
      <input id="ma-base-id" class="form-control" placeholder="es. gemma4-na-uncensored" />
    </div>
    <div class="form-group">
      <label>Variante (opzionale)</label>
      <input id="ma-variant" class="form-control" placeholder="es. uncensored" />
    </div>
    <div class="btn-row">
      <button class="btn-primary" onclick="confirmAddModelAlias()">Salva</button>
      <button class="btn-secondary" onclick="closeModal()">Annulla</button>
    </div>
  `);
}

async function _previewModelAlias() {
  const raw = document.getElementById("ma-raw").value.trim();
  const el = document.getElementById("ma-preview");
  if (!raw) return;
  try {
    const res = await API.previewModelIdentity([raw]);
    const d = res[raw];
    el.innerHTML = `Derivato: famiglia=<b>${esc(d.family)}</b>, base_id=<b>${esc(d.base_id)}</b>, taglia=${d.size_b ?? "—"}, quant=${esc(d.quant || "—")}, variante=${esc(d.variant || "—")}`;
  } catch (e) { el.innerHTML = `Errore: ${esc(e.message)}`; }
}

async function confirmAddModelAlias() {
  const raw = document.getElementById("ma-raw").value.trim();
  const family = document.getElementById("ma-family").value.trim();
  const base_id = document.getElementById("ma-base-id").value.trim();
  const variant = document.getElementById("ma-variant").value.trim();
  if (!raw || !family || !base_id) {
    toast("Nome, famiglia e base ID sono obbligatori", "warning");
    return;
  }
  try {
    await API.upsertModelAlias(raw, { family, base_id, variant });
    toast("Identità salvata", "success");
    closeModal();
    await renderSettingsView();
  } catch (e) { toast(e.message, "error"); }
}

async function deleteModelAliasConfirm(rawName) {
  if (!window.confirm(`Rimuovere l'override per "${rawName}"? Tornerà alla derivazione automatica.`)) return;
  try {
    await API.deleteModelAlias(rawName);
    toast("Override rimosso", "info");
    await renderSettingsView();
  } catch (e) { toast(e.message, "error"); }
}

function _providerRoleOptions(providers, current) {
  const opts = [`<option value="" ${!current ? "selected" : ""}>(default — impostazioni sopra)</option>`];
  providers.forEach(p => {
    opts.push(`<option value="${p.id}" ${String(p.id) === String(current) ? "selected" : ""}>${esc(p.name)} (${esc(PROVIDER_KIND_LABELS[p.kind] || p.kind)})</option>`);
  });
  return opts.join("");
}

// ── Editor chiavi API (rotazione multi-chiave) ──────────────────────────────
// Stato locale del modale provider, riletto da/scritto su ogni input al
// volo (stesso pattern usato per _newCampaignSpecs in judges_campaign.js):
// {label, key, enabled}[]. `key` parte già mascherato per una chiave
// esistente non toccata dall'utente — il backend riconosce un valore
// mascherato ('*' presente) e non sovrascrive quello salvato a quella
// posizione (routes/providers.py::_merge_api_keys).
let _pfApiKeys = [];

function _renderApiKeysEditor() {
  const el = document.getElementById("pf-api-keys-editor");
  if (!el) return;
  el.innerHTML = _pfApiKeys.length
    ? _pfApiKeys.map((k, i) => `
        <div style="display:flex;gap:6px;align-items:center;margin-bottom:6px">
          <input type="checkbox" ${k.enabled ? "checked" : ""} title="Abilitata"
                 onchange="_pfApiKeys[${i}].enabled = this.checked" />
          <input class="form-control" style="flex:0 0 110px" placeholder="etichetta" value="${esc(k.label)}"
                 oninput="_pfApiKeys[${i}].label = this.value" />
          <input type="password" class="form-control" style="flex:1" value="${esc(k.key)}"
                 placeholder="chiave" oninput="_pfApiKeys[${i}].key = this.value" />
          <button class="btn-danger btn-sm" onclick="_removePfApiKey(${i})" title="Rimuovi">✕</button>
        </div>
      `).join("")
    : `<div class="text-muted" style="font-size:11px;margin-bottom:6px">Nessuna chiave configurata.</div>`;
}

function _addPfApiKey() {
  _pfApiKeys.push({ label: "", key: "", enabled: true });
  _renderApiKeysEditor();
}

function _removePfApiKey(i) {
  _pfApiKeys.splice(i, 1);
  _renderApiKeysEditor();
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
      <label>Chiavi API</label>
      <div id="pf-api-keys-editor"></div>
      <button class="btn-secondary btn-sm" onclick="_addPfApiKey()">+ Aggiungi chiave</button>
      <div class="text-muted" style="font-size:11px;margin-top:4px">
        Più chiavi abilitate ruotano automaticamente (round-robin) fra loro, moltiplicando anche i
        rate limit configurati sotto — utile per superare il tetto giornaliero di un singolo account
        gratuito. Lascia vuoto se il provider non richiede una chiave.
      </div>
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
  _pfApiKeys = [];
  openModal(_providerFormHtml(null));
  _renderApiKeysEditor();
}

async function openEditProviderModal(id) {
  try {
    const providers = await API.listProviders();
    const p = providers.find(x => x.id === id);
    if (!p) { toast("Provider non trovato", "error"); return; }
    // `key` parte dal valore MASCHERATO: se l'utente non lo tocca, il
    // backend lo riconosce ('*' presente) e preserva la chiave reale a
    // quella posizione — vedi _merge_api_keys.
    _pfApiKeys = (p.api_keys || []).map(k => ({ label: k.label, key: k.masked, enabled: k.enabled }));
    openModal(_providerFormHtml(p));
    _renderApiKeysEditor();
  } catch (e) {
    toast(e.message, "error");
  }
}

async function saveNewProvider() {
  const name = document.getElementById("pf-name").value.trim();
  const kind = document.getElementById("pf-kind").value;
  const base_url = document.getElementById("pf-base-url").value.trim();
  const models = document.getElementById("pf-models").value.split("\n").map(s => s.trim()).filter(Boolean);
  if (!name) { toast("Il nome è obbligatorio", "error"); return; }
  try {
    const payload = { name, kind, base_url, models };
    if (_pfApiKeys.length) payload.api_keys = _pfApiKeys;
    await API.createProvider(payload);
    closeModal();
    toast("Provider creato", "success");
    // I modelli appena dichiarati partono sempre senza rate limits (nessuna
    // riga in model_rate_limits finché non li si configura esplicitamente).
    if (models.length) {
      toast("I nuovi modelli non hanno rate limits: puoi impostarli in Impostazioni → Rate Limits", "info", 6000);
    }
    renderSettingsView();
  } catch (e) {
    toast(e.message, "error");
  }
}

async function saveProviderEdit(id) {
  const name = document.getElementById("pf-name").value.trim();
  const kind = document.getElementById("pf-kind").value;
  const base_url = document.getElementById("pf-base-url").value.trim();
  const models = document.getElementById("pf-models").value.split("\n").map(s => s.trim()).filter(Boolean);
  if (!name) { toast("Il nome è obbligatorio", "error"); return; }
  try {
    // Sempre inviato (anche vuoto = tutte le chiavi rimosse): il backend
    // fonde posizione per posizione, preservando ogni valore ancora
    // mascherato — vedi _merge_api_keys.
    const payload = { name, kind, base_url, models, api_keys: _pfApiKeys };
    await API.updateProvider(id, payload);
    closeModal();
    toast("Provider aggiornato", "success");
    if (models.length) {
      toast("Ricorda: i modelli senza rate limits configurati sono illimitati (Impostazioni → Rate Limits)", "info", 6000);
    }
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

  const [settings, providers, modelAliases] = await Promise.all([
    API.getSettings(),
    API.listProviders().catch(() => []),
    API.listModelAliases().catch(() => []),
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

      <!-- Identità dei modelli (services/model_identity.py) — override per la
           campagna di meta-valutazione (tab Giudici → Campagna): corregge
           l'euristica che deriva famiglia/base_id dal nome, usata per capire
           quando un giudice coincide (o è imparentato) con un generatore. -->
      <div class="settings-section">
        <div class="settings-section-title">Identità modelli</div>
        <div class="text-muted" style="margin-bottom:12px;font-size:12px">
          L'affinità giudice↔generatore della campagna di meta-valutazione si deriva automaticamente
          dal nome del modello (famiglia, taglia, variante). Se l'euristica sbaglia su un modello,
          correggila qui: da qui in poi verrà usata al posto della derivazione automatica.
        </div>
        ${_renderModelAliasesTable(modelAliases)}
        <div class="btn-row" style="margin-bottom:8px">
          <button class="btn-secondary btn-sm" onclick="openAddModelAliasModal()">+ Correggi identità</button>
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

      <!-- Rate limits (Fase 3: uno per singolo modello-giudice, non più un
           budget globale — vedi Provider LLM sopra per registrare provider/modelli) -->
      <div class="settings-section">
        <div class="settings-section-title">Rate Limits</div>
        <div class="text-muted" style="margin-bottom:12px;font-size:12px">
          Un modello senza limiti configurati è illimitato. Un giudice appena aggiunto
          parte sempre così: imposta qui TPM/RPM/RPD se il suo provider ne richiede.
        </div>
        <div class="settings-row">
          <label>PRESET LIBRARY</label>
          <select id="rl-manage-preset-select" class="form-control">
            ${_renderRatePresetOptions(_ratePresets, RATE_PRESET_NONE)}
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
        <div class="text-muted" style="margin:-4px 0 12px;font-size:11px">
          I preset sono combinazioni TPM/RPM/RPD salvate con un nome (es. il piano gratuito
          di un provider): servono a compilare in un click i 3 campi nel popup ⚙ di un
          modello, invece di ricordarne a memoria i numeri ogni volta che ne aggiungi uno
          nuovo sullo stesso piano. Gestiscili qui, applicali dal popup di ogni modello sotto.
        </div>
        <div id="rate-limits-table-wrap">
          <div class="text-muted" style="font-size:12px">Caricamento…</div>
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
  _initRateLimitsSection();
}

// ── Rate limits per modello-giudice (Fase 3) ──────────────────────────────────

let _rateLimitsCache = [];

async function _loadRateLimits() {
  try {
    _rateLimitsCache = await API.listRateLimits();
  } catch (e) {
    _rateLimitsCache = [];
  }
  return _rateLimitsCache;
}

async function _initRateLimitsSection() {
  const wrap = document.getElementById("rate-limits-table-wrap");
  if (!wrap) return;
  const rows = await _loadRateLimits();
  wrap.innerHTML = _renderRateLimitsSection(rows);
}

async function _refreshRateLimitsSection() {
  const wrap = document.getElementById("rate-limits-table-wrap");
  if (!wrap) return;
  const rows = await _loadRateLimits();
  wrap.innerHTML = _renderRateLimitsSection(rows);
}

// TPM/RPM/RPD in una sola colonna: la pagina Impostazioni è vincolata a
// max-width:600px (.settings-layout in main.css) — troppe colonne numeriche
// in quello spazio si accavallavano ed erano a malapena leggibili/cliccabili
// (bug riportato dall'utente: lista "glitchata", bottone irraggiungibile).
function _formatRateLimits(r) {
  if (!r.has_limits) return '<span class="text-muted">nessun limite</span>';
  const parts = [];
  if (r.tpm > 0) parts.push(`${r.tpm.toLocaleString()} tpm`);
  if (r.rpm > 0) parts.push(`${r.rpm} rpm`);
  if (r.rpd > 0) parts.push(`${r.rpd} rpd`);
  let text = parts.join(" · ");
  // Con la rotazione multi-chiave attiva (n_keys >= 2) il valore configurato
  // resta PER CHIAVE — l'aggregato effettivo è ×n_keys, calcolato lato
  // backend (list_rate_limits). Senza questo indicatore, "500 rpd" in
  // tabella non spiegherebbe perché la campagna ne sta consentendo 1500.
  if (r.n_keys >= 2) {
    text += ` <span class="text-muted" title="Limite per chiave — effettivo ×${r.n_keys}">(×${r.n_keys} chiavi)</span>`;
  }
  return text;
}

// I risultati arrivano già ordinati per provider_label dal backend
// (_list_judge_usable_scopes), quindi righe dello stesso provider sono
// sempre contigue: basta accumulare per etichetta, senza riordinare.
function _groupRateLimitRows(rows) {
  const groups = [];
  const byLabel = new Map();
  for (const r of rows) {
    let g = byLabel.get(r.provider_label);
    if (!g) {
      g = { label: r.provider_label, rows: [] };
      byLabel.set(r.provider_label, g);
      groups.push(g);
    }
    g.rows.push(r);
  }
  return groups;
}

function _renderRateLimitsSection(rows) {
  if (!rows.length) {
    return `<div class="text-muted" style="font-size:12px">Nessun modello-giudice configurato: aggiungine uno in «Provider LLM» sopra, oppure imposta un modello di default per Ollama/Google.</div>`;
  }
  // Un gruppo per provider, collassabile: stesso pattern (nessuna classe CSS
  // nuova, solo stile inline + toggle diretto del display) usato per
  // «Retrieved Contexts» nel dettaglio dei risultati (runs.js).
  return _groupRateLimitRows(rows).map(g => `
    <div style="margin-bottom:10px">
      <div style="display:flex;align-items:center;gap:8px;cursor:pointer;user-select:none;padding:6px 0;border-bottom:1px solid var(--border)"
           onclick="const b=this.nextElementSibling; const i=this.querySelector('.rl-caret'); if(b.style.display==='none'){b.style.display='block';i.style.transform='rotate(180deg)';}else{b.style.display='none';i.style.transform='rotate(0deg)';}">
        <svg class="rl-caret" width="10" height="10" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3" style="transition:transform .15s;transform:rotate(180deg);flex-shrink:0"><polyline points="6 9 12 15 18 9"/></svg>
        <b style="font-size:12px">${esc(g.label)}</b>
        <span class="text-muted" style="font-size:11px;margin-left:auto">${g.rows.length} modell${g.rows.length === 1 ? "o" : "i"}</span>
      </div>
      <div style="display:block">
        <div class="results-table-wrap">
          <table class="data-table">
            <thead><tr><th>Modello</th><th>Limiti</th><th>Oggi</th><th></th></tr></thead>
            <tbody>
              ${g.rows.map(r => `
                <tr>
                  <td class="col-mono">
                    <span class="truncate" style="display:block;max-width:200px" title="${esc(r.model)}">${esc(r.model)}</span>
                    ${r.cooldown_seconds > 0 ? `<span class="text-muted" style="font-size:10px;color:var(--yellow)" title="Respinto per quota: escluso dalla rotazione ancora per un po', non fino a mezzanotte">⏸ raffreddamento ${r.cooldown_seconds}s</span>` : ""}
                  </td>
                  <td style="font-size:12px;white-space:nowrap">${_formatRateLimits(r)}</td>
                  <td class="text-mono" style="font-size:11px;white-space:nowrap">${r.usage.requests}${(r.effective_rpd ?? r.rpd) > 0 ? `/${r.effective_rpd ?? r.rpd}` : ""} req</td>
                  <td><button class="btn-secondary btn-sm" onclick="openRateLimitsModal('${esc(r.scope_key)}')" title="Configura rate limits">⚙</button></td>
                </tr>
              `).join("")}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  `).join("");
}

async function openRateLimitsModal(scopeKey) {
  let row = _rateLimitsCache.find(r => r.scope_key === scopeKey);
  if (!row) {
    await _loadRateLimits();
    row = _rateLimitsCache.find(r => r.scope_key === scopeKey);
  }
  if (!row) {
    toast("Modello non trovato: la lista potrebbe essere cambiata, riprova", "error");
    return;
  }

  const isMultiKey = row.n_keys >= 2;
  // Con la rotazione attiva il valore che si configura qui resta quello PER
  // CHIAVE (model_rate_limits non cambia significato — vedi
  // generate_with_limits in llm_client.py): alzarlo a mano per ottenere
  // l'aggregato farebbe perdere la contabilità per chiave che il provider
  // stesso applica. L'aggregato e il dettaglio per chiave sono qui solo
  // mostrati, calcolati lato backend.
  const multiKeyInfo = isMultiKey ? `
    <div class="text-muted" style="font-size:12px;margin:4px 0 12px">
      <b>${row.n_keys} chiavi attive</b> — i valori qui sotto sono PER CHIAVE.
      Effettivo: ${[
        row.effective_tpm > 0 ? `${row.effective_tpm.toLocaleString()} tpm` : "",
        row.effective_rpm > 0 ? `${row.effective_rpm} rpm` : "",
        row.effective_rpd > 0 ? `${row.effective_rpd} rpd` : "",
      ].filter(Boolean).join(" · ") || "nessun limite"}.
      <div style="margin-top:6px">
        ${(row.per_key_usage || []).map(k => `
          <div>${esc(k.label || "(senza etichetta)")}: ${k.requests} richieste · ${(k.tokens || 0).toLocaleString()} token
            ${k.cooldown_seconds > 0 ? `<span style="color:var(--yellow)">— in raffreddamento ${k.cooldown_seconds}s</span>` : ""}
          </div>
        `).join("")}
      </div>
    </div>
  ` : "";

  openModal(`
    <div class="modal-title">Rate limits</div>
    <div style="font-size:13px;margin-bottom:16px">
      <b>${esc(row.provider_label)}</b> — <span class="col-mono">${esc(row.model)}</span>
    </div>
    <div class="text-muted" style="font-size:12px;margin-bottom:12px">
      0 = nessun limite. Un modello senza limiti configurati è illimitato.
    </div>
    ${multiKeyInfo}
    <div class="form-group">
      <label>Preset</label>
      <select id="rl-preset-select" class="form-control" onchange="_applyRatePresetToModal(this.value)">
        ${_renderRatePresetOptions(_ratePresets, RATE_PRESET_NONE)}
      </select>
    </div>
    <div class="form-group">
      <label>TPM${isMultiKey ? " (per chiave)" : ""}</label>
      <input id="rl-tpm" type="number" min="0" class="form-control" value="${row.tpm || 0}" />
    </div>
    <div class="form-group">
      <label>RPM${isMultiKey ? " (per chiave)" : ""}</label>
      <input id="rl-rpm" type="number" min="0" class="form-control" value="${row.rpm || 0}" />
    </div>
    <div class="form-group">
      <label>RPD${isMultiKey ? " (per chiave)" : ""}</label>
      <input id="rl-rpd" type="number" min="0" class="form-control" value="${row.rpd || 0}" />
    </div>
    <div class="text-muted" style="font-size:12px;margin:8px 0 16px">
      Oggi: ${row.usage.requests} richieste · ${(row.usage.tokens || 0).toLocaleString()} token
      <button class="btn-secondary btn-sm" style="margin-left:8px" onclick="resetRateLimitUsageConfirm('${esc(scopeKey)}')">Azzera contatore di oggi</button>
    </div>
    <div class="btn-row">
      <button class="btn-primary" onclick="saveRateLimitModal('${esc(scopeKey)}')">Salva</button>
      <button class="btn-secondary" onclick="closeModal()">Annulla</button>
    </div>
  `);
}

async function saveRateLimitModal(scopeKey) {
  const tpm = Number(document.getElementById("rl-tpm")?.value) || 0;
  const rpm = Number(document.getElementById("rl-rpm")?.value) || 0;
  const rpd = Number(document.getElementById("rl-rpd")?.value) || 0;
  try {
    await API.saveRateLimits(scopeKey, { tpm, rpm, rpd });
    closeModal();
    toast(tpm || rpm || rpd ? "Rate limits salvati" : "Rate limits rimossi: modello illimitato", "success");
    await _refreshRateLimitsSection();
  } catch (e) {
    toast(e.message, "error");
  }
}

async function resetRateLimitUsageConfirm(scopeKey) {
  try {
    await API.resetRateLimitUsage(scopeKey);
    toast("Contatore di oggi azzerato", "success");
    closeModal();
    await _refreshRateLimitsSection();
  } catch (e) {
    toast(e.message, "error");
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
}

function editRatePreset() {
  const select = document.getElementById("rl-manage-preset-select");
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
}

function removeRatePreset() {
  const select = document.getElementById("rl-manage-preset-select");
  if (!select || select.value === RATE_PRESET_NONE) return;
  const target = select.value;
  const ok = window.confirm(`Remove preset "${target}"?`);
  if (!ok) return;
  _ratePresets = _ratePresets.filter(p => p.name !== target);
  _syncRatePresetSelect(RATE_PRESET_NONE);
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
