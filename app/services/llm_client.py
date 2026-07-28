"""
LLM client abstraction.
Supports: Ollama (local) and Google Gemini (cloud).
Provider and model are resolved at call time from settings.
"""
from __future__ import annotations

import asyncio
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
# anteponono il proprio ragionamento al testo richiesto, dentro <think>...</think>.
# Senza rimuoverlo, _extract_json (evaluator.py) vedrebbe il ragionamento prima
# del JSON e fallirebbe se il JSON non è l'ultimo blocco {} del testo.
_THINK_TAG_RE = re.compile(r"<think>.*?</think>", re.DOTALL | re.IGNORECASE)


def _strip_reasoning(text: str) -> str:
    if not text:
        return text
    return _THINK_TAG_RE.sub("", text).strip()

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


def _seconds_to_utc_midnight() -> float:
    """Seconds until the next UTC midnight, when a per-day quota really resets."""
    now = datetime.now(timezone.utc)
    tomorrow = (now + timedelta(days=1)).replace(
        hour=0, minute=0, second=0, microsecond=0
    )
    return max(1.0, (tomorrow - now).total_seconds())


class RateLimiter:
    """
    Token/request budget shared by every LLM call in the process.

    Two properties matter for debuggability (see doc/patch.md section G3):
      * the per-day window is anchored to the UTC calendar day, not to process
        start — otherwise an exhausted RPD quota parks the worker for up to 24h
        counted from an arbitrary moment;
      * every wait is logged and bounded. A wait longer than `max_wait_seconds`
        raises RateLimitTimeout, so the job fails with an actionable message
        instead of hanging silently (which is exactly what happened: a job stuck
        at "0/?" for 45+ minutes with an empty log).
    """

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._minute_start = time.monotonic()
        self._day_key = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        self._minute_requests = 0
        self._day_requests = 0
        self._minute_tokens = 0

    def _reset_if_needed(self, now: float) -> None:
        if now - self._minute_start >= 60:
            self._minute_start = now
            self._minute_requests = 0
            self._minute_tokens = 0
        today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        if today != self._day_key:
            self._day_key = today
            self._day_requests = 0

    def snapshot(self) -> dict:
        """Current counters — for logging and diagnostics."""
        with self._lock:
            return {
                "minute_requests": self._minute_requests,
                "minute_tokens": self._minute_tokens,
                "day_requests": self._day_requests,
                "day_key": self._day_key,
            }

    def consume(
        self,
        tpm_limit: int,
        rpm_limit: int,
        rpd_limit: int,
        tokens: int,
        stop_event: threading.Event | None = None,
        max_wait_seconds: float | None = None,
    ) -> None:
        if tpm_limit <= 0 and rpm_limit <= 0 and rpd_limit <= 0:
            return

        # A single prompt larger than the whole per-minute token budget can never
        # fit: `_minute_tokens + tokens > tpm_limit` stays true even after a
        # reset, so waiting would loop forever. Drop the TPM check for this call
        # and let the provider answer — a real error beats an infinite wait.
        if tpm_limit > 0 and tokens > tpm_limit:
            logger.error(
                "Prompt stimato in %d token: supera da solo il limite TPM (%d). "
                "Controllo TPM ignorato per questa chiamata, altrimenti attenderebbe "
                "all'infinito. Riduci il prompt o alza llm_tpm.",
                tokens, tpm_limit,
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
            with self._lock:
                self._reset_if_needed(now)

                if tpm_limit > 0 and self._minute_tokens + tokens > tpm_limit:
                    wait_seconds = max(wait_seconds, (self._minute_start + 60) - now)
                    reason = f"TPM {self._minute_tokens}+{tokens}/{tpm_limit}"
                if rpm_limit > 0 and self._minute_requests + 1 > rpm_limit:
                    wait_seconds = max(wait_seconds, (self._minute_start + 60) - now)
                    reason = f"RPM {self._minute_requests}/{rpm_limit}"
                if rpd_limit > 0 and self._day_requests + 1 > rpd_limit:
                    wait_seconds = max(wait_seconds, _seconds_to_utc_midnight())
                    reason = f"RPD {self._day_requests}/{rpd_limit} (reset a mezzanotte UTC)"

                if wait_seconds <= 0:
                    self._minute_requests += 1
                    self._day_requests += 1
                    self._minute_tokens += tokens
                    if waiting_since is not None:
                        logger.info(
                            "Rate limit sbloccato dopo %.1fs di attesa.",
                            now - waiting_since,
                        )
                    return

            elapsed = now - started
            if elapsed + wait_seconds > max_wait_seconds:
                raise RateLimitTimeout(
                    f"Attesa del rate limiter troppo lunga: {reason} richiederebbe "
                    f"~{wait_seconds:.0f}s (limite {max_wait_seconds:.0f}s, "
                    f"gia attesi {elapsed:.0f}s). Alza i limiti in Impostazioni, "
                    f"cambia provider, oppure aumenta LLM_MAX_WAIT_SEC nel .env."
                )

            if waiting_since is None:
                waiting_since = now
                logger.warning(
                    "In attesa del rate limiter: %s — stimati %.0fs (max %.0fs).",
                    reason, wait_seconds, max_wait_seconds,
                )
                last_log = now
            elif now - last_log >= 15:
                logger.info(
                    "Ancora in attesa del rate limiter: %s — %.0fs trascorsi.",
                    reason, now - waiting_since,
                )
                last_log = now

            # Sleep in short slices so a stop_event or a limit reset is noticed
            # promptly instead of only after the whole wait elapses.
            time.sleep(min(wait_seconds, 0.5))

    def add_output_tokens(self, tokens: int) -> None:
        if tokens <= 0:
            return
        now = time.monotonic()
        with self._lock:
            self._reset_if_needed(now)
            self._minute_tokens += tokens


_rate_limiter = RateLimiter()


def rate_limiter_snapshot() -> dict:
    """Current shared-budget counters (diagnostics/logging)."""
    return _rate_limiter.snapshot()


def _estimate_tokens(text: str) -> int:
    if not text:
        return 0
    return max(1, len(text) // 4)


def _get_rate_limits(settings: dict[str, str]) -> tuple[int, int, int]:
    def _to_int(value: Any) -> int:
        try:
            return int(float(value))
        except (TypeError, ValueError):
            return 0

    tpm = _to_int(settings.get("llm_tpm", 0))
    rpm = _to_int(settings.get("llm_rpm", 0))
    rpd = _to_int(settings.get("llm_rpd", 0))
    return max(0, tpm), max(0, rpm), max(0, rpd)


class OllamaClient:
    def __init__(self, base_url: str, model: str):
        self.base_url = base_url.rstrip("/")
        self.model = model

    def generate(self, prompt: str, temperature: float = 0.7,
                 timeout: int = 120, stop_event: threading.Event | None = None) -> str:
        """
        Generate a response from Ollama.

        Automatically fits the prompt into the context window:
        - Computes the minimum num_ctx needed (capped at OLLAMA_MAX_CTX from .env).
        - If the prompt exceeds the usable budget (MAX_CTX * (1 - HEADROOM_PCT)),
          truncates the retrieved-contexts section intelligently.

        timeout:    hard wall-clock limit in seconds (default 120s).
        stop_event: threading.Event — when set, closes the httpx client immediately.
        """
        # Fit prompt to context window before sending
        fitted_prompt, num_ctx = _fit_prompt(prompt)
        logger.info(
            "Ollama generate: model=%s prompt=%d chars num_ctx=%d (max=%d headroom=%.0f%%)",
            self.model, len(fitted_prompt), num_ctx, _OLLAMA_MAX_CTX, _OLLAMA_HEADROOM_PCT * 100,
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
                "num_predict": 200,  # output is a small JSON — cap to save KV space for input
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

            return data.get("response", "").strip()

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
                 timeout: int = 120, stop_event: threading.Event | None = None) -> str:
        """
        The google-genai SDK call is fully blocking with no cancellation hook,
        so it's run on a background (daemon) thread. This lets us return as
        soon as stop_event fires or timeout elapses, without waiting for the
        SDK call itself to return — mirrors OllamaClient's cancellation
        semantics so both providers behave the same way under Stop.
        """
        from google import genai
        from google.genai import types as genai_types
        import os
        os.environ["GOOGLE_API_KEY"] = self.api_key

        outcome: dict = {}

        def _call():
            try:
                client = genai.Client()
                resp = client.models.generate_content(
                    model=self.model,
                    contents=prompt,
                    config=genai_types.GenerateContentConfig(
                        temperature=temperature,
                        max_output_tokens=2048,
                    ),
                )
                outcome["text"] = (resp.text or "").strip()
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
                 timeout: int = 120, stop_event: threading.Event | None = None) -> str:
        """
        POST {base_url}/chat/completions, payload OpenAI-compatible standard.

        Deliberatamente NESSUN forcing di JSON (`response_format` non
        impostato) e NESSUN troncamento del prompt: il percorso Ollama fa
        entrambe le cose (`format="json"`, `_fit_prompt` a OLLAMA_MAX_CTX), ma
        la baseline della campagna di tesi (Cap. 8) è Gemini, che non fa
        nessuna delle due — per restare comparabile come giudice, questo
        client si allinea al percorso Gemini, non a quello Ollama.
        """
        url = f"{self.base_url}/chat/completions"
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"

        payload = {
            "model": self.model,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": temperature,
            "max_tokens": 2048,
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
            if choices:
                message = choices[0].get("message") or {}
                text = message.get("content") or ""
            return _strip_reasoning(text)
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
        return GeminiClient(api_key=api_key, model=model)

    if kind == "ollama":
        base_url = (
            (provider.get("base_url") or "").strip()
            or settings.get("ollama_base_url")
            or "http://localhost:11434"
        )
        return OllamaClient(base_url=base_url, model=model)

    if kind == "openai_compatible":
        base_url = (provider.get("base_url") or "").strip()
        if not base_url:
            raise ValueError(
                "Un provider OpenAI-compatible richiede una Base URL "
                "(es. https://openrouter.ai/api/v1)."
            )
        return OpenAICompatibleClient(
            base_url=base_url, model=model, api_key=provider.get("api_key") or ""
        )

    raise ValueError(f"Tipo di provider sconosciuto: {kind}")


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


def generate_with_limits(
    client: OllamaClient | GeminiClient,
    settings: dict[str, str],
    prompt: str,
    temperature: float,
    stop_event: threading.Event | None = None,
) -> str:
    tpm, rpm, rpd = _get_rate_limits(settings)
    prompt_tokens = _estimate_tokens(prompt)
    _rate_limiter.consume(tpm, rpm, rpd, prompt_tokens, stop_event=stop_event)

    # Both clients accept timeout/stop_event uniformly, so Stop and hang
    # protection behave the same regardless of provider.
    kwargs: dict = {"timeout": int(settings.get("eval_timeout_sec", "120"))}
    if stop_event is not None:
        kwargs["stop_event"] = stop_event

    response = client.generate(prompt, temperature=temperature, **kwargs)
    _rate_limiter.add_output_tokens(_estimate_tokens(response))
    return response