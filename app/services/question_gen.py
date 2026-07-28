"""
Generates question/answer pairs from document content using an LLM.
Returns a list of dicts: {query, expected_answer, source_file, category}.
"""
from __future__ import annotations

import json
import logging
import re
import threading

from ..database import get_db
from .llm_client import get_llm_client, generate_with_limits

logger = logging.getLogger(__name__)

_GENERATION_PROMPT = """Sei un esperto nella creazione di dataset di valutazione per sistemi RAG.

Dato il seguente testo estratto dal documento "{source_file}", genera esattamente {n} domande e risposte.

{category_prompt}

{existing_queries_text}

Le domande devono:
- Essere specifiche e basate sul contenuto del testo
- Avere una risposta verificabile nel testo
- Variare in complessità (fattuali, inferenziali, comparative)
- Essere scritte nella stessa lingua del testo

Rispondi SOLO con un array JSON valido, nessun testo prima o dopo:
[
  {{
    "query": "...",
    "expected_answer": "...",
    "category": "{category_name}"
  }}
]

TESTO:
{text}
"""


def _extract_json_array(text: str) -> list[dict]:
    """Extract first JSON array from LLM output."""
    text = text.strip()
    # Strip markdown code fences if present
    text = re.sub(r"^```(?:json)?\s*", "", text)
    text = re.sub(r"\s*```$", "", text)
    match = re.search(r"\[.*\]", text, re.DOTALL)
    if not match:
        return []
    try:
        return json.loads(match.group())
    except json.JSONDecodeError as exc:
        logger.warning("JSON parse error in question generation: %s", exc)
        return []


def generate_questions_from_document(
    content: str,
    source_file: str,
    settings: dict[str, str],
    n_questions: int = 5,
    category_name: str = "standard",
    category_prompt: str = "Genera domande fattuali e dirette sulle informazioni principali del testo.",
    existing_queries: list[str] = [],
    stop_event: threading.Event | None = None,
) -> list[dict]:
    """
    Generate n_questions QA pairs from document content.
    Returns list of {query, expected_answer, source_file, category}.
    """
    # Chunk if document is very long (keep first ~3000 words for context)
    words = content.split()
    if len(words) > 3000:
        content = " ".join(words[:3000])
        logger.info("Document truncated to 3000 words for question generation")

    # Fase 3: passa `conn` così, se `question_gen_provider_id` è valorizzato,
    # get_llm_client costruisce dal registry provider invece che dalle
    # impostazioni globali ollama_*/google_* (§7.3 — ruolo indipendente dal giudice).
    with get_db() as conn:
        client = get_llm_client(settings, role="question_gen", conn=conn)

    existing_queries_text = ""
    if existing_queries:
        truncated = [q[:80] + "..." if len(q) > 80 else q for q in existing_queries]
        existing_queries_text = (
            "Per evitare di ripetere argomenti, NON generare domande simili a queste già presenti nel dataset:\n- " 
            + "\n- ".join(truncated)
        )

    prompt = _GENERATION_PROMPT.format(
        source_file=source_file,
        n=n_questions,
        text=content,
        category_prompt=category_prompt,
        category_name=category_name,
        existing_queries_text=existing_queries_text,
    )

    try:
        raw = generate_with_limits(client, settings, prompt, 0.7, stop_event=stop_event)
        items = _extract_json_array(raw)
    except StopIteration:
        raise
    except Exception as exc:
        logger.error("LLM call failed during question generation: %s", exc)
        raise RuntimeError(f"LLM call failed during question generation: {exc}") from exc

    results = []
    for item in items:
        if not isinstance(item, dict):
            continue
        query = item.get("query", "").strip()
        answer = item.get("expected_answer", "").strip()
        if query and answer:
            results.append({
                "query": query,
                "expected_answer": answer,
                "source_file": source_file,
                "category": item.get("category", "standard"),
            })

    if not results:
        raise ValueError(
            f"No valid questions generated for '{source_file}'. "
            "The model response was empty or not a valid JSON array with query/expected_answer fields."
        )

    logger.info("Generated %d questions from %s", len(results), source_file)
    return results
