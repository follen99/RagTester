"""
RAG runner service.
Queries a RAG endpoint (OpenAI-compatible /v1/chat/completions or custom /api/chat)
for each golden item and stores results in the DB.
"""
from __future__ import annotations

import asyncio
import json
import logging
import re
import time
from typing import Generator
from datetime import datetime, timezone

import httpx

import ast

from ..database import get_db

logger = logging.getLogger(__name__)

_OPENAI_CHAT_PATH = "/v1/chat/completions"
_CUSTOM_CHAT_PATH = "/api/chat"

# Tentativi per singola domanda. Un 502 transitorio non deve bruciare
# definitivamente un item: prima ne bastava uno per perderlo (run 46: 47 item
# su 100 persi così). Vedi doc/patch.md sezione A2.
_MAX_QUERY_ATTEMPTS = 3
_RETRY_BACKOFF_SEC = (2.0, 5.0)  # attesa prima del 2° e del 3° tentativo

# Se questi item CONSECUTIVI falliscono anche dopo i retry, l'endpoint è di
# fatto giù: si interrompe invece di macinare tutte le domande restanti a 60s
# di timeout ciascuna. Si azzera al primo item riuscito.
_MAX_CONSECUTIVE_ITEM_FAILURES = 3

# 4xx "definitivi": riprovare non cambierà nulla (endpoint errato, payload non
# accettato). 408 e 429 sono invece transitori e vanno ritentati.
_NON_RETRYABLE_RE = re.compile(r"\b(4\d{2})\b")
_RETRYABLE_4XX = {"408", "429"}


def _is_retryable_error(message: str) -> bool:
    """False solo per errori client permanenti; timeout/5xx/rete → True."""
    match = _NON_RETRYABLE_RE.search(message or "")
    if match and match.group(1) not in _RETRYABLE_4XX:
        return False
    return True


def _decisive_error(answer: str, raw_response: str) -> str:
    """
    L'errore che ha determinato l'esito, cioè quello del fallback custom.

    Serve perché il messaggio d'errore riporta ora **entrambi** i tentativi (C3):
    su un endpoint che espone solo `/api/chat`, il path OpenAI-compatible
    risponde sempre 404: classificare sulla stringa completa farebbe leggere quel
    404 come "errore client permanente" e disattiverebbe i retry proprio sui 502
    transitori che il fix A2 deve intercettare.
    """
    try:
        data = json.loads(raw_response)
        if isinstance(data, dict) and data.get("custom_attempt"):
            return str(data["custom_attempt"])
    except Exception:
        pass
    return answer


async def _interruptible_sleep(seconds: float, stop_event) -> None:
    """Attesa a fette, così lo Stop non deve aspettare tutto il backoff."""
    waited = 0.0
    while waited < seconds:
        if stop_event and stop_event.is_set():
            raise asyncio.CancelledError("stop requested during retry backoff")
        await asyncio.sleep(0.1)
        waited += 0.1


def _get_hardware_info() -> dict:
    """Collect a snapshot of system hardware (CPU, RAM, GPU, VRAM)."""
    info = {
        "cpu_model": None,
        "ram_total_gb": None,
        "gpu_model": None,
        "vram_total_gb": None,
    }
    # CPU & RAM via psutil
    try:
        import platform
        import psutil
        # platform.processor() e' il modello; psutil.cpu_freq().max e' una
        # FREQUENZA e finiva erroneamente in cpu_model prima di essere sovrascritta.
        info["cpu_model"] = platform.processor() or None
        mem = psutil.virtual_memory()
        info["ram_total_gb"] = round(mem.total / (1024 ** 3), 1)
    except Exception:
        pass

    # GPU info via GPUtil or torch
    try:
        import GPUtil
        gpus = GPUtil.getGPUs()
        if gpus:
            gpu = gpus[0]  # take first
            info["gpu_model"] = gpu.name
            info["vram_total_gb"] = round(gpu.memoryTotal / 1024, 1)
    except Exception:
        try:
            import torch
            if torch.cuda.is_available():
                info["gpu_model"] = torch.cuda.get_device_name(0)
                mem_bytes = torch.cuda.get_device_properties(0).total_memory
                info["vram_total_gb"] = round(mem_bytes / (1024 ** 3), 1)
        except Exception:
            pass

    # Fallback: nvidia-smi subprocess? Not done for brevity.
    return {k: v for k, v in info.items() if v is not None}  # remove None keys


async def _query_rag(
    endpoint: str,
    query: str,
    timeout: int = 60,
    stop_event=None,
    top_k: int | None = None,
) -> tuple[str, list[str], float, str]:
    """
    Query RAG endpoint. Tries OpenAI-compatible format first, then custom.
    Returns (answer, contexts, latency_sec, raw_response_json_string).

    top_k is sent to the RAG so the retrieval depth recorded on the run is the
    one actually used. It used to be read from the run and never transmitted,
    which made every "top_k=3 vs top_k=10" comparison meaningless — the server
    silently kept its own default. See doc/patch.md section D1.

    If stop_event is set before or during the request, raises asyncio.CancelledError.
    """
    endpoint = endpoint.rstrip("/")
    start = time.monotonic()

    payload_openai = {
        "model": "rag",
        "messages": [{"role": "user", "content": query}],
        "stream": False,
    }
    if top_k:
        payload_openai["top_k"] = top_k

    # Check stop before even starting the HTTP call
    if stop_event and stop_event.is_set():
        raise asyncio.CancelledError("stop requested before query")

    # L'errore del PRIMO tentativo va conservato: veniva inghiottito da
    # `except Exception: pass` e l'errore riportato era sempre quello del
    # fallback /api/chat, quindi la causa reale sul path OpenAI-compatible
    # andava persa. Peggio: una risposta 200 con schema inatteso (KeyError su
    # choices[0].message.content) diventava indistinguibile da un endpoint
    # irraggiungibile. Vedi doc/patch.md sezione C3.
    openai_error: str | None = None

    async with httpx.AsyncClient(timeout=timeout) as client:
        # Try OpenAI-compatible endpoint
        try:
            # Run HTTP call and stop-event watcher concurrently; whichever
            # finishes first wins. If stop fires, we cancel the request.
            async def _openai_req():
                return await client.post(f"{endpoint}{_OPENAI_CHAT_PATH}", json=payload_openai)

            resp = await _race_or_stop(_openai_req(), stop_event)
            if resp.status_code == 200:
                data = resp.json()
                answer = data["choices"][0]["message"]["content"]
                contexts = _extract_contexts_openai(data)
                return answer, contexts, time.monotonic() - start, json.dumps(data, ensure_ascii=False)
            openai_error = f"HTTP {resp.status_code} su {_OPENAI_CHAT_PATH}"
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            openai_error = f"{type(exc).__name__} su {_OPENAI_CHAT_PATH}: {exc}"

        if stop_event and stop_event.is_set():
            raise asyncio.CancelledError("stop requested after openai attempt")

        # Try custom /api/chat
        try:
            payload_custom = {"message": query}
            if top_k:
                payload_custom["top_k"] = top_k

            async def _custom_req():
                r = await client.post(f"{endpoint}{_CUSTOM_CHAT_PATH}", json=payload_custom)
                r.raise_for_status()
                return r

            resp = await _race_or_stop(_custom_req(), stop_event)
            data = resp.json()
            answer = data.get("response") or data.get("message") or str(data)
            contexts = data.get("contexts") or data.get("retrieved_contexts") or []
            return answer, contexts, time.monotonic() - start, json.dumps(data, ensure_ascii=False)
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            custom_error = f"{type(exc).__name__} su {_CUSTOM_CHAT_PATH}: {exc}"
            # Entrambe le cause, non solo l'ultima: senza la prima non si
            # distingue "endpoint irraggiungibile" da "schema di risposta
            # inatteso sul path OpenAI-compatible".
            message = custom_error if not openai_error else f"{openai_error} | {custom_error}"
            return (
                f"ERROR: {message}",
                [],
                time.monotonic() - start,
                json.dumps(
                    {"error": message, "openai_attempt": openai_error, "custom_attempt": custom_error},
                    ensure_ascii=False,
                ),
            )


async def _race_or_stop(coro, stop_event):
    """
    Await `coro`, but if `stop_event` is set first, cancel the coroutine and
    raise asyncio.CancelledError. If stop_event is None, just awaits normally.
    """
    if stop_event is None:
        return await coro

    task = asyncio.ensure_future(coro)

    async def _watcher():
        # Poll the threading.Event at 100ms intervals — minimal overhead
        while not stop_event.is_set():
            await asyncio.sleep(0.1)
        task.cancel()

    watcher = asyncio.ensure_future(_watcher())
    try:
        result = await task
        return result
    except asyncio.CancelledError:
        raise asyncio.CancelledError("stop_event fired during HTTP request")
    finally:
        watcher.cancel()
        try:
            await watcher
        except asyncio.CancelledError:
            pass


def _extract_contexts_openai(data: dict) -> list[str]:
    """Extract context strings from an OpenAI-compatible response."""
    # Common patterns: usage.contexts, choices[0].message.context, etc.
    contexts = (
        data.get("contexts")
        or data.get("retrieved_contexts")
        or []
    )
    # Some implementations embed contexts in the message itself
    if not contexts:
        msg = data.get("choices", [{}])[0].get("message", {})
        contexts = msg.get("contexts") or msg.get("retrieved_contexts") or []
    return contexts if isinstance(contexts, list) else []


def _parse_retrieval_scores(contexts: list[str]) -> list[float]:
    scores = []
    for ctx in contexts:
        if "Score:" in ctx:
            try:
                score_str = ctx.split("Score:")[1].split(")")[0].strip()
                scores.append(float(score_str))
            except (IndexError, ValueError):
                pass
    return scores

def _extract_answer_and_sources(answer_text: str):
    """
    Tenta di parsare un testo che ha la forma di una dict Python con chiavi
    'answer' e 'sources'. Se riesce, restituisce (answer_pulita, lista_sources, lista_score).
    Altrimenti restituisce (answer_originale, [], []).
    """
    # Verifica rapida che inizi con '{' e contenga 'sources'
    if not (answer_text.startswith("{") and "'sources':" in answer_text):
        return answer_text, [], []

    try:
        parsed = ast.literal_eval(answer_text)
        if isinstance(parsed, dict):
            real_answer = parsed.get("answer", answer_text)
            sources = parsed.get("sources", [])
            # Estrai score se i sources sono liste di dict con 'score'
            scores = [
                s["score"] for s in sources
                if isinstance(s, dict) and "score" in s
            ]
            return real_answer, sources, scores
    except (ValueError, SyntaxError):
        pass
    return answer_text, [], []


async def _query_rag_with_retry(
    endpoint: str,
    query: str,
    top_k: int | None,
    stop_event,
) -> tuple[str, list, float, str, int, str | None]:
    """
    Come _query_rag, ma ritenta gli errori transitori.
    Restituisce anche il numero di tentativi e l'ultimo errore visto.

    L'ultimo errore viene riportato **anche quando l'item alla fine riesce**:
    è l'unica traccia del fatto che quella risposta è costata dei retry, cioè
    che l'endpoint stava traballando (doc/patch.md C5).
    """
    result: tuple[str, list, float, str] | None = None
    last_error: str | None = None

    for attempt in range(1, _MAX_QUERY_ATTEMPTS + 1):
        result = await _query_rag(endpoint, query, stop_event=stop_event, top_k=top_k)
        answer = result[0]

        if not answer.startswith("ERROR"):
            if attempt > 1:
                logger.info("Query riuscita al tentativo %d/%d.", attempt, _MAX_QUERY_ATTEMPTS)
            return (*result, attempt, last_error)

        last_error = answer[len("ERROR: "):] if answer.startswith("ERROR: ") else answer

        if not _is_retryable_error(_decisive_error(answer, result[3])):
            logger.warning(
                "Errore non ritentabile (client 4xx), nessun altro tentativo: %s",
                answer[:200],
            )
            return (*result, attempt, last_error)

        if attempt < _MAX_QUERY_ATTEMPTS:
            backoff = _RETRY_BACKOFF_SEC[min(attempt - 1, len(_RETRY_BACKOFF_SEC) - 1)]
            logger.warning(
                "Tentativo %d/%d fallito (%s). Riprovo fra %.0fs.",
                attempt, _MAX_QUERY_ATTEMPTS, answer[:150], backoff,
            )
            await _interruptible_sleep(backoff, stop_event)

    logger.error("Query fallita dopo %d tentativi: %s", _MAX_QUERY_ATTEMPTS, result[0][:200])
    return (*result, _MAX_QUERY_ATTEMPTS, last_error)


async def run_tests_for_run(run_id: int, progress_callback=None, stop_event=None) -> None:
    """
    Execute all pending golden items for a run.
    Updates run_results rows in-place; safe to resume after interruption.

    stop_event: threading.Event — when set, the current HTTP request is
    cancelled as soon as possible and the run is marked 'cancelled'.
    """
    with get_db() as conn:
        run = conn.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
        if not run:
            raise ValueError(f"Run {run_id} not found")

        endpoint = run["endpoint"]
        top_k = run["top_k"] or 8

        pending = conn.execute(
            """SELECT * FROM run_results
               WHERE run_id = ? AND status = 'pending' AND is_selected = 1""",
            (run_id,),
        ).fetchall()

        if not run["hardware_info"]:
            hw_json = json.dumps(_get_hardware_info())
            conn.execute("UPDATE runs SET hardware_info = ? WHERE id = ?", (hw_json, run_id))

    if not pending:
        logger.info("No pending items for run %d", run_id)
        _mark_run_complete(run_id)
        return

    logger.info("Run %d: %d pending items against %s", run_id, len(pending), endpoint)
    _set_run_status(run_id, "running")

    total = len(pending)

    # Tick iniziale PRIMA del primo item — vedi evaluator.evaluate_run per il
    # razionale: pubblica il totale reale e porta il job da 'pending' a 'running'.
    if progress_callback and progress_callback(0, total, "", "pending") is False:
        logger.info("Run %d cancelled before starting", run_id)
        _set_run_status(run_id, "cancelled")
        return

    consecutive_failures = 0
    for i, row in enumerate(pending):
        # Check stop before each request
        if stop_event and stop_event.is_set():
            logger.info("Run %d cancelled before item %d", run_id, i)
            _set_run_status(run_id, "cancelled")
            return

        # Annuncia l'item PRIMA di sottometterlo al RAG: il tick post-item arriva
        # solo a risposta ricevuta, quindi senza questo il frontend evidenziava
        # sempre la domanda appena finita invece di quella in corso.
        if progress_callback and progress_callback(i, total, row["query"], "processing") is False:
            logger.info("Run %d cancelled before item %d", run_id, i)
            _set_run_status(run_id, "cancelled")
            return

        try:
            answer, contexts, latency, raw_response, attempts, last_error = await _query_rag_with_retry(
                endpoint, row["query"], top_k, stop_event
            )
        except asyncio.CancelledError:
            logger.info("Run %d cancelled mid-request at item %d", run_id, i)
            _set_run_status(run_id, "cancelled")
            return

        scores = _parse_retrieval_scores(contexts)

        if not contexts:
            answer, contexts_from_text, scores_from_text = _extract_answer_and_sources(answer)
            if contexts_from_text:
                contexts = contexts_from_text
                scores = scores_from_text

        token_count = len(answer.split())
        status = "error" if answer.startswith("ERROR") else "success"

        answered_at = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
        with get_db() as conn:
            conn.execute(
                """UPDATE run_results SET
                    generated_answer = ?, raw_response = ?, retrieved_contexts = ?, latency_sec = ?,
                    status = ?, n_retrieved = ?, retrieval_scores = ?, output_token_count = ?,
                    attempt_count = ?, last_error = ?, answered_at = ?
                WHERE id = ?""",
                (answer, raw_response, json.dumps(contexts, ensure_ascii=False), latency, status,
                 len(contexts), json.dumps(scores), token_count,
                 attempts, last_error, answered_at, row["id"])
            )

        if last_error and status == "success":
            logger.info(
                "Item %d riuscito al tentativo %d dopo un errore transitorio: %s",
                row["id"], attempts, last_error[:150],
            )

        if progress_callback:
            should_continue = progress_callback(i + 1, total, row["query"], status)
            if should_continue is False:
                logger.info("Run %d cancelled by user after item %d", run_id, i)
                _set_run_status(run_id, "cancelled")
                return

        # Circuit breaker: se l'endpoint è giù, fermarsi subito invece di
        # macinare ogni domanda restante a 3 tentativi × 60s di timeout.
        if status == "error":
            consecutive_failures += 1
            if consecutive_failures >= _MAX_CONSECUTIVE_ITEM_FAILURES:
                # Gli item non processati restano 'pending': la run risulterà
                # 'partial' e l'esecuzione è riprendibile appena l'endpoint torna.
                _mark_run_complete(run_id)
                msg = (
                    f"Esecuzione interrotta per run {run_id}: {consecutive_failures} domande "
                    f"consecutive fallite anche dopo {_MAX_QUERY_ATTEMPTS} tentativi ciascuna "
                    f"su {endpoint}. L'endpoint sembra non raggiungibile. Ultimo errore: "
                    f"{answer[:200]}. Le risposte già ottenute sono salvate e le domande "
                    f"restanti sono ancora 'pending': riavvia l'esecuzione per riprendere."
                )
                logger.error(msg)
                raise RuntimeError(msg)
        else:
            consecutive_failures = 0

    _check_top_k_honoured(run_id, top_k)
    _mark_run_complete(run_id)
    logger.info("Run %d complete", run_id)


def _check_top_k_honoured(run_id: int, top_k: int) -> None:
    """
    Warn if the RAG ignored the top_k we sent.

    Sending the parameter is not proof that it took effect: a server with its own
    hardcoded depth accepts the field and quietly ignores it, and the run would
    still be labelled "top_k=N" in every export. Comparing the retrieved counts
    is the only evidence available, so it gets logged explicitly.
    """
    if not top_k:
        return
    with get_db() as conn:
        row = conn.execute(
            """SELECT COUNT(*) AS n,
                      MIN(n_retrieved) AS lo,
                      MAX(n_retrieved) AS hi
                 FROM run_results
                WHERE run_id = ? AND status = 'success' AND n_retrieved IS NOT NULL""",
            (run_id,),
        ).fetchone()

    if not row or not row["n"]:
        return

    # Fewer contexts than requested is legitimate (the corpus may not have
    # enough matches); a constant count that never reaches top_k is the
    # signature of a server enforcing its own depth.
    if row["lo"] == row["hi"] and row["hi"] < top_k:
        logger.warning(
            "Run %d: richiesti top_k=%d ma il RAG ha restituito sempre %d contesti "
            "su %d domande. Il server sembra IGNORARE il parametro e usare la propria "
            "profondità: i confronti basati su top_k per questa run non sono validi.",
            run_id, top_k, row["hi"], row["n"],
        )
    else:
        logger.info(
            "Run %d: top_k=%d richiesto, contesti restituiti fra %d e %d.",
            run_id, top_k, row["lo"], row["hi"],
        )


def _set_run_status(run_id: int, status: str) -> None:
    now = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    field = "started_at" if status == "running" else "completed_at"
    with get_db() as conn:
        conn.execute(
            f"UPDATE runs SET status = ?, {field} = ? WHERE id = ?",
            (status, now, run_id),
        )


def resolve_run_completion_status(conn, run_id: int) -> str:
    """
    Derive the honest end status of a run from its results.

    'completed' used to be set unconditionally, so a run was labelled complete
    even with items still pending (because they were deselected) or with half
    its questions in error — see doc/patch.md section A1. The status is a pure
    function of run_results, so it can always be recomputed.

      partial               → some questions were never asked
      completed_with_errors → all asked, but some failed
      completed             → all asked and answered
    """
    row = conn.execute(
        """SELECT COUNT(*) AS total,
                  SUM(CASE WHEN status = 'pending' THEN 1 ELSE 0 END) AS pending,
                  SUM(CASE WHEN status = 'error'   THEN 1 ELSE 0 END) AS errors
             FROM run_results WHERE run_id = ?""",
        (run_id,),
    ).fetchone()

    if not row or not row["total"]:
        return "completed"
    if row["pending"]:
        return "partial"
    if row["errors"]:
        return "completed_with_errors"
    return "completed"


def reconcile_run_status(run_id: int) -> str | None:
    """
    Realign runs.status after an abnormal termination. Returns the new status,
    or None if nothing needed changing.

    Only touches runs still marked 'running'. A worker that died — unhandled
    exception, killed process — left the run stuck in 'running' forever: the UI
    hides the Ask button (`isRunning`) and restarts the poller on every open, and
    the only escape was "Emergency Reset Jobs", which acts on async_jobs and
    never on runs. See doc/patch.md section B4.

    A status already set to 'cancelled'/'completed'/... is deliberate and is left
    alone; the *why* of the failure lives in the job's error_msg, while the run
    status describes the state of the data.
    """
    with get_db() as conn:
        row = conn.execute("SELECT status FROM runs WHERE id = ?", (run_id,)).fetchone()
        if not row or row["status"] != "running":
            return None
        status = resolve_run_completion_status(conn, run_id)
        now = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
        conn.execute(
            "UPDATE runs SET status = ?, completed_at = ? WHERE id = ?",
            (status, now, run_id),
        )
    logger.warning(
        "Run %d era rimasta in stato 'running' dopo una terminazione anomala: "
        "riallineata a '%s'.", run_id, status,
    )
    return status


def _mark_run_complete(run_id: int) -> None:
    with get_db() as conn:
        status = resolve_run_completion_status(conn, run_id)
    if status != "completed":
        logger.warning(
            "Run %d chiusa come '%s': non tutte le domande risultano risposte con successo.",
            run_id, status,
        )
    _set_run_status(run_id, status)