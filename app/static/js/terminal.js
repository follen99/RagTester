/**
 * terminal.js — Floating log terminal for RagTester
 *
 * Mounts a floating button (bottom-right) that opens/closes an overlay
 * terminal showing real-time backend logs via polling /api/logs/.
 *
 * Usage: include this file in the HTML — it self-initialises on DOMContentLoaded.
 */

(function () {
    "use strict";

    // ── Constants ──────────────────────────────────────────────────────────────
    const POLL_INTERVAL_ACTIVE = 1200;   // ms while terminal is open
    const POLL_INTERVAL_IDLE = 5000;   // ms while terminal is closed (badge update)
    const MAX_DOM_LINES = 300;    // max <div> lines kept in DOM
    const FETCH_LIMIT = 100;    // entries per poll

    const LEVEL_CLASS = {
        DEBUG: "log-debug",
        INFO: "log-info",
        WARNING: "log-warn",
        ERROR: "log-error",
        CRITICAL: "log-error",
    };

    // Loggers that are interesting enough to show a badge even when closed
    const BADGE_LEVELS = new Set(["WARNING", "ERROR", "CRITICAL"]);

    // ── State ──────────────────────────────────────────────────────────────────
    let _lastSeq = 0;
    let _open = false;
    let _pollHandle = null;
    let _unreadBadge = 0;
    let _autoScroll = true;
    let _filter = "ALL";  // ALL | INFO | WARNING | ERROR

    // Contatori incrementali per _updateCount(): evitano due querySelectorAll
    // sull'intero body ad ogni append (fino a 300 righe, ad ogni tick di poll).
    let _totalLines = 0;
    const _countsByLevel = { DEBUG: 0, INFO: 0, WARNING: 0, ERROR: 0, CRITICAL: 0 };

    // ── DOM refs (populated in _mount) ────────────────────────────────────────
    let _fab, _badge, _panel, _body, _filterBtns, _clearBtn, _closeBtn, _scrollLockBtn;

    // ── CSS injection ──────────────────────────────────────────────────────────
    function _injectStyles() {
        if (document.getElementById("rt-terminal-styles")) return;
        const s = document.createElement("style");
        s.id = "rt-terminal-styles";
        s.textContent = `
      /* ── FAB ── */
      #rt-fab {
        position: fixed;
        bottom: 24px;
        right: 24px;
        z-index: 9000;
        width: 44px;
        height: 44px;
        border-radius: 50%;
        background: var(--bg-2, #1e1e2e);
        border: 1.5px solid var(--border, #333);
        color: var(--text-muted, #aaa);
        cursor: pointer;
        display: flex;
        align-items: center;
        justify-content: center;
        box-shadow: 0 4px 16px rgba(0,0,0,.35);
        transition: transform .15s, box-shadow .15s, background .15s;
        flex-shrink: 0;
      }
      #rt-fab:hover {
        background: var(--bg-3, #2a2a3e);
        box-shadow: 0 6px 20px rgba(0,0,0,.45);
        transform: translateY(-2px);
        color: var(--text, #eee);
      }
      #rt-fab.rt-open {
        background: var(--accent, #6366f1);
        border-color: var(--accent, #6366f1);
        color: #fff;
        box-shadow: 0 4px 18px rgba(99,102,241,.5);
      }
      #rt-fab-badge {
        position: absolute;
        top: -4px;
        right: -4px;
        min-width: 16px;
        height: 16px;
        border-radius: 8px;
        background: var(--red, #ef4444);
        color: #fff;
        font-size: 9px;
        font-weight: 700;
        display: none;
        align-items: center;
        justify-content: center;
        padding: 0 3px;
        line-height: 1;
        font-family: var(--mono, monospace);
      }
      #rt-fab-badge.visible { display: flex; }

      /* ── Panel ── */
      #rt-panel {
        position: fixed;
        bottom: 80px;
        right: 24px;
        z-index: 8999;
        width: 680px;
        max-width: calc(100vw - 48px);
        height: 380px;
        background: var(--bg-1, #111);
        border: 1.5px solid var(--border, #2a2a2a);
        border-radius: 10px;
        display: none;
        flex-direction: column;
        box-shadow: 0 12px 40px rgba(0,0,0,.55);
        font-family: var(--mono, 'JetBrains Mono', 'Fira Code', monospace);
        font-size: 11.5px;
        overflow: hidden;
        transition: opacity .15s, transform .15s;
        transform-origin: bottom right;
      }
      #rt-panel.rt-visible {
        display: flex;
        animation: rt-pop-in .15s ease-out;
      }
      @keyframes rt-pop-in {
        from { opacity: 0; transform: scale(.96) translateY(6px); }
        to   { opacity: 1; transform: scale(1)  translateY(0);    }
      }

      /* ── Panel header ── */
      #rt-header {
        display: flex;
        align-items: center;
        gap: 6px;
        padding: 7px 10px;
        border-bottom: 1px solid var(--border, #2a2a2a);
        background: var(--bg-2, #1a1a2e);
        flex-shrink: 0;
        user-select: none;
      }
      #rt-title {
        font-size: 11px;
        font-weight: 600;
        color: var(--text-muted, #888);
        letter-spacing: .06em;
        text-transform: uppercase;
        flex: 1;
        display: flex;
        align-items: center;
        gap: 6px;
      }
      #rt-title svg { opacity: .6; }
      .rt-dot {
        width: 6px; height: 6px; border-radius: 50%;
        background: var(--green, #22c55e);
        animation: rt-pulse 2s infinite;
        flex-shrink: 0;
      }
      .rt-dot.idle { background: var(--text-muted, #555); animation: none; }
      @keyframes rt-pulse {
        0%, 100% { opacity: 1; } 50% { opacity: .3; }
      }

      /* ── Filter buttons ── */
      .rt-filter-btn {
        padding: 2px 7px;
        border-radius: 4px;
        border: 1px solid var(--border, #333);
        background: transparent;
        color: var(--text-muted, #888);
        font-size: 9.5px;
        font-weight: 600;
        font-family: var(--mono, monospace);
        cursor: pointer;
        letter-spacing: .04em;
        transition: background .1s, color .1s, border-color .1s;
      }
      .rt-filter-btn:hover { border-color: var(--text-muted, #666); color: var(--text, #ccc); }
      .rt-filter-btn.active {
        background: var(--accent, #6366f1);
        border-color: var(--accent, #6366f1);
        color: #fff;
      }
      .rt-icon-btn {
        width: 24px; height: 24px;
        border-radius: 4px;
        border: 1px solid var(--border, #333);
        background: transparent;
        color: var(--text-muted, #888);
        cursor: pointer;
        display: flex; align-items: center; justify-content: center;
        transition: background .1s, color .1s;
        flex-shrink: 0;
      }
      .rt-icon-btn:hover { background: var(--bg-3, #222); color: var(--text, #ccc); }
      .rt-icon-btn.active { color: var(--accent, #6366f1); border-color: var(--accent, #6366f1); }

      /* ── Log body ── */
      #rt-body {
        flex: 1;
        overflow-y: auto;
        padding: 6px 0;
        scroll-behavior: smooth;
      }
      #rt-body::-webkit-scrollbar { width: 5px; }
      #rt-body::-webkit-scrollbar-track { background: transparent; }
      #rt-body::-webkit-scrollbar-thumb { background: var(--border, #333); border-radius: 3px; }

      /* ── Log lines ── */
      .rt-line {
        display: flex;
        align-items: baseline;
        gap: 0;
        padding: 1px 10px;
        line-height: 1.5;
        border-left: 2px solid transparent;
        transition: background .08s;
      }
      .rt-line:hover { background: rgba(255,255,255,.03); }
      .rt-ts {
        color: var(--text-3, #555);
        font-size: 10px;
        flex-shrink: 0;
        min-width: 80px;
      }
      .rt-logger {
        color: var(--text-muted, #666);
        font-size: 10px;
        flex-shrink: 0;
        min-width: 100px;
        max-width: 100px;
        overflow: hidden;
        text-overflow: ellipsis;
        white-space: nowrap;
        padding-right: 6px;
      }
      .rt-msg {
        color: var(--text, #ccc);
        white-space: pre-wrap;
        word-break: break-all;
        flex: 1;
      }

      /* Level colours */
      .log-debug  { border-left-color: transparent; }
      .log-debug .rt-msg { color: var(--text-3, #555); }
      .log-info   { border-left-color: transparent; }
      .log-info .rt-msg { color: var(--text, #ccc); }
      .log-warn   { border-left-color: var(--yellow, #f59e0b); background: rgba(245,158,11,.04); }
      .log-warn .rt-msg { color: var(--yellow, #f59e0b); }
      .log-error  { border-left-color: var(--red, #ef4444); background: rgba(239,68,68,.06); }
      .log-error .rt-msg { color: var(--red, #ef4444); }

      /* ── Empty state ── */
      #rt-empty {
        display: flex;
        flex-direction: column;
        align-items: center;
        justify-content: center;
        height: 100%;
        color: var(--text-3, #444);
        font-size: 11px;
        gap: 8px;
        pointer-events: none;
      }

      /* ── Footer ── */
      #rt-footer {
        padding: 4px 10px;
        border-top: 1px solid var(--border, #2a2a2a);
        background: var(--bg-2, #1a1a2e);
        font-size: 9.5px;
        color: var(--text-3, #555);
        display: flex;
        align-items: center;
        gap: 8px;
        flex-shrink: 0;
      }
      #rt-count { flex: 1; }

      /* ── Filtro via CSS: una sola classe sul contenitore invece di un
         classList.toggle per riga ad ogni append (O(1) invece di O(n),
         importante col volume di log alto durante un Evaluate). ── */
      #rt-body.rt-filter-info [data-level="DEBUG"] { display: none; }
      #rt-body.rt-filter-warning [data-level="DEBUG"],
      #rt-body.rt-filter-warning [data-level="INFO"] { display: none; }
      #rt-body.rt-filter-error [data-level="DEBUG"],
      #rt-body.rt-filter-error [data-level="INFO"],
      #rt-body.rt-filter-error [data-level="WARNING"] { display: none; }
    `;
        document.head.appendChild(s);
    }

    // ── DOM construction ───────────────────────────────────────────────────────
    function _mount() {
        _injectStyles();

        // FAB button
        _fab = document.createElement("button");
        _fab.id = "rt-fab";
        _fab.title = "Log terminal";
        _fab.innerHTML = `
      <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
        <polyline points="4 17 10 11 4 5"/><line x1="12" y1="19" x2="20" y2="19"/>
      </svg>
      <span id="rt-fab-badge"></span>
    `;
        _badge = _fab.querySelector("#rt-fab-badge");
        _fab.addEventListener("click", _toggle);
        document.body.appendChild(_fab);

        // Panel
        _panel = document.createElement("div");
        _panel.id = "rt-panel";
        _panel.innerHTML = `
      <div id="rt-header">
        <div id="rt-title">
          <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5"><polyline points="4 17 10 11 4 5"/><line x1="12" y1="19" x2="20" y2="19"/></svg>
          Log Terminal
          <span class="rt-dot idle" id="rt-dot"></span>
        </div>
        <button class="rt-filter-btn active" data-filter="ALL">ALL</button>
        <button class="rt-filter-btn" data-filter="INFO">INFO</button>
        <button class="rt-filter-btn" data-filter="WARNING">WARN</button>
        <button class="rt-filter-btn" data-filter="ERROR">ERR</button>
        <button class="rt-icon-btn" id="rt-scroll-lock" title="Auto-scroll">
          <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5"><line x1="12" y1="5" x2="12" y2="19"/><polyline points="19 12 12 19 5 12"/></svg>
        </button>
        <button class="rt-icon-btn" id="rt-clear" title="Clear">
          <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5"><polyline points="3 6 5 6 21 6"/><path d="M19 6l-1 14H6L5 6"/><path d="M10 11v6M14 11v6"/><path d="M9 6V4h6v2"/></svg>
        </button>
        <button class="rt-icon-btn" id="rt-close" title="Close">
          <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>
        </button>
      </div>
      <div id="rt-body">
        <div id="rt-empty">
          <svg width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" opacity=".3"><polyline points="4 17 10 11 4 5"/><line x1="12" y1="19" x2="20" y2="19"/></svg>
          In attesa di log…
        </div>
      </div>
      <div id="rt-footer">
        <span id="rt-count">0 righe</span>
        <span>polling ogni ${POLL_INTERVAL_ACTIVE / 1000}s</span>
      </div>
    `;
        document.body.appendChild(_panel);

        _body = _panel.querySelector("#rt-body");
        _clearBtn = _panel.querySelector("#rt-clear");
        _closeBtn = _panel.querySelector("#rt-close");
        _scrollLockBtn = _panel.querySelector("#rt-scroll-lock");
        _filterBtns = _panel.querySelectorAll(".rt-filter-btn");

        _filterBtns.forEach(btn => {
            btn.addEventListener("click", () => {
                _filter = btn.dataset.filter;
                _filterBtns.forEach(b => b.classList.toggle("active", b === btn));
                _applyFilter();
            });
        });

        _clearBtn.addEventListener("click", _clear);
        _closeBtn.addEventListener("click", _close);
        _scrollLockBtn.addEventListener("click", () => {
            _autoScroll = !_autoScroll;
            _scrollLockBtn.classList.toggle("active", _autoScroll);
        });

        // Start with auto-scroll active
        _scrollLockBtn.classList.add("active");

        // Detect manual scroll up → disable auto-scroll
        _body.addEventListener("scroll", () => {
            const atBottom = _body.scrollHeight - _body.scrollTop - _body.clientHeight < 30;
            if (!atBottom && _autoScroll) {
                _autoScroll = false;
                _scrollLockBtn.classList.remove("active");
            }
        });
    }

    // ── Open / Close ───────────────────────────────────────────────────────────
    function _toggle() { _open ? _close() : _open_panel(); }

    function _open_panel() {
        _open = true;
        _panel.classList.add("rt-visible");
        _fab.classList.add("rt-open");
        _unreadBadge = 0;
        _badge.classList.remove("visible");
        _restartPoll(POLL_INTERVAL_ACTIVE);
        if (_autoScroll) _scrollToBottom();
    }

    function _close() {
        _open = false;
        _panel.classList.remove("rt-visible");
        _fab.classList.remove("rt-open");
        _restartPoll(POLL_INTERVAL_IDLE);
    }

    // ── Polling ────────────────────────────────────────────────────────────────
    function _restartPoll(intervalMs) {
        if (_pollHandle) clearTimeout(_pollHandle);
        _tick(intervalMs);
    }

    async function _tick(intervalMs) {
        try {
            const res = await fetch(`/api/logs/?since=${_lastSeq}&limit=${FETCH_LIMIT}`);
            if (res.ok) {
                const data = await res.json();
                _lastSeq = data.last_seq ?? _lastSeq;
                if (data.entries && data.entries.length > 0) {
                    _appendEntries(data.entries);
                }
                _setDot(true);
            }
        } catch (_) {
            _setDot(false);
        }
        _pollHandle = setTimeout(() => _tick(intervalMs), intervalMs);
    }

    function _setDot(active) {
        const dot = _panel.querySelector("#rt-dot");
        if (dot) dot.classList.toggle("idle", !active);
    }

    // ── Rendering ─────────────────────────────────────────────────────────────
    function _appendEntries(entries) {
        const empty = _panel.querySelector("#rt-empty");
        if (empty) empty.remove();

        const frag = document.createDocumentFragment();
        for (const e of entries) {
            const line = _buildLine(e);
            frag.appendChild(line);
            _totalLines++;
            _countsByLevel[e.level] = (_countsByLevel[e.level] || 0) + 1;

            // Badge for errors/warnings while closed
            if (!_open && BADGE_LEVELS.has(e.level)) {
                _unreadBadge++;
                _badge.textContent = _unreadBadge > 99 ? "99+" : String(_unreadBadge);
                _badge.classList.add("visible");
            }
        }

        // Trim old lines to avoid unbounded DOM growth
        while (_body.children.length > MAX_DOM_LINES) {
            const removed = _body.firstChild;
            const level = removed.dataset.level;
            if (level && _countsByLevel[level] > 0) _countsByLevel[level]--;
            _totalLines--;
            _body.removeChild(removed);
        }

        // Visibilità già gestita dal CSS via la classe rt-filter-* sul body
        // (vedi _applyFilter): non serve toccare le righe appena aggiunte.
        _body.appendChild(frag);
        _updateCount();

        if (_open && _autoScroll) _scrollToBottom();
    }

    function _buildLine(e) {
        const div = document.createElement("div");
        const cls = LEVEL_CLASS[e.level] || "log-info";
        div.className = `rt-line ${cls}`;
        div.dataset.level = e.level;

        // Sanitize message
        const msg = String(e.msg || "").replace(/</g, "&lt;").replace(/>/g, "&gt;");
        const logger = String(e.logger || "").replace(/</g, "&lt;");

        div.innerHTML = `
      <span class="rt-ts">${e.ts_str || ""}&nbsp;</span>
      <span class="rt-logger" title="${logger}">[${logger}]&nbsp;</span>
      <span class="rt-msg">${msg}</span>
    `;
        return div;
    }

    function _applyFilter() {
        // Una sola classe sul contenitore: la regola CSS iniettata da
        // _injectStyles() nasconde le righe pertinenti, comprese quelle
        // aggiunte DOPO questo cambio filtro — niente da toccare per riga.
        _body.classList.remove("rt-filter-info", "rt-filter-warning", "rt-filter-error");
        if (_filter === "INFO") _body.classList.add("rt-filter-info");
        else if (_filter === "WARNING") _body.classList.add("rt-filter-warning");
        else if (_filter === "ERROR") _body.classList.add("rt-filter-error");
        _updateCount();
    }

    function _visibleCountForFilter() {
        if (_filter === "INFO") return _totalLines - _countsByLevel.DEBUG;
        if (_filter === "WARNING") return _totalLines - _countsByLevel.DEBUG - _countsByLevel.INFO;
        if (_filter === "ERROR") return _countsByLevel.ERROR + _countsByLevel.CRITICAL;
        return _totalLines;
    }

    function _updateCount() {
        const el = _panel.querySelector("#rt-count");
        if (!el) return;
        const total = _totalLines;
        const visible = _visibleCountForFilter();
        el.textContent = total === visible ? `${total} righe` : `${visible}/${total} righe`;
    }

    function _scrollToBottom() {
        _body.scrollTop = _body.scrollHeight;
    }

    function _clear() {
        _body.innerHTML = `
      <div id="rt-empty">
        <svg width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" opacity=".3"><polyline points="4 17 10 11 4 5"/><line x1="12" y1="19" x2="20" y2="19"/></svg>
        Terminale pulito
      </div>
    `;
        _totalLines = 0;
        Object.keys(_countsByLevel).forEach(k => { _countsByLevel[k] = 0; });
        _updateCount();
    }

    // ── Init ───────────────────────────────────────────────────────────────────
    function _init() {
        _mount();
        // Start idle polling immediately to track errors in background
        _restartPoll(POLL_INTERVAL_IDLE);
    }

    if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", _init);
    } else {
        _init();
    }
})();