"""
Evaluator service.
Uses an LLM-as-judge to score run results on 4 metrics (0-100 each).
Works with both Ollama and Google Gemini.
"""
from __future__ import annotations

import json
import logging
import re
import time

import threading as _threading

from ..database import get_db
from .llm_client import get_llm_client, generate_with_limits

logger = logging.getLogger(__name__)

_EVAL_PROMPT = """You are an expert evaluator for RAG (Retrieval-Augmented Generation) systems.

Evaluate the generated answer using the four metrics below and return ONLY valid JSON.

QUERY:
{query}

EXPECTED ANSWER:
{expected_answer}

GENERATED ANSWER:
{generated_answer}

RETRIEVED CONTEXTS:
{contexts}

Scoring range: integer 0-100 for each metric.

- answer_correctness: factual alignment with the expected answer.
- context_relevance: how useful the retrieved contexts are for answering the query.
- faithfulness: whether the answer is grounded in the provided contexts (no hallucinations).
- answer_relevance: directness and pertinence of the answer to the user query.

{context_note}

Return ONLY this JSON object, no text before or after:
{{"answer_correctness": 0, "context_relevance": 0, "faithfulness": 0, "answer_relevance": 0}}
"""


def _extract_context_texts(value: object, text_keys: set[str]) -> list[str]:
    texts: list[str] = []
    if isinstance(value, str):
        if value.strip():
            texts.append(value)
        return texts
    if isinstance(value, dict):
        for key, val in value.items():
            if key in text_keys and isinstance(val, str) and val.strip():
                texts.append(val)
            else:
                texts.extend(_extract_context_texts(val, text_keys))
        return texts
    if isinstance(value, list):
        for item in value:
            texts.extend(_extract_context_texts(item, text_keys))
        return texts
    return texts


def _contexts_have_text(contexts: list) -> bool:
    if not contexts:
        return False

    # Chiavi comuni per il testo in vari standard (incluso Langchain, OpenAI, etc.)
    text_keys = {"text", "content", "page_content", "document", "snippet"}
    return bool(_extract_context_texts(contexts, text_keys))


def _extract_json(text: str) -> dict | None:
    text = text.strip()
    text = re.sub(r"^```(?:json)?\s*", "", text)
    text = re.sub(r"\s*```$", "", text)
    pattern = r"\{[^{}]*(?:\{[^{}]*\}[^{}]*)*\}"
    for match in re.findall(pattern, text, re.DOTALL):
        try:
            value = json.loads(match)
            if isinstance(value, dict):
                return value
        except json.JSONDecodeError:
            continue
    return None


def _coerce_score(value: object) -> int:
    try:
        if value is None:
            return 0
        return int(float(value))
    except (TypeError, ValueError):
        return 0


def _evaluate_single(item: dict, settings: dict[str, str], stop_event=None) -> dict | None:
    contexts = item.get("retrieved_contexts") or []
    if isinstance(contexts, str):
        try:
            contexts = json.loads(contexts)
        except Exception:
            contexts = [contexts]
    text_keys = {"text", "content", "page_content", "document", "snippet"}
    extracted_texts = _extract_context_texts(contexts, text_keys)
    if extracted_texts:
        contexts_text = "\n\n".join(extracted_texts)
    else:
        contexts_text = "\n".join(str(c) for c in contexts) if contexts else "No contexts retrieved"

    if not _contexts_have_text(contexts):
        context_note = (
            "IMPORTANT: The retrieved contexts contain only metadata (titles, URLs, scores) "
            "without the actual document text. Therefore, it is IMPOSSIBLE to reliably assess "
            "faithfulness and context relevance. For this evaluation ONLY, set:\n"
            "- context_relevance = 0\n"
            "- faithfulness = 0\n"
            "Still evaluate answer_correctness and answer_relevance normally by comparing "
            "EXPECTED ANSWER and GENERATED ANSWER.\n"
            "These two scores will be 0 by default for runs where full texts are not exposed, "
            "ensuring consistent comparisons."
        )
    else:
        context_note = ""

    prompt = _EVAL_PROMPT.format(
        query=item.get("query", ""),
        expected_answer=item.get("expected_answer", ""),
        generated_answer=item.get("generated_answer", ""),
        contexts=contexts_text,
        context_note=context_note,
    )

    temperature = float(settings.get("eval_temperature", "0.2"))
    client = get_llm_client(settings, role="evaluator")
    provider = settings.get("llm_provider", "ollama")

    # Timeout configurabile
    llm_timeout = int(settings.get("eval_timeout_sec", "120" if provider == "ollama" else "60"))

    last_error = None
    for attempt in range(1, 4):
        if stop_event and stop_event.is_set():
            logger.info("Evaluation cancelled before attempt %d", attempt)
            return None

        try:
            raw = generate_with_limits(
                client,
                settings,
                prompt,
                temperature,
                stop_event=stop_event,
                timeout_sec=llm_timeout,
            )
        except Exception as exc:
            last_error = exc
            logger.warning("generate_with_limits error (attempt %d): %s", attempt, exc)
            raw = None

        if raw is None:
            if stop_event and stop_event.is_set():
                logger.info("Evaluation cancelled during LLM call at attempt %d", attempt)
                return None
            logger.warning("Empty response from LLM (attempt %d)", attempt)
            # continua il retry
        else:
            parsed = _extract_json(raw)
            if parsed:
                return {
                    "answer_correctness": max(0, min(100, _coerce_score(parsed.get("answer_correctness", 0)))),
                    "context_relevance":  max(0, min(100, _coerce_score(parsed.get("context_relevance", 0)))),
                    "faithfulness":       max(0, min(100, _coerce_score(parsed.get("faithfulness", 0)))),
                    "answer_relevance":   max(0, min(100, _coerce_score(parsed.get("answer_relevance", 0)))),
                }
            else:
                logger.warning("Could not parse evaluation JSON (attempt %d): %s", attempt, raw[:200])
                last_error = None

        # Retry sleep interrompibile
        if attempt < 3:
            for _ in range(6):  # 3 secondi totali
                if stop_event and stop_event.is_set():
                    return None
                time.sleep(0.5)

    if last_error is not None:
        logger.error("Evaluation error after retries: %s", last_error)
    return None


def evaluate_run(run_id: int, settings: dict[str, str], progress_callback=None, stop_event=None) -> None:
    """
    Evaluate all un-evaluated successful results for a run.
    Inserts rows into `evaluations` table.

    stop_event: threading.Event — when set, the current LLM call is abandoned
    as soon as possible (within poll_interval, default 0.5s).
    """
    with get_db() as conn:
        pending = conn.execute(
            """SELECT rr.* FROM run_results rr
               LEFT JOIN evaluations e ON e.result_id = rr.id
               WHERE rr.run_id = ? AND rr.is_selected = 1 AND rr.status = 'success' AND e.id IS NULL""",
            (run_id,),
        ).fetchall()

    if not pending:
        logger.info("No pending evaluations for run %d", run_id)
        return

    provider = settings.get("llm_provider", "ollama")
    evaluator_model = (
        settings.get("evaluator_model", "").strip()
        or (settings.get("google_model") if provider == "google" else settings.get("ollama_model", ""))
    )

    logger.info("Evaluating run %d: %d items with %s/%s", run_id, len(pending), provider, evaluator_model)

    total = len(pending)
    for i, row in enumerate(pending):
        # Check stop before each item
        if stop_event and stop_event.is_set():
            logger.info("Evaluation for run %d cancelled before item %d", run_id, i)
            return

        item = dict(row)
        score = _evaluate_single(item, settings, stop_event=stop_event)

        # _evaluate_single returns None on cancel too — check stop_event to distinguish
        if score is None:
            if stop_event and stop_event.is_set():
                logger.info("Evaluation for run %d cancelled during item %d", run_id, i)
                return
            logger.warning("Skipping result_id=%d (evaluation failed)", row["id"])
            continue

        with get_db() as conn:
            conn.execute(
                """INSERT OR REPLACE INTO evaluations
                   (result_id, evaluator_model, answer_correctness, context_relevance, faithfulness, answer_relevance)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (
                    row["id"],
                    evaluator_model,
                    score["answer_correctness"],
                    score["context_relevance"],
                    score["faithfulness"],
                    score["answer_relevance"],
                ),
            )

        if progress_callback:
            should_continue = progress_callback(i + 1, total, row["query"])
            if should_continue is False:
                logger.info("Evaluation for run %d cancelled by progress_callback", run_id)
                return

        # Interruptible delay for cloud rate-limiting
        if provider == "google":
            for _ in range(10):  # 10 × 0.1s = 1s total, interruptible
                if stop_event and stop_event.is_set():
                    return
                time.sleep(0.1)

    logger.info("Evaluation complete for run %d", run_id)