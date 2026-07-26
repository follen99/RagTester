"""
RAG runner service.
Queries a RAG endpoint (OpenAI-compatible /v1/chat/completions or custom /api/chat)
for each golden item and stores results in the DB.
"""
from __future__ import annotations

import asyncio
import json
import logging
import time
from typing import Generator
from datetime import datetime, timezone

import httpx

import ast

from ..database import get_db

logger = logging.getLogger(__name__)

_OPENAI_CHAT_PATH = "/v1/chat/completions"
_CUSTOM_CHAT_PATH = "/api/chat"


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
        import psutil
        info["cpu_model"] = psutil.cpu_freq().max if hasattr(psutil, "cpu_freq") else None  # not ideal; use cpu_name if available?
        # Alternative: use platform
        import platform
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
) -> tuple[str, list[str], float, str]:
    """
    Query RAG endpoint. Tries OpenAI-compatible format first, then custom.
    Returns (answer, contexts, latency_sec, raw_response_json_string).

    If stop_event is set before or during the request, raises asyncio.CancelledError.
    """
    endpoint = endpoint.rstrip("/")
    start = time.monotonic()

    payload_openai = {
        "model": "rag",
        "messages": [{"role": "user", "content": query}],
        "stream": False,
    }

    # Check stop before even starting the HTTP call
    if stop_event and stop_event.is_set():
        raise asyncio.CancelledError("stop requested before query")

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
        except asyncio.CancelledError:
            raise
        except Exception:
            pass

        if stop_event and stop_event.is_set():
            raise asyncio.CancelledError("stop requested after openai attempt")

        # Try custom /api/chat
        try:
            payload_custom = {"message": query}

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
            return f"ERROR: {exc}", [], time.monotonic() - start, json.dumps({"error": str(exc)}, ensure_ascii=False)


async def _race_or_stop(coro, stop_event):
    """
    Await `coro`, but if `stop_event` is set first, cancel the coroutine and
    raise asyncio.CancelledError. If stop_event is None, just awaits normally.
    """
    if stop_event is None:
        return await coro

    loop = asyncio.get_event_loop()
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

    for i, row in enumerate(pending):
        # Check stop before each request
        if stop_event and stop_event.is_set():
            logger.info("Run %d cancelled before item %d", run_id, i)
            _set_run_status(run_id, "cancelled")
            return

        try:
            answer, contexts, latency, raw_response = await _query_rag(
                endpoint, row["query"], stop_event=stop_event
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

        with get_db() as conn:
            conn.execute(
                """UPDATE run_results SET
                    generated_answer = ?, raw_response = ?, retrieved_contexts = ?, latency_sec = ?,
                    status = ?, n_retrieved = ?, retrieval_scores = ?, output_token_count = ?
                WHERE id = ?""",
                (answer, raw_response, json.dumps(contexts, ensure_ascii=False), latency, status,
                 len(contexts), json.dumps(scores), token_count, row["id"])
            )

        if progress_callback:
            should_continue = progress_callback(i + 1, total, row["query"], status)
            if should_continue is False:
                logger.info("Run %d cancelled by user after item %d", run_id, i)
                _set_run_status(run_id, "cancelled")
                return

    _mark_run_complete(run_id)
    logger.info("Run %d complete", run_id)


def _set_run_status(run_id: int, status: str) -> None:
    now = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    field = "started_at" if status == "running" else "completed_at"
    with get_db() as conn:
        conn.execute(
            f"UPDATE runs SET status = ?, {field} = ? WHERE id = ?",
            (status, now, run_id),
        )


def _mark_run_complete(run_id: int) -> None:
    _set_run_status(run_id, "completed")