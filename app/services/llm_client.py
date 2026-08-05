"""
LLM client abstraction.
Supports: Ollama (local) and Google Gemini (cloud).
Provider and model are resolved at call time from settings.
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import os
import re
import threading
import time
from datetime import datetime, timedelta, timezone
from typing import Any

import httpx

logger = logging.getLogger(__name__)

# Alcuni modelli reasoning dietro un endpoint OpenAI-compatible (es. deepseek-r1)
# anteponono il proprio ragionamento al testo richiesto, dentro un tag inline
# (<think>, <thinking> o <reasoning>). Senza rimuoverlo, _extract_json
# (evaluator.py) vedrebbe il ragionamento prima del JSON e fallirebbe se il
# JSON non è l'ultimo blocco {} del testo.
_THINK_TAG_RE = re.compile(r"<(think|thinking|reasoning)>.*?</\1>", re.DOTALL | re.IGNORECASE)
# Tag di apertura senza chiusura: output troncato a metà ragionamento (budget
# di output esaurito prima che il modello emetta </think>). In questo caso
# TUTTO ciò che segue il tag è ragionamento, non testo utile.
_THINK_TAG_UNCLOSED_RE = re.compile(r"<(think|thinking|reasoning)>.*", re.DOTALL | re.IGNORECASE)


def _strip_reasoning(text: str | None) -> str:
    if not text:
        return text or ""
    stripped = _THINK_TAG_RE.sub("", text).strip()
    if stripped:
        return stripped
    # Nessun testo residuo dopo aver rimosso i blocchi chiusi: prova a togliere
    # anche un tag di apertura rimasto senza chiusura, per non perdere testo
    # utile che eventualmente lo precede.
    return _THINK_TAG_UNCLOSED_RE.sub("", text).strip()


def _coalesce_reasoning(primary: str | None, reasoning: str | None, *, model: str) -> str:
    """
    Alcuni modelli 'thinking' — locali via Ollama o cloud dietro un endpoint
    OpenAI-compatible/Gemini — espongono il proprio ragionamento in un CAMPO
    separato dalla risposta primaria (es. Ollama `thinking`, Gemini `part.thought`,
    la convenzione `reasoning_content` di DeepSeek/vLLM/OpenRouter), invece che
    inline nel testo. Se il budget di output si esaurisce durante il
    ragionamento, il campo primario resta vuoto e il giudice risulterebbe con
    `raw_response` vuoto e punteggio -1 su ogni item — un fallimento del
    client che legge il campo sbagliato, non del modello.

    Nessun controllo sul nome del modello: si applica a qualunque provider che
    esponga un canale di ragionamento separato, presente o futuro.
    """
    primary_clean = _strip_reasoning(primary)
    if primary_clean:
        return primary_clean
    reasoning_clean = _strip_reasoning(reasoning)
    if reasoning_clean:
        logger.warning(
            "Risposta primaria vuota da '%s': JSON recuperato dal canale di ragionamento.",
            model,
        )
        return reasoning_clean
    return primary_clean

# ── Ollama context-window management ─────────────────────────────────────────
# Read once at import time; override via .env.
# OLLAMA_MAX_CTX:        hard ceiling on num_ctx sent to Ollama (default 32768).
# OLLAMA_HEADROOM_PCT:   fraction reserved for model reasoning + output (default 0.25 = 25%).
#                        Usable input = MAX_CTX * (1 - HEADROOM_PCT).
_OLLAMA_MAX_CTX: int = int(os.getenv("OLLAMA_MAX_CTX", "32768"))
_OLLAMA_HEADROOM_PCT: float = float(os.getenv("OLLAMA_HEADROOM_PCT", "0.25"))
_CHARS_PER_TOKEN: int = 4  # rough approximation

# Hard ceiling on how long a single call may sit in the rate limiter before
# giving up with a clear error. Without it an exhausted per-day quota parks the
# worker for hours in total silence — see doc/patch.md section G3.
_MAX_RATE_WAIT_SEC: float = float(os.getenv("LLM_MAX_WAIT_SEC", "300"))


def _char_budget() -> int:
    """Maximum characters we can put in the prompt (input-only, excl. headroom)."""
    usable_tokens = int(_OLLAMA_MAX_CTX * (1.0 - _OLLAMA_HEADROOM_PCT))
    return usable_tokens * _CHARS_PER_TOKEN


def _count_chars(text: str | None) -> int:
    return len(text) if text else 0


def _tokens_for_chars(n_chars: int) -> int:
    """Rough token estimate from character count."""
    return max(1, n_chars // _CHARS_PER_TOKEN)


def _fit_prompt(prompt: str) -> tuple[str, int]:
    """
    If prompt fits within budget: return (prompt, num_ctx_needed).
    Otherwise: truncate intelligently and return (truncated_prompt, _OLLAMA_MAX_CTX).

    num_ctx is always set explicitly so Ollama never uses a stale cached value.
    Formula: num_ctx = ceil(prompt_tokens / (1 - HEADROOM_PCT)), capped at MAX_CTX.

    Truncation strategy (priority order — higher = never truncated):
      1. Everything above RETRIEVED CONTEXTS section (query, answers, etc.)
      2. Context document blocks — truncated proportionally from the start
         (RAG systems put most relevant content first).
    """
    budget = _char_budget()

    if len(prompt) <= budget:
        # Fits comfortably — compute exact num_ctx needed
        prompt_tokens = _tokens_for_chars(len(prompt))
        # Add headroom so the model can actually generate a response
        num_ctx = int(prompt_tokens / (1.0 - _OLLAMA_HEADROOM_PCT)) + 512
        num_ctx = max(4096, min(num_ctx, _OLLAMA_MAX_CTX))
        return prompt, num_ctx

    # Prompt is too long — truncate contexts section
    logger.warning(
        "Prompt (%d chars) exceeds budget (%d chars, max_ctx=%d, headroom=%.0f%%); truncating contexts.",
        len(prompt), budget, _OLLAMA_MAX_CTX, _OLLAMA_HEADROOM_PCT * 100,
    )

    # Split at the RETRIEVED CONTEXTS marker that _EVAL_PROMPT inserts
    ctx_marker = "RETRIEVED CONTEXTS:"
    marker_pos = prompt.find(ctx_marker)
    if marker_pos == -1:
        # No marker found — hard truncate with ellipsis
        truncated = prompt[:budget] + "\n\n[input truncated — context too long]"
        logger.warning("No RETRIEVED CONTEXTS marker found; hard-truncating.")
        return truncated, _OLLAMA_MAX_CTX

    prefix = prompt[:marker_pos + len(ctx_marker)]
    suffix_raw = prompt[marker_pos + len(ctx_marker):]

    remaining_for_contexts = budget - len(prefix)
    if remaining_for_contexts <= 100:
        # Edge case: query+answers alone exceed budget
        logger.error(
            "Prompt prefix alone (%d chars) exceeds budget (%d). "
            "Consider shortening expected/generated answers.",
            len(prefix), budget,
        )
        return prompt[:budget] + "\n\n[truncated]", _OLLAMA_MAX_CTX

    # Split contexts by double-newline separator
    context_blocks = [b for b in suffix_raw.split("\n\n") if b.strip()]

    fitted_blocks: list[str] = []
    chars_used = 0

    for block in context_blocks:
        if chars_used >= remaining_for_contexts:
            break
        available = remaining_for_contexts - chars_used - 4  # 4 for "\n\n" separator
        if available <= 0:
            break
        if len(block) <= available:
            fitted_blocks.append(block)
            chars_used += len(block) + 4
        else:
            # Truncate this block at a word boundary
            truncated = block[:max(0, available - 25)]
            last_space = truncated.rfind(" ")
            if last_space > len(truncated) // 2:
                truncated = truncated[:last_space]
            fitted_blocks.append(truncated + "\n[...truncated]")
            break  # no room for further blocks

    contexts_fitted = "\n\n".join(fitted_blocks)
    final_prompt = prefix + "\n" + contexts_fitted
    logger.info("Truncated prompt: %d → %d chars (budget: %d)", len(prompt), len(final_prompt), budget)
    return final_prompt, _OLLAMA_MAX_CTX


class RateLimitTimeout(RuntimeError):
    """Raised when a rate-limit wait would exceed LLM_MAX_WAIT_SEC."""


class _GenerationCancelled(Exception):
    """Uso interno: la chiamata è stata annullata dallo stop_event."""


# Frammenti che identificano un rifiuto per QUOTA esaurita (429 /
# RESOURCE_EXHAUSTED), nei tre provider — nessuno dei client normalizza lo
# status code in un campo comune, quindi si guarda il messaggio
# dell'eccezione. Un falso negativo qui non è grave: la rotazione (B2) ricade
# comunque sul comportamento odierno (consume() bloccante, poi
# RateLimitTimeout) invece di provare la chiave successiva.
_QUOTA_ERROR_HINTS = ("429", "resource_exhausted", "quota", "rate limit exceeded", "rate_limit_exceeded")


def _is_quota_error(exc: Exception) -> bool:
    return any(hint in str(exc).lower() for hint in _QUOTA_ERROR_HINTS)


# Raffreddamento dopo un rifiuto per quota (RateLimiter.mark_rejected):
# esponenziale a partire da 60s, mai oltre 30 minuti — un 429 può essere un
# throttle RPM transitorio quanto un vero esaurimento del tetto giornaliero, e
# dal solo messaggio non si distinguono. "Fino a mezzanotte" (comportamento
# precedente) rendeva irreversibile un singolo rifiuto ambiguo; un tetto
# basso permette di ritentare comunque nell'arco della giornata se in realtà
# c'era margine.
_QUOTA_COOLDOWN_BASE_SEC = 60.0
_QUOTA_COOLDOWN_MAX_SEC = 1800.0


def _seconds_to_utc_midnight() -> float:
    """Seconds until the next UTC midnight, when a per-day quota really resets."""
    now = datetime.now(timezone.utc)
    tomorrow = (now + timedelta(days=1)).replace(
        hour=0, minute=0, second=0, microsecond=0
    )
    return max(1.0, (tomorrow - now).total_seconds())


class _ScopeState:
    """Stato in memoria di un singolo scope (provider, modello, o singola
    chiave in rotazione)."""
    __slots__ = (
        "minute_start", "minute_requests", "minute_tokens", "day_key", "day_requests", "day_tokens",
        "cooldown_until", "cooldown_strikes",
    )

    def __init__(self) -> None:
        self.minute_start = time.monotonic()
        self.minute_requests = 0
        self.minute_tokens = 0
        self.day_key = ""
        self.day_requests = 0
        self.day_tokens = 0
        # Raffreddamento dopo un rifiuto per quota (B2/rotazione) — SOLO in
        # memoria, mai persistito: è deliberatamente transitorio, vedi
        # mark_rejected() per il perché.
        self.cooldown_until = 0.0
        self.cooldown_strikes = 0


def _load_day_usage(scope: str, day_key: str) -> tuple[int, int]:
    """Consumo già persistito per (scope, giorno) — letto una volta per scope
    per giorno, al primo `consume()` dopo il cambio di data (o all'avvio)."""
    from ..database import get_db  # import locale: evita un ciclo a import-time con database.py

    try:
        with get_db() as conn:
            row = conn.execute(
                "SELECT requests, tokens FROM model_rate_usage WHERE scope_key = ? AND day_key = ?",
                (scope, day_key),
            ).fetchone()
        return (row["requests"], row["tokens"]) if row else (0, 0)
    except Exception:
        logger.exception("Impossibile leggere il consumo persistito per lo scope '%s'", scope)
        return (0, 0)


def _persist_day_usage(scope: str, day_key: str, requests_delta: int, tokens_delta: int) -> None:
    """Scrittura write-through del consumo odierno: è ciò che rende RPD/TPM
    resistenti al riavvio dell'app (prima vivevano solo in un'istanza di
    processo di RateLimiter). Fuori dal lock del limitatore: non deve
    serializzare le chiamate LLM di scope diversi in attesa di un giro su disco."""
    from ..database import get_db

    try:
        with get_db() as conn:
            conn.execute(
                """INSERT INTO model_rate_usage (scope_key, day_key, requests, tokens)
                   VALUES (?, ?, ?, ?)
                   ON CONFLICT(scope_key, day_key) DO UPDATE SET
                     requests = requests + excluded.requests,
                     tokens = tokens + excluded.tokens,
                     updated_at = strftime('%Y-%m-%dT%H:%M:%SZ','now')""",
                (scope, day_key, requests_delta, tokens_delta),
            )
    except Exception:
        logger.exception("Impossibile persistere il consumo per lo scope '%s'", scope)


def resolve_limits_for_scope(scope: str | None) -> tuple[int, int, int]:
    """Limiti configurati per uno scope — nessuna riga in `model_rate_limits`
    significa illimitato (0, 0, 0), non "usa i vecchi llm_tpm/rpm/rpd globali"."""
    if not scope:
        return 0, 0, 0
    from ..database import get_db

    try:
        with get_db() as conn:
            row = conn.execute(
                "SELECT tpm, rpm, rpd FROM model_rate_limits WHERE scope_key = ?", (scope,)
            ).fetchone()
        if not row:
            return 0, 0, 0
        return max(0, int(row["tpm"] or 0)), max(0, int(row["rpm"] or 0)), max(0, int(row["rpd"] or 0))
    except Exception:
        logger.exception("Impossibile leggere i rate limits per lo scope '%s'", scope)
        return 0, 0, 0


class RateLimiter:
    """
    Token/request budget PER scope (provider, modello) — Fase 3 introduce N
    giudici indipendenti, spesso su provider con quote diverse (un Gemini
    free-tier e un modello Ollama locale non possono condividere lo stesso
    budget). Ogni scope ha la sua finestra al minuto e il suo contatore
    giornaliero.

    Due proprietà, riprese identiche dal limitatore globale pre-Fase-3 (vedi
    doc/patch.md sezione G3):
      * il giorno è ancorato al calendario UTC, non al processo — altrimenti
        un RPD esaurito parcheggia il worker fino a 24h da un istante arbitrario;
      * ogni attesa è loggata e limitata: un'attesa più lunga di
        `max_wait_seconds` solleva RateLimitTimeout invece di restare in
        silenzio per ore.

    Il contatore al minuto resta solo in memoria (60s non ha senso persisterli).
    Il contatore giornaliero è invece persistito su `model_rate_usage`, così
    sopravvive al riavvio dell'app e resta separato per modello.
    """

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._scopes: dict[str, _ScopeState] = {}
        # Cursore round-robin per la rotazione multi-chiave, chiave = scope
        # BASE (non della singola chiave): solo in memoria, un riavvio lo
        # azzera a 0 — innocuo, la selezione salta comunque le chiavi senza
        # budget (has_room), quindi non serve sopravviva al riavvio.
        self._rotation_cursor: dict[str, int] = {}

    def _state(self, scope: str) -> _ScopeState:
        st = self._scopes.get(scope)
        if st is None:
            st = _ScopeState()
            self._scopes[scope] = st
        return st

    def _reset_if_needed(self, scope: str, st: _ScopeState, now: float) -> None:
        if now - st.minute_start >= 60:
            st.minute_start = now
            st.minute_requests = 0
            st.minute_tokens = 0
        today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        if today != st.day_key:
            # Cambio di giorno (o primo consume() di questo processo per questo
            # scope): il valore reale non è 0 se ci sono già chiamate di oggi
            # fatte prima di un riavvio, va letto dal DB.
            st.day_key = today
            st.day_requests, st.day_tokens = _load_day_usage(scope, today)

    def snapshot(self, scope: str) -> dict:
        """Contatori correnti per uno scope — per logging e diagnostica."""
        with self._lock:
            st = self._state(scope)
            self._reset_if_needed(scope, st, time.monotonic())
            return {
                "scope": scope,
                "minute_requests": st.minute_requests,
                "minute_tokens": st.minute_tokens,
                "day_requests": st.day_requests,
                "day_tokens": st.day_tokens,
                "day_key": st.day_key,
                # Secondi rimanenti di raffreddamento per rifiuto quota
                # (mark_rejected) — 0 se non in raffreddamento. Esposto per
                # diagnosi (Rate Limits in UI): senza, "0 richieste oggi ma
                # comunque saltato" non ha una spiegazione visibile.
                "cooldown_remaining_sec": max(0.0, st.cooldown_until - time.monotonic()),
            }

    def consume(
        self,
        scope: str | None,
        tpm_limit: int,
        rpm_limit: int,
        rpd_limit: int,
        tokens: int,
        stop_event: threading.Event | None = None,
        max_wait_seconds: float | None = None,
    ) -> None:
        if not scope or (tpm_limit <= 0 and rpm_limit <= 0 and rpd_limit <= 0):
            return

        # A single prompt larger than the whole per-minute token budget can never
        # fit: `minute_tokens + tokens > tpm_limit` stays true even after a
        # reset, so waiting would loop forever. Drop the TPM check for this call
        # and let the provider answer — a real error beats an infinite wait.
        if tpm_limit > 0 and tokens > tpm_limit:
            logger.error(
                "Prompt stimato in %d token: supera da solo il limite TPM (%d) per lo scope '%s'. "
                "Controllo TPM ignorato per questa chiamata, altrimenti attenderebbe "
                "all'infinito. Riduci il prompt o alza il limite TPM in Impostazioni.",
                tokens, tpm_limit, scope,
            )
            tpm_limit = 0

        if max_wait_seconds is None:
            max_wait_seconds = _MAX_RATE_WAIT_SEC

        started = time.monotonic()
        waiting_since: float | None = None
        last_log = 0.0

        while True:
            if stop_event and stop_event.is_set():
                raise StopIteration("cancelled during rate limit wait")

            wait_seconds = 0.0
            reason = ""
            now = time.monotonic()
            persist_args = None
            with self._lock:
                st = self._state(scope)
                self._reset_if_needed(scope, st, now)

                if tpm_limit > 0 and st.minute_tokens + tokens > tpm_limit:
                    wait_seconds = max(wait_seconds, (st.minute_start + 60) - now)
                    reason = f"TPM {st.minute_tokens}+{tokens}/{tpm_limit}"
                if rpm_limit > 0 and st.minute_requests + 1 > rpm_limit:
                    wait_seconds = max(wait_seconds, (st.minute_start + 60) - now)
                    reason = f"RPM {st.minute_requests}/{rpm_limit}"
                if rpd_limit > 0 and st.day_requests + 1 > rpd_limit:
                    wait_seconds = max(wait_seconds, _seconds_to_utc_midnight())
                    reason = f"RPD {st.day_requests}/{rpd_limit} (reset a mezzanotte UTC)"

                if wait_seconds <= 0:
                    st.minute_requests += 1
                    st.minute_tokens += tokens
                    st.day_requests += 1
                    st.day_tokens += tokens
                    persist_args = (scope, st.day_key, 1, tokens)
                    if waiting_since is not None:
                        logger.info(
                            "Rate limit sbloccato dopo %.1fs di attesa (scope '%s').",
                            now - waiting_since, scope,
                        )

            if persist_args is not None:
                # Fuori dal lock: la scrittura su disco non deve serializzare
                # le chiamate di scope diversi in attesa l'una dell'altra.
                _persist_day_usage(*persist_args)
                return

            elapsed = now - started
            if elapsed + wait_seconds > max_wait_seconds:
                raise RateLimitTimeout(
                    f"Attesa del rate limiter troppo lunga per '{scope}': {reason} richiederebbe "
                    f"~{wait_seconds:.0f}s (limite {max_wait_seconds:.0f}s, "
                    f"gia attesi {elapsed:.0f}s). Alza i limiti di questo modello in "
                    f"Impostazioni → Rate Limits, cambia provider, oppure aumenta "
                    f"LLM_MAX_WAIT_SEC nel .env."
                )

            if waiting_since is None:
                waiting_since = now
                logger.warning(
                    "In attesa del rate limiter (scope '%s'): %s — stimati %.0fs (max %.0fs).",
                    scope, reason, wait_seconds, max_wait_seconds,
                )
                last_log = now
            elif now - last_log >= 15:
                logger.info(
                    "Ancora in attesa del rate limiter (scope '%s'): %s — %.0fs trascorsi.",
                    scope, reason, now - waiting_since,
                )
                last_log = now

            # Sleep in short slices so a stop_event or a limit reset is noticed
            # promptly instead of only after the whole wait elapses.
            time.sleep(min(wait_seconds, 0.5))

    def add_output_tokens(self, scope: str | None, tokens: int) -> None:
        if not scope or tokens <= 0:
            return
        now = time.monotonic()
        persist_args = None
        with self._lock:
            st = self._state(scope)
            self._reset_if_needed(scope, st, now)
            st.minute_tokens += tokens
            st.day_tokens += tokens
            persist_args = (scope, st.day_key, 0, tokens)
        _persist_day_usage(*persist_args)

    def reset_scope_usage(self, scope: str) -> None:
        """
        Azzera anche il contatore in memoria, non solo quello su DB: senza,
        il bottone «Azzera contatore di oggi» in Impostazioni non avrebbe
        effetto visibile finché il processo non ricarica lo scope (cambio di
        giorno o riavvio dell'app).

        Azzera anche i sotto-scope PER CHIAVE di uno scope base in rotazione
        (`scope#fingerprint`, vedi generate_with_limits): con la rotazione
        attiva lo scope base da solo non accumula mai consumo, quindi
        azzerare solo quello lascerebbe il pulsante senza effetto visibile.
        """
        prefix = scope + "#"
        with self._lock:
            for key, st in self._scopes.items():
                if key == scope or key.startswith(prefix):
                    st.day_requests = 0
                    st.day_tokens = 0
                    # Anche il raffreddamento (mark_rejected): senza,
                    # "Azzera contatore di oggi" azzererebbe il numero
                    # mostrato ma la chiave resterebbe comunque esclusa dalla
                    # rotazione finché il raffreddamento in corso non scade
                    # da solo — lo stesso sintomo di "il reset non funziona".
                    st.cooldown_until = 0.0
                    st.cooldown_strikes = 0

    def has_room(self, scope: str, tpm_limit: int, rpm_limit: int, rpd_limit: int, tokens: int) -> bool:
        """
        Come consume(), ma NON consuma: usata dalla rotazione (B2) per
        scegliere una chiave con budget libero prima di sapere quale verrà
        davvero usata — impegnare il budget di una chiave che poi si scarta
        sposterebbe il problema, non lo risolverebbe.

        Controlla anche il raffreddamento di mark_rejected(): una chiave in
        raffreddamento non ha "spazio" indipendentemente dai contatori.
        """
        if not scope:
            return True
        if tpm_limit > 0 and tokens > tpm_limit:
            # Stesso bypass di consume(): un prompt più grande dell'intero
            # budget TPM non è un problema che la rotazione possa risolvere
            # scegliendo un'altra chiave, quindi non conta come "senza spazio".
            tpm_limit = 0
        with self._lock:
            st = self._state(scope)
            if time.monotonic() < st.cooldown_until:
                return False
            if tpm_limit <= 0 and rpm_limit <= 0 and rpd_limit <= 0:
                return True
            self._reset_if_needed(scope, st, time.monotonic())
            if tpm_limit > 0 and st.minute_tokens + tokens > tpm_limit:
                return False
            if rpm_limit > 0 and st.minute_requests + 1 > rpm_limit:
                return False
            if rpd_limit > 0 and st.day_requests + 1 > rpd_limit:
                return False
            return True

    def mark_rejected(self, scope: str) -> float:
        """
        Il PROVIDER (non il nostro contatore) ha rifiutato per quota: esclude
        la chiave per un breve raffreddamento — SOLO in memoria, mai fino a
        mezzanotte — invece di forzare il contatore giornaliero al limite
        configurato.

        La versione precedente (mark_exhausted) impostava day_requests al
        limite corrente, sul presupposto che un rifiuto per quota significhi
        sempre "esaurito per il resto della giornata". In pratica un 429 può
        arrivare per una manciata di chiamate reali (throttling RPM
        transitorio, chiave nuova non ancora "riscaldata", errore momentaneo
        del provider), non solo per il vero tetto giornaliero — e non c'è
        modo di distinguerli dal solo messaggio d'errore. Forzare il
        contatore al limite rendeva sia l'aumento del limite sia il reset
        manuale inefficaci: la chiamata successiva bastava a marcare di nuovo
        la chiave, stavolta al *nuovo* valore, ripristinando il blocco da
        capo — esattamente il sintomo osservato (agosto 2026, 4 chiavi tutte
        a day_requests == rpd corrente, due delle quali con appena poche
        migliaia di token di consumo reale).

        day_requests/day_tokens restano il conteggio VERO delle richieste
        realmente tentate (via consume()), mai gonfiato a un valore di
        comodo — è quello il dato onesto da mostrare in Rate Limits.
        """
        if not scope:
            return 0.0
        with self._lock:
            st = self._state(scope)
            st.cooldown_strikes += 1
            cooldown = min(_QUOTA_COOLDOWN_MAX_SEC, _QUOTA_COOLDOWN_BASE_SEC * (2 ** (st.cooldown_strikes - 1)))
            st.cooldown_until = time.monotonic() + cooldown
            return cooldown

    def mark_accepted(self, scope: str) -> None:
        """Una chiamata è andata a buon fine su questa chiave: azzera gli
         'strike' di mark_rejected(), così un rifiuto isolato e passato non
        continua ad allungare il raffreddamento di rifiuti futuri scorrelati."""
        if not scope:
            return
        with self._lock:
            st = self._scopes.get(scope)
            if st is not None:
                st.cooldown_strikes = 0

    def clear_cooldown(self, scope: str) -> None:
        """Azzera il raffreddamento di uno scope (e dei suoi sotto-scope per
        chiave): usata dal reset manuale ('Azzera contatore di oggi') per uno
        sblocco davvero immediato, non solo cosmetico sul contatore."""
        prefix = scope + "#"
        with self._lock:
            for key, st in self._scopes.items():
                if key == scope or key.startswith(prefix):
                    st.cooldown_until = 0.0
                    st.cooldown_strikes = 0

    def next_key_index(self, base_scope: str, n_keys: int) -> int:
        """Prossimo indice del round-robin per lo scope BASE (condiviso da
        tutte le chiavi dello stesso provider/modello, non dalla singola
        chiave) — è ciò che fa alternare le chiamate successive fra chiavi
        diverse invece di martellarne sempre una."""
        n_keys = max(1, n_keys)
        with self._lock:
            idx = self._rotation_cursor.get(base_scope, 0) % n_keys
            self._rotation_cursor[base_scope] = (idx + 1) % n_keys
            return idx


_rate_limiter = RateLimiter()


def reset_scope_usage(scope: str) -> None:
    """Azzera il consumo odierno di uno scope — e dei suoi sotto-scope per
    chiave se in rotazione multi-chiave — sia su DB sia nel processo in corso."""
    from ..database import get_db

    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    with get_db() as conn:
        conn.execute(
            "DELETE FROM model_rate_usage WHERE (scope_key = ? OR scope_key LIKE ?) AND day_key = ?",
            (scope, scope + "#%", today),
        )
    _rate_limiter.reset_scope_usage(scope)


def rate_limiter_snapshot(scope: str | None) -> dict:
    """Contatori correnti di uno scope (diagnostica/logging)."""
    if not scope:
        return {}
    return _rate_limiter.snapshot(scope)


def _estimate_tokens(text: str) -> int:
    if not text:
        return 0
    return max(1, len(text) // 4)


class OllamaClient:
    def __init__(self, base_url: str, model: str):
        self.base_url = base_url.rstrip("/")
        self.model = model

    def generate(self, prompt: str, temperature: float = 0.7,
                 timeout: int = 120, stop_event: threading.Event | None = None,
                 max_output_tokens: int | None = None) -> str:
        """
        Generate a response from Ollama.

        Automatically fits the prompt into the context window:
        - Computes the minimum num_ctx needed (capped at OLLAMA_MAX_CTX from .env).
        - If the prompt exceeds the usable budget (MAX_CTX * (1 - HEADROOM_PCT)),
          truncates the retrieved-contexts section intelligently.

        timeout:            hard wall-clock limit in seconds (default 120s).
        stop_event:         threading.Event — when set, closes the httpx client immediately.
        max_output_tokens:  num_predict da inviare a Ollama. None = 200 (default storico,
                             pensato per un JSON breve). Un chiamante che sa di poter
                             ricevere ragionamento prima del JSON (retry dopo un
                             parse fallito) alza esplicitamente questo valore.
        """
        # Fit prompt to context window before sending
        fitted_prompt, num_ctx = _fit_prompt(prompt)
        num_predict = 200 if max_output_tokens is None else max_output_tokens
        logger.info(
            "Ollama generate: model=%s prompt=%d chars num_ctx=%d num_predict=%d (max=%d headroom=%.0f%%)",
            self.model, len(fitted_prompt), num_ctx, num_predict, _OLLAMA_MAX_CTX, _OLLAMA_HEADROOM_PCT * 100,
        )

        url = f"{self.base_url}/api/generate"
        payload = {
            "model": self.model,
            "prompt": fitted_prompt,
            "stream": False,
            "format": "json",        # forces valid JSON output, no markdown wrapping
            "options": {
                "temperature": temperature,
                "num_ctx": num_ctx,
                "num_predict": num_predict,
            },
        }

        if stop_event and stop_event.is_set():
            raise StopIteration("cancelled before Ollama call")

        async def _post() -> dict:
            """
            Esegue la POST come task asincrono, così `task.cancel()` interrompe
            davvero la lettura del socket.

            La versione precedente chiamava `client.close()` da un thread
            guardiano, ma chiudere il pool NON sblocca una lettura già in corso:
            lo Stop restava in attesa fino alla risposta del server o al timeout
            (misurato: 30.13s su un server che rispondeva a 30s, con Stop premuto
            dopo 1s). È lo stesso pattern che `runner._race_or_stop` usa già
            correttamente. Vedi doc/patch.md sezione G7.
            """
            async with httpx.AsyncClient(timeout=httpx.Timeout(timeout, connect=10.0)) as ac:
                task = asyncio.ensure_future(ac.post(url, json=payload))

                async def _watch() -> None:
                    while not stop_event.is_set():
                        await asyncio.sleep(0.1)
                    task.cancel()

                watcher = asyncio.ensure_future(_watch()) if stop_event else None
                try:
                    resp = await task
                except asyncio.CancelledError:
                    raise _GenerationCancelled("stop richiesto durante la chiamata Ollama")
                finally:
                    if watcher is not None:
                        watcher.cancel()
                        try:
                            await watcher
                        except asyncio.CancelledError:
                            pass
                resp.raise_for_status()
                return resp.json()

        try:
            data = asyncio.run(_post())

            # Log actual token usage so we can detect truncation
            prompt_eval_count = data.get("prompt_eval_count", "?")
            eval_count = data.get("eval_count", "?")
            done_reason = data.get("done_reason", "?")
            logger.info(
                "Ollama tokens: prompt_eval=%s output=%s done_reason=%s (num_ctx=%d)",
                prompt_eval_count, eval_count, done_reason, num_ctx,
            )
            if done_reason == "length":
                logger.warning(
                    "Ollama output was cut by num_predict limit — "
                    "response may be incomplete. Increase num_predict if scores look wrong."
                )

            # I modelli 'thinking' (es. qwen3.5) mettono il proprio output nel
            # campo `thinking`, lasciando `response` vuoto — vedi _coalesce_reasoning.
            return _coalesce_reasoning(data.get("response", ""), data.get("thinking", ""), model=self.model)

        except _GenerationCancelled as exc:
            # Convertita qui e non dentro la coroutine: sollevare StopIteration
            # da un contesto async la trasforma in RuntimeError.
            raise StopIteration(str(exc))
        except Exception as exc:
            if stop_event and stop_event.is_set():
                raise StopIteration(f"cancelled (underlying: {exc})")
            raise

    def _fetch_model_names(self) -> list[str]:
        """Come list_models(), ma solleva invece di inghiottire l'errore — usata
        dal test di connettività del registry provider, dove il messaggio
        d'errore reale è il punto (doc/context/sperimentazione.md §7.3)."""
        with httpx.Client(timeout=10) as client:
            resp = client.get(f"{self.base_url}/api/tags")
            resp.raise_for_status()
            return [m["name"] for m in resp.json().get("models", [])]

    def list_models(self) -> list[str]:
        try:
            return self._fetch_model_names()
        except Exception as exc:
            logger.warning("Cannot list Ollama models: %s", exc)
            return []

    def test_connection(self) -> list[str]:
        """Solleva se il provider non è raggiungibile; ritorna l'elenco modelli se ok."""
        return self._fetch_model_names()


class GeminiClient:
    def __init__(self, api_key: str, model: str):
        self.api_key = api_key
        self.model = model

    def generate(self, prompt: str, temperature: float = 0.2,
                 timeout: int = 120, stop_event: threading.Event | None = None,
                 max_output_tokens: int | None = None) -> str:
        """
        The google-genai SDK call is fully blocking with no cancellation hook,
        so it's run on a background (daemon) thread. This lets us return as
        soon as stop_event fires or timeout elapses, without waiting for the
        SDK call itself to return — mirrors OllamaClient's cancellation
        semantics so both providers behave the same way under Stop.

        max_output_tokens: None = 2048 (default storico). Alzalo esplicitamente
        per un giudice 'thinking' (Gemini espone il pensiero in `part.thought`)
        se il budget di default non basta a uscire dal ragionamento.
        """
        from google import genai
        from google.genai import types as genai_types

        outcome: dict = {}
        # self.api_key letta ORA, non catturata prima del thread: con la
        # rotazione multi-chiave (generate_with_limits) il chiamante può
        # riassegnare client.api_key fra una generate() e la successiva sullo
        # STESSO oggetto client, e qui deve valere quella corrente.
        api_key = self.api_key

        def _call():
            try:
                # Passata esplicitamente, non via os.environ["GOOGLE_API_KEY"]:
                # quella variabile è globale al PROCESSO, quindi due chiamate
                # concorrenti con chiavi diverse (rotazione multi-chiave) si
                # sovrascriverebbero a vicenda — prima non si vedeva perché la
                # campagna esegue una cella per volta.
                client = genai.Client(api_key=api_key)
                resp = client.models.generate_content(
                    model=self.model,
                    contents=prompt,
                    config=genai_types.GenerateContentConfig(
                        temperature=temperature,
                        max_output_tokens=2048 if max_output_tokens is None else max_output_tokens,
                    ),
                )
                # I modelli Gemini 'thinking' espongono il ragionamento come
                # parti separate con part.thought=True: resp.text le scarta e
                # concatena solo le parti non-thought, tornando vuoto (o
                # sollevando) quando la risposta è tutto pensiero — lo stesso
                # fallimento di OllamaClient col campo `thinking`, qui su un
                # provider cloud. Si scansionano le parti a mano e si ricade
                # su resp.text solo se la forma della risposta non le espone
                # (modelli non-thinking / SDK più vecchio): comportamento
                # identico a oggi in quel caso.
                primary_text = ""
                reasoning_text = ""
                candidates = getattr(resp, "candidates", None) or []
                content = getattr(candidates[0], "content", None) if candidates else None
                parts = getattr(content, "parts", None) if content is not None else None
                if parts:
                    for part in parts:
                        part_text = getattr(part, "text", None) or ""
                        if getattr(part, "thought", False):
                            reasoning_text += part_text
                        else:
                            primary_text += part_text
                else:
                    primary_text = resp.text or ""
                outcome["text"] = _coalesce_reasoning(
                    primary_text.strip(), reasoning_text.strip(), model=self.model
                )
            except Exception as exc:
                outcome["error"] = exc

        thread = threading.Thread(target=_call, daemon=True)
        thread.start()

        deadline = time.monotonic() + timeout
        while thread.is_alive():
            if stop_event and stop_event.is_set():
                raise StopIteration("cancelled during Gemini call")
            if time.monotonic() >= deadline:
                raise TimeoutError(f"Gemini call exceeded {timeout}s timeout")
            thread.join(timeout=0.2)

        if "error" in outcome:
            raise outcome["error"]
        return outcome.get("text", "")

    def list_models(self) -> list[str]:
        return [
            "gemini-2.0-flash",
            "gemini-2.0-flash-lite",
            "gemini-1.5-pro",
            "gemini-1.5-flash",
        ]

    def test_connection(self) -> list[str]:
        """
        list_models() è statico (nessuna chiamata di rete): la verifica reale
        di connettività/API-key è una generate() minima. Solleva se fallisce.
        """
        self.generate("ping", temperature=0.0, timeout=15)
        return self.list_models()


class OpenAICompatibleClient:
    """
    Client generico per endpoint OpenAI-compatible: OpenRouter, Groq, Together,
    DeepSeek, vLLM/LM Studio/llama.cpp locali, e potenzialmente bitnet.cpp
    dietro il suo wrapper (vedi doc/context/sperimentazione.md §7.3). È il tipo
    di provider prioritario della Fase 3 perché è lo standard de facto che
    sblocca giudici di famiglie diverse da Ollama/Google senza integrazioni
    dedicate per vendor.
    """

    def __init__(self, base_url: str, model: str, api_key: str = ""):
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.api_key = api_key

    def generate(self, prompt: str, temperature: float = 0.2,
                 timeout: int = 120, stop_event: threading.Event | None = None,
                 max_output_tokens: int | None = None) -> str:
        """
        POST {base_url}/chat/completions, payload OpenAI-compatible standard.

        Deliberatamente NESSUN forcing di JSON (`response_format` non
        impostato) e NESSUN troncamento del prompt: il percorso Ollama fa
        entrambe le cose (`format="json"`, `_fit_prompt` a OLLAMA_MAX_CTX), ma
        la baseline della campagna di tesi (Cap. 8) è Gemini, che non fa
        nessuna delle due — per restare comparabile come giudice, questo
        client si allinea al percorso Gemini, non a quello Ollama.

        max_output_tokens: None = 2048 (default storico). Alzalo esplicitamente
        per un giudice 'thinking' dietro questo tipo di endpoint (DeepSeek-R1,
        vLLM/OpenRouter con reasoning) se il budget di default non basta a
        uscire dal ragionamento prima del JSON.
        """
        url = f"{self.base_url}/chat/completions"
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"

        payload = {
            "model": self.model,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": temperature,
            "max_tokens": 2048 if max_output_tokens is None else max_output_tokens,
        }

        if stop_event and stop_event.is_set():
            raise StopIteration("cancelled before OpenAI-compatible call")

        async def _post() -> dict:
            # Stesso pattern di cancellazione di OllamaClient.generate() (vedi
            # commento lì): chiudere il client non basta a interrompere una
            # lettura di socket già in corso, serve cancellare il task asyncio.
            async with httpx.AsyncClient(timeout=httpx.Timeout(timeout, connect=10.0)) as ac:
                task = asyncio.ensure_future(ac.post(url, json=payload, headers=headers))

                async def _watch() -> None:
                    while not stop_event.is_set():
                        await asyncio.sleep(0.1)
                    task.cancel()

                watcher = asyncio.ensure_future(_watch()) if stop_event else None
                try:
                    resp = await task
                except asyncio.CancelledError:
                    raise _GenerationCancelled("stop richiesto durante la chiamata OpenAI-compatible")
                finally:
                    if watcher is not None:
                        watcher.cancel()
                        try:
                            await watcher
                        except asyncio.CancelledError:
                            pass
                resp.raise_for_status()
                return resp.json()

        try:
            data = asyncio.run(_post())
            choices = data.get("choices") or []
            text = ""
            reasoning = ""
            if choices:
                message = choices[0].get("message") or {}
                text = message.get("content") or ""
                # Convenzione DeepSeek-R1 / vLLM / OpenRouter per i modelli
                # 'thinking': il ragionamento arriva in un campo dedicato
                # separato dal contenuto, non solo inline in <think>.
                reasoning = message.get("reasoning_content") or message.get("reasoning") or ""
            return _coalesce_reasoning(text, reasoning, model=self.model)
        except _GenerationCancelled as exc:
            raise StopIteration(str(exc))
        except Exception as exc:
            if stop_event and stop_event.is_set():
                raise StopIteration(f"cancelled (underlying: {exc})")
            raise

    def _fetch_model_names(self) -> list[str]:
        headers = {"Authorization": f"Bearer {self.api_key}"} if self.api_key else {}
        with httpx.Client(timeout=10) as client:
            resp = client.get(f"{self.base_url}/models", headers=headers)
            resp.raise_for_status()
            data = resp.json().get("data", [])
            return [m.get("id", "") for m in data if m.get("id")]

    def list_models(self) -> list[str]:
        try:
            return self._fetch_model_names()
        except Exception as exc:
            logger.warning("Cannot list OpenAI-compatible models (%s): %s", self.base_url, exc)
            return []

    def test_connection(self) -> list[str]:
        """Solleva se il provider non è raggiungibile; ritorna l'elenco modelli se ok."""
        return self._fetch_model_names()


def _first_provider_model(provider: dict) -> str:
    """Primo modello dell'elenco salvato su llm_providers.models (JSON array), se presente."""
    raw = provider.get("models")
    if not raw:
        return ""
    try:
        models = json.loads(raw) if isinstance(raw, str) else raw
        return models[0] if models else ""
    except (TypeError, ValueError, IndexError):
        return ""


def _validate_model_name(model: str, kind: str) -> None:
    """
    Fallisce SUBITO su un identificativo di modello palesemente invalido.

    Senza questo controllo l'errore emerge solo dal provider, una volta per
    ciascuno dei 3 tentativi di ciascun item: il caso reale osservato è stato
    un modello salvato come `"Gemma 4"` (nome descrittivo invece dell'ID API),
    che produceva `400 unexpected model name format` su ogni domanda e un job
    che si chiudeva come "done" con tutto saltato.
    """
    model = (model or "").strip()
    if not model:
        raise ValueError(
            f"Nessun modello specificato per il provider di tipo '{kind}'. "
            "Impostalo in Impostazioni → Model per Phase, oppure nel modale «Valuta con un altro giudice»."
        )
    if kind in ("google", "openai_compatible") and " " in model:
        raise ValueError(
            f"'{model}' non è un identificativo di modello valido: gli ID delle API non "
            "contengono spazi. Serve l'ID esatto del modello (es. 'gemma-4-31b-it', "
            "'models/gemini-3.1-flash-lite-preview'), non il nome descrittivo."
        )
    # Nome del provider usato come prefisso del modello (es.
    # "ollama/tripolskypetr/gemma4-...:latest"): è la convenzione di
    # LiteLLM/OpenRouter, NON un identificativo che Ollama o Google
    # riconoscano — l'API risponde 404 "model not found" su ogni chiamata.
    # Caso reale: una campagna giudici con questo nome ha mandato in errore
    # tutte e 7 le celle di quel giudice, mentre lo stesso modello col nome
    # corretto funzionava dalla valutazione manuale.
    if kind and model.lower().startswith(f"{kind.lower()}/"):
        raise ValueError(
            f"'{model}' non è un identificativo valido per un provider '{kind}': il nome "
            f"del provider non va usato come prefisso. Usa '{model[len(kind) + 1:]}'."
        )


def _key_fingerprint(key: str) -> str:
    """Impronta stabile di una chiave, per identificarla nello scope di
    consumo senza esporla. Deliberatamente NON la posizione nell'array
    `api_keys`: cancellare una chiave di mezzo farebbe scorrere gli indici e
    attribuirebbe a torto i consumi già registrati alla chiave sbagliata."""
    return hashlib.sha256(key.encode("utf-8")).hexdigest()[:8]


def _resolve_provider_keys(provider: dict) -> list[dict]:
    """
    Elenco delle chiavi ABILITATE di un provider (rotazione multi-chiave,
    agosto 2026), ciascuna con `label`, `key` e `fingerprint`.

    Ricade sul singolo `api_key` legacy quando `api_keys` è assente o vuoto —
    comportamento identico a prima dell'introduzione della rotazione: un
    provider con 0/1 chiave non entra mai nel percorso di rotazione di
    generate_with_limits().
    """
    raw = provider.get("api_keys")
    keys: list[dict] = []
    if raw:
        try:
            parsed = json.loads(raw) if isinstance(raw, str) else raw
        except (TypeError, ValueError):
            parsed = []
        for entry in parsed or []:
            key = (entry.get("key") or "").strip()
            if not key or not entry.get("enabled", True):
                continue
            keys.append({"label": entry.get("label") or "", "key": key, "fingerprint": _key_fingerprint(key)})
    if not keys:
        fallback = (provider.get("api_key") or "").strip()
        if fallback:
            keys.append({"label": "", "key": fallback, "fingerprint": _key_fingerprint(fallback)})
    return keys


def _build_client(
    kind: str | None, model: str, settings: dict[str, str], provider: dict | None = None
) -> OllamaClient | GeminiClient | OpenAICompatibleClient:
    """
    **Unico punto** di costruzione dei client LLM: lo usano sia il percorso
    "impostazioni globali" (`get_llm_client`) sia quello "provider dal registro"
    (`get_llm_client_for_version`), così le due strade non possono divergere.

    Le credenziali/URL del provider registrato hanno la precedenza, ma se sono
    vuote si ricade su quelle globali di Impostazioni: un provider Google creato
    senza ri-incollare la API key usa quella già configurata, invece di partire
    con una chiave vuota — che era la divergenza fra il giudice "base"
    (`provider_kind` + credenziali globali) e quello dal registro.
    """
    provider = provider or {}
    _validate_model_name(model, kind or "")
    model = model.strip()

    if kind == "google":
        api_key = (provider.get("api_key") or "").strip() or settings.get("google_api_key", "")
        client = GeminiClient(api_key=api_key, model=model)
    elif kind == "ollama":
        base_url = (
            (provider.get("base_url") or "").strip()
            or settings.get("ollama_base_url")
            or "http://localhost:11434"
        )
        client = OllamaClient(base_url=base_url, model=model)
    elif kind == "openai_compatible":
        base_url = (provider.get("base_url") or "").strip()
        if not base_url:
            raise ValueError(
                "Un provider OpenAI-compatible richiede una Base URL "
                "(es. https://openrouter.ai/api/v1)."
            )
        client = OpenAICompatibleClient(
            base_url=base_url, model=model, api_key=provider.get("api_key") or ""
        )
    else:
        raise ValueError(f"Tipo di provider sconosciuto: {kind}")

    # Identità dello scope di rate limiting (Fase 3 multi-giudice): un provider
    # dal registro -> 'p<id>::<modello>', un provider builtin (Ollama/Google
    # da Impostazioni, o un provider di registro cancellato nel frattempo) ->
    # 'default:<kind>::<modello>'. Unico punto di costruzione dei client:
    # get_llm_client/get_llm_client_for_version non devono ripetere questa logica.
    provider_id = provider.get("id")
    client.rate_scope = f"p{provider_id}::{model}" if provider_id else f"default:{kind}::{model}"

    # Chiavi disponibili per la rotazione (solo provider con credenziali —
    # Ollama locale non ne ha). Con 0 o 1 chiave la lista serve solo a
    # confermare "nessuna rotazione da fare": generate_with_limits() la
    # legge e ricade sul percorso odierno, immutato.
    client.rotation_keys = _resolve_provider_keys(provider) if kind in ("google", "openai_compatible") else []
    return client


def get_llm_client(
    settings: dict[str, str], role: str = "default", conn=None
) -> OllamaClient | GeminiClient | OpenAICompatibleClient:
    """
    Build the right client based on settings.
    role: 'question_gen' | 'evaluator' | 'default'
    If role-specific model is set, it overrides the global model.

    Fase 3 (registry provider, affiancato non sostitutivo — vedi
    doc/context/sperimentazione.md §7.3): se `{role}_provider_id` è valorizzato
    in settings e viene passata una connessione, il client si costruisce dal
    registro `llm_providers` invece che da `llm_provider`/`ollama_*`/`google_*`.
    Senza `{role}_provider_id` (o senza `conn`), il comportamento è invariato.
    """
    role_model = settings.get(f"{role}_model", "").strip()

    if conn is not None:
        provider_id_raw = (settings.get(f"{role}_provider_id") or "").strip()
        if provider_id_raw:
            try:
                provider_id = int(provider_id_raw)
            except ValueError:
                provider_id = None
            if provider_id:
                row = conn.execute(
                    "SELECT * FROM llm_providers WHERE id = ?", (provider_id,)
                ).fetchone()
                if row is not None:
                    provider = dict(row)
                    model = role_model or _first_provider_model(provider)
                    return _build_client(provider.get("kind"), model, settings, provider)

    kind = settings.get("llm_provider", "ollama")
    if kind == "google":
        model = role_model or settings.get("google_model", "gemini-2.0-flash")
    else:
        kind = "ollama"
        model = role_model or settings.get("ollama_model", "llama3.2")
    return _build_client(kind, model, settings)


def get_llm_client_for_version(
    conn, version_row: dict, settings: dict[str, str]
) -> OllamaClient | GeminiClient | OpenAICompatibleClient:
    """
    Costruisce il client per una `evaluation_versions` specifica: legge
    provider e modello dalla RIGA, non dalle impostazioni globali — ogni
    versione è un giudice indipendente e può differire da quello configurato
    come default in Impostazioni (Fase 3, §7.2).
    """
    provider_id = version_row.get("provider_id")
    judge_model = (version_row.get("judge_model") or "").strip()

    if provider_id is not None:
        row = conn.execute("SELECT * FROM llm_providers WHERE id = ?", (provider_id,)).fetchone()
        if row is not None:
            provider = dict(row)
            return _build_client(provider.get("kind"), judge_model, settings, provider)

    # Nessun provider dal registro (versione storica pre-Fase 3, provider_id
    # NULL, o provider cancellato nel frattempo): ricade sul provider_kind
    # salvato come snapshot, usando le credenziali globali correnti — che è
    # esattamente ciò che fa `_build_client` senza `provider`.
    provider_kind = version_row.get("provider_kind") or "ollama"
    if provider_kind == "openai_compatible":
        # Provider cancellato dal registro: non c'è più una base_url/api_key da
        # cui ricostruire il client. Segnalarlo chiaramente invece di tentare
        # una chiamata condannata a fallire in modo criptico.
        raise RuntimeError(
            f"Il provider OpenAI-compatible di questa valutazione (giudice '{judge_model}') "
            "non è più presente nel registro — impossibile ricostruire l'endpoint."
        )
    return _build_client(provider_kind, judge_model, settings)


def has_capacity_now(client: OllamaClient | GeminiClient | OpenAICompatibleClient) -> bool:
    """
    Verifica SENZA attendere e SENZA consumare se un client ha almeno una
    chiave/scope con margine per una chiamata adesso. Pensata per chi vuole
    decidere se tentare o SALTARE un giudice PRIMA di rischiare l'attesa
    bloccante di generate_with_limits() (fino a LLM_MAX_WAIT_SEC, default
    300s) — services/judge_campaign.py::run_campaign() la usa per non
    accodare una cella dietro un giudice già visibilmente senza budget,
    invece di scoprirlo dopo un'attesa di minuti.

    Il conteggio token passato a has_room() è 0: a questo punto non è ancora
    noto il prompt esatto (dipende dall'item), e RPD/RPM restano il vincolo
    dominante sui giudici cloud gratuiti — un pre-check impreciso su TPM è
    un compromesso accettabile per restare O(1) invece di dover costruire il
    prompt solo per stimarne i token.
    """
    base_scope = getattr(client, "rate_scope", None)
    if not base_scope:
        return True
    tpm, rpm, rpd = resolve_limits_for_scope(base_scope)
    rotation_keys = getattr(client, "rotation_keys", None) or []
    if len(rotation_keys) <= 1:
        return _rate_limiter.has_room(base_scope, tpm, rpm, rpd, 0)
    return any(
        _rate_limiter.has_room(f"{base_scope}#{k['fingerprint']}", tpm, rpm, rpd, 0)
        for k in rotation_keys
    )


def generate_with_limits(
    client: OllamaClient | GeminiClient,
    settings: dict[str, str],
    prompt: str,
    temperature: float,
    stop_event: threading.Event | None = None,
    max_output_tokens: int | None = None,
) -> str:
    # Lo scope (provider, modello) è attaccato dall'unico punto di costruzione
    # dei client, _build_client(): un client costruito altrove (es. i probe di
    # test in routes/providers.py) semplicemente non ha limiti da applicare.
    base_scope = getattr(client, "rate_scope", None)
    tpm, rpm, rpd = resolve_limits_for_scope(base_scope)
    prompt_tokens = _estimate_tokens(prompt)

    # Both clients accept timeout/stop_event uniformly, so Stop and hang
    # protection behave the same regardless of provider.
    kwargs: dict = {"timeout": int(settings.get("eval_timeout_sec", "120"))}
    if stop_event is not None:
        kwargs["stop_event"] = stop_event
    if max_output_tokens is not None:
        kwargs["max_output_tokens"] = max_output_tokens

    rotation_keys = getattr(client, "rotation_keys", None) or []
    if len(rotation_keys) <= 1:
        # 0 o 1 chiave: nessuna rotazione da fare. Percorso INVARIATO rispetto
        # a prima dell'introduzione della rotazione multi-chiave.
        _rate_limiter.consume(base_scope, tpm, rpm, rpd, prompt_tokens, stop_event=stop_event)
        response = client.generate(prompt, temperature=temperature, **kwargs)
        _rate_limiter.add_output_tokens(base_scope, _estimate_tokens(response))
        return response

    # Rotazione fra più chiavi dello stesso provider (B2): round-robin fra
    # quelle con budget libero PRIMA di consumare, così una chiamata che
    # sforerebbe il budget di k0 prova k1 invece di aspettare — è ciò per cui
    # esiste questa funzione: con un solo giudice cloud a 500 richieste/giorno
    # e un substrato di 700 item, una ripetizione basta a fermare l'intera
    # campagna a metà con RateLimitTimeout (services/judge_campaign.py).
    n = len(rotation_keys)
    start_idx = _rate_limiter.next_key_index(base_scope, n)
    for offset in range(n):
        key_info = rotation_keys[(start_idx + offset) % n]
        key_scope = f"{base_scope}#{key_info['fingerprint']}"
        if not _rate_limiter.has_room(key_scope, tpm, rpm, rpd, prompt_tokens):
            continue
        client.api_key = key_info["key"]
        _rate_limiter.consume(key_scope, tpm, rpm, rpd, prompt_tokens, stop_event=stop_event)
        try:
            response = client.generate(prompt, temperature=temperature, **kwargs)
        except Exception as exc:
            if not _is_quota_error(exc):
                raise
            # Il PROVIDER (non il nostro contatore) ha respinto per quota:
            # raffreddamento breve (mark_rejected), MAI un salto forzato del
            # contatore al limite configurato — vedi la docstring di
            # mark_rejected per il perché quella scorciatoia rendeva
            # inefficaci sia l'aumento del limite sia il reset manuale.
            # Il testo grezzo dell'eccezione è loggato per intero, non solo
            # "quota": è l'unico modo di scoprire in futuro se il rifiuto era
            # davvero il tetto giornaliero o qualcos'altro che la ricerca per
            # sottostringa ha classificato come tale.
            cooldown = _rate_limiter.mark_rejected(key_scope)
            logger.warning(
                "Chiave '%s' (scope '%s') respinta: %s — raffreddamento %.0fs, provo la successiva.",
                key_info["label"] or key_info["fingerprint"], key_scope, exc, cooldown,
            )
            continue
        _rate_limiter.mark_accepted(key_scope)
        _rate_limiter.add_output_tokens(key_scope, _estimate_tokens(response))
        return response

    # Nessuna chiave aveva budget libero (o tutte respinte per quota in questo
    # giro): ricade sul comportamento di sempre — bloccante sulla chiave meno
    # carica, che attende ed eventualmente solleva RateLimitTimeout, esattamente
    # come un provider a chiave singola. È il caso "tutte le chiavi esaurite",
    # non un errore di programmazione: la campagna va in pausa, non in crash.
    fallback = min(
        rotation_keys,
        key=lambda k: _rate_limiter.snapshot(f"{base_scope}#{k['fingerprint']}").get("day_requests", 0),
    )
    key_scope = f"{base_scope}#{fallback['fingerprint']}"
    client.api_key = fallback["key"]
    _rate_limiter.consume(key_scope, tpm, rpm, rpd, prompt_tokens, stop_event=stop_event)
    try:
        response = client.generate(prompt, temperature=temperature, **kwargs)
    except Exception as exc:
        if _is_quota_error(exc):
            # Nessuna chiave a cui girare oltre: si registra comunque il
            # raffreddamento (utile al prossimo giro) e si propaga
            # l'eccezione originale — stesso trattamento che avrebbe un
            # provider a chiave singola.
            cooldown = _rate_limiter.mark_rejected(key_scope)
            logger.warning(
                "Chiave '%s' (scope '%s') respinta: %s — raffreddamento %.0fs (nessuna chiave alternativa).",
                fallback["label"] or fallback["fingerprint"], key_scope, exc, cooldown,
            )
        raise
    _rate_limiter.mark_accepted(key_scope)
    _rate_limiter.add_output_tokens(key_scope, _estimate_tokens(response))
    return response