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

from ..database import get_db
from .llm_client import (
    get_llm_client,
    generate_with_limits,
    rate_limiter_snapshot,
    RateLimitTimeout,
)

logger = logging.getLogger(__name__)

# If this many items IN A ROW fail evaluation completely (not just a
# malformed-JSON retry — a real error like an invalid API key or an
# unreachable provider), the whole job aborts instead of grinding through
# every remaining pending item with the same doomed retries. Resets to 0 on
# any item that gets a response at all (even a suspicious/-1 one), so a
# single transient blip doesn't trip it.
_MAX_CONSECUTIVE_FAILURES = 3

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

SCORING RULES — read carefully:
- Use INTEGER values from 0 to 100 (whole numbers only, NOT decimals, NOT fractions).
- 0 = completely wrong/missing, 50 = partially correct, 100 = perfect.
- Examples of valid scores: 0, 25, 50, 75, 100.
- Examples of INVALID scores: 0.5, 1.0, true, "high".

METRICS:
- answer_correctness: factual alignment with the expected answer (0-100 integer).
- context_relevance: how useful the retrieved contexts are for answering the query (0-100 integer).
- faithfulness: whether the answer is grounded in the provided contexts, no hallucinations (0-100 integer).
- answer_relevance: directness and pertinence of the answer to the user query (0-100 integer).

{context_note}

Return ONLY this JSON object with your integer scores, no text before or after:
{{"answer_correctness": 75, "context_relevance": 80, "faithfulness": 90, "answer_relevance": 85}}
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

    # 1. Try direct parse first (works when format="json" is used with Ollama)
    try:
        value = json.loads(text)
        if isinstance(value, dict):
            return value
    except json.JSONDecodeError:
        pass

    # 2. Strip markdown code fences
    cleaned = re.sub(r"^```(?:json)?\s*", "", text)
    cleaned = re.sub(r"\s*```\s*$", "", cleaned).strip()
    try:
        value = json.loads(cleaned)
        if isinstance(value, dict):
            return value
    except json.JSONDecodeError:
        pass

    # 3. Regex fallback for JSON embedded in prose
    pattern = r"\{[^{}]*(?:\{[^{}]*\}[^{}]*)*\}"
    for match in re.findall(pattern, cleaned, re.DOTALL):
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
        f = float(value)
        # Detect 0-1 scale (model returned e.g. 0.75 instead of 75)
        # Only apply when value is strictly between 0 and 1 exclusive,
        # OR is exactly 1.0 but context suggests 0-1 scale (e.g. 1.0 not 1).
        # Heuristic: if the raw value has a decimal point and is <= 1.0, rescale.
        if isinstance(value, float) and 0.0 <= f <= 1.0:
            return int(round(f * 100))
        # String like "0.75"
        if isinstance(value, str) and "." in value:
            f2 = float(value)
            if 0.0 <= f2 <= 1.0:
                return int(round(f2 * 100))
        return max(0, min(100, int(f)))
    except (TypeError, ValueError):
        return 0


def _scores_suspicious(score: dict) -> bool:
    values = [
        score.get("answer_correctness"),
        score.get("context_relevance"),
        score.get("faithfulness"),
        score.get("answer_relevance"),
    ]
    if any(v == -1 for v in values):
        return True
    if any(v is None for v in values):
        return False
    if len(set(values)) != 1:
        return False
    return values[0] in (0, 1)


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

    last_error: Exception | None = None
    parse_error_seen = False
    for attempt in range(1, 4):
        if stop_event and stop_event.is_set():
            return None

        try:
            raw = generate_with_limits(client, settings, prompt, temperature, stop_event=stop_event)
            logger.info("Ollama raw response (attempt %d): %r", attempt, raw[:500])
            parsed = _extract_json(raw)
            if not parsed:
                parse_error_seen = True
                logger.warning("Could not parse evaluation JSON (attempt %d): %r", attempt, raw[:500])
            else:
                score = {
                    "answer_correctness": max(0, min(100, _coerce_score(parsed.get("answer_correctness", 0)))),
                    "context_relevance":  max(0, min(100, _coerce_score(parsed.get("context_relevance", 0)))),
                    "faithfulness":       max(0, min(100, _coerce_score(parsed.get("faithfulness", 0)))),
                    "answer_relevance":   max(0, min(100, _coerce_score(parsed.get("answer_relevance", 0)))),
                }
                if _scores_suspicious(score):
                    logger.warning("Suspicious eval scores; marking as -1 for retry")
                    return {
                        "answer_correctness": -1,
                        "context_relevance": -1,
                        "faithfulness": -1,
                        "answer_relevance": -1,
                    }
                return score
        except StopIteration:
            # OllamaClient raises StopIteration on cancel — propagate as cancellation
            return None
        except RateLimitTimeout:
            # Non ritentabile: il budget è saturo, riprovare sbatterebbe contro lo
            # stesso muro moltiplicando l'attesa (3 tentativi × 3 item × max_wait).
            # Propaga subito, così il job fallisce con un messaggio azionabile.
            raise
        except Exception as exc:
            last_error = exc
            logger.warning("Evaluation attempt %d failed: %s", attempt, exc)

        if attempt < 3:
            # Interruptible sleep between retries
            for _ in range(6):  # 6 × 0.5s = 3s total
                if stop_event and stop_event.is_set():
                    return None
                time.sleep(0.5)

    if parse_error_seen:
        logger.warning("Evaluation parse failed after retries; returning -1 scores")
        return {
            "answer_correctness": -1,
            "context_relevance": -1,
            "faithfulness": -1,
            "answer_relevance": -1,
        }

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
    # Stato del budget in apertura: se il job poi si ferma, il terminale mostra
    # subito quanto margine c'era invece di lasciare l'utente al buio.
    logger.info(
        "Rate limiter: %s | limiti tpm=%s rpm=%s rpd=%s",
        rate_limiter_snapshot(),
        settings.get("llm_tpm", "0"), settings.get("llm_rpm", "0"), settings.get("llm_rpd", "0"),
    )

    total = len(pending)

    # Tick iniziale PRIMA del primo item: pubblica il totale reale e porta il job
    # da 'pending' a 'running'. Senza questo il job resta a total=0 per tutta la
    # durata del primo item (e per sempre se quel item non finisce mai), e la UI
    # non mostra nemmeno il pulsante Stop.
    if progress_callback and progress_callback(0, total, "") is False:
        logger.info("Evaluation for run %d cancelled before starting", run_id)
        return

    consecutive_failures = 0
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

            consecutive_failures += 1
            logger.warning(
                "Skipping result_id=%d (evaluation failed) [%d/%d consecutive failures]",
                row["id"], consecutive_failures, _MAX_CONSECUTIVE_FAILURES,
            )
            if consecutive_failures >= _MAX_CONSECUTIVE_FAILURES:
                msg = (
                    f"Evaluation aborted for run {run_id}: {consecutive_failures} items in a row "
                    f"failed evaluation using evaluator model '{evaluator_model}' ({provider}). "
                    "This usually means the LLM provider is unreachable or its API key/credentials "
                    "are invalid — check Settings and retry. No evaluations were lost: "
                    "already-evaluated items are unaffected, and skipped items stay pending."
                )
                logger.error(msg)
                raise RuntimeError(msg)
            continue

        consecutive_failures = 0

        if score and _scores_suspicious(score):
            logger.info("Suspicious eval scores for result_id=%d; retrying", row["id"])
            retry_score = _evaluate_single(item, settings, stop_event=stop_event)
            if retry_score is not None:
                score = retry_score
            else:
                logger.warning("Retry eval failed for result_id=%d; keeping original score", row["id"])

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