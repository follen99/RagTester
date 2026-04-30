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
from .llm_client import get_llm_client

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


def _contexts_have_text(contexts: list) -> bool:
    if not contexts:
        return False
        
    # Chiavi comuni per il testo in vari standard (incluso Langchain, OpenAI, etc.)
    text_keys = {"text", "content", "page_content", "document", "snippet"}
    
    for ctx in contexts:
        if isinstance(ctx, str) and ctx.strip():
            return True
        if isinstance(ctx, dict):
            for key in text_keys:
                val = ctx.get(key)
                if isinstance(val, str) and val.strip():
                    return True
    return False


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


def _evaluate_single(item: dict, settings: dict[str, str]) -> dict | None:
    contexts = item.get("retrieved_contexts") or []
    if isinstance(contexts, str):
        try:
            contexts = json.loads(contexts)
        except Exception:
            contexts = [contexts]
    contexts_text = "\n".join(str(c) for c in contexts) if contexts else "No contexts retrieved"

    if not _contexts_have_text(contexts):
        context_note = (
            "IMPORTANT: The retrieved contexts contain only metadata (titles, URLs, scores) "
            "without the actual document text. Therefore, it is IMPOSSIBLE to reliably assess "
            "faithfulness and context relevance. For this evaluation ONLY, set:\n"
            "- context_relevance = 0\n"
            "- faithfulness = 0\n"
            "These two scores will be 0 by default for all runs where full texts are not exposed, "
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

    try:
        raw = client.generate(prompt, temperature=temperature)
        parsed = _extract_json(raw)
        if not parsed:
            logger.warning("Could not parse evaluation JSON: %s", raw[:200])
            return None

        result = {
            "answer_correctness": max(0, min(100, int(parsed.get("answer_correctness", 0)))),
            "context_relevance":  max(0, min(100, int(parsed.get("context_relevance", 0)))),
            "faithfulness":       max(0, min(100, int(parsed.get("faithfulness", 0)))),
            "answer_relevance":   max(0, min(100, int(parsed.get("answer_relevance", 0)))),
        }
        return result
    except Exception as exc:
        logger.error("Evaluation error: %s", exc)
        return None


def evaluate_run(run_id: int, settings: dict[str, str], progress_callback=None) -> None:
    """
    Evaluate all un-evaluated successful results for a run.
    Inserts rows into `evaluations` table.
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
        item = dict(row)
        score = _evaluate_single(item, settings)
        if score is None:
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
                logger.info("Evaluation for run %d cancelled by user", run_id)
                return

        # Small delay to avoid rate-limiting on cloud providers
        if provider == "google":
            time.sleep(0.5)

    logger.info("Evaluation complete for run %d", run_id)
