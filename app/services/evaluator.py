"""
Evaluator service.
Uses an LLM-as-judge to score run results on 4 metrics (0-100 each).
Works with both Ollama and Google Gemini.
"""
from __future__ import annotations

import hashlib
import json
import logging
import re
import time
from dataclasses import dataclass

from ..database import get_db
from .evaluations import get_version
from .llm_client import (
    get_llm_client_for_version,
    generate_with_limits,
    rate_limiter_snapshot,
    resolve_limits_for_scope,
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

# Budget di output per tentativo di retry DOPO un JSON non interpretabile
# (vedi _evaluate_single): il tentativo 1 usa sempre il default del client.
# Copre qualunque giudice 'thinking' — locale o cloud — che esaurisce i token
# in ragionamento prima del JSON, senza dover riconoscere il modello per nome.
_RETRY_MAX_OUTPUT_TOKENS = {2: 1024, 3: 2048}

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


_SCORE_KEYS = (
    "answer_correctness",
    "context_relevance",
    "faithfulness",
    "answer_relevance",
)

# Impronta del prompt di valutazione, salvata su ogni riga di `evaluations`.
# Il protocollo sperimentale vieta di modificare _EVAL_PROMPT fra una run e
# l'altra (vedi doc/todos.md, vincoli non negoziabili): registrarne l'hash rende
# la cosa **verificabile** invece che solo dichiarata.
_PROMPT_HASH = hashlib.sha256(_EVAL_PROMPT.encode("utf-8")).hexdigest()[:12]


@dataclass
class Judgement:
    """
    Esito di una valutazione, con la traccia di come è stato prodotto.

    `scores` è tenuto separato dai metadati di proceso apposta: il confronto fra
    primo e secondo giudizio (`A3`) deve guardare i punteggi, non il testo grezzo
    o il numero di tentativi, che differiscono sempre.
    """
    scores: dict[str, int]
    raw: str | None = None
    attempts: int = 1
    temperature: float | None = None

    @property
    def failed(self) -> bool:
        """True se il giudice non ha prodotto un JSON interpretabile."""
        return all(self.scores.get(k) == -1 for k in _SCORE_KEYS)


def _parse_contexts(item: dict) -> list:
    contexts = item.get("retrieved_contexts") or []
    if isinstance(contexts, str):
        try:
            contexts = json.loads(contexts)
        except Exception:
            contexts = [contexts]
    return contexts


def _scores_suspicious(score: dict, contexts_have_text: bool = True) -> bool:
    """
    Un punteggio uniforme 0 o 1 è *sospetto*, non invalido.

    Serve a intercettare il caso in cui il giudice risponde su scala 0-1 invece
    che 0-100. Ma "tutti 0" è anche un esito perfettamente legittimo (risposta
    completamente sbagliata senza contesti utili): per questo il chiamante deve
    chiedere un secondo giudizio, non scartare il dato — vedi doc/patch.md A3.

    Quando i contesti non contengono testo, `_EVAL_PROMPT` **istruisce** il
    giudice a mettere context_relevance=0 e faithfulness=0: includerle nel
    controllo renderebbe sospetto proprio l'esito che abbiamo richiesto, quindi
    in quel caso si guardano solo le due metriche valutate liberamente.
    """
    if any(score.get(k) == -1 for k in _SCORE_KEYS):
        return True

    keys = _SCORE_KEYS if contexts_have_text else ("answer_correctness", "answer_relevance")
    values = [score.get(k) for k in keys]
    if any(v is None for v in values):
        return False
    if len(set(values)) != 1:
        return False
    return values[0] in (0, 1)


def _evaluate_single(
    item: dict, settings: dict[str, str], client, temperature: float, stop_event=None
) -> dict | None:
    contexts = _parse_contexts(item)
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

    last_error: Exception | None = None
    parse_error_seen = False
    last_raw: str | None = None
    for attempt in range(1, 4):
        if stop_event and stop_event.is_set():
            return None

        # Tentativo 1: budget di output invariato (None → default del client).
        # Un tentativo successivo alza il budget SOLO se un tentativo precedente
        # non ha prodotto JSON parsabile — il sintomo di un modello 'thinking'
        # che ha esaurito i token in ragionamento prima di arrivare al JSON.
        # Un giudice non-thinking che risponde correttamente al tentativo 1 non
        # vede mai un budget diverso da oggi: resta confrontabile con le
        # valutazioni già raccolte sotto il vincolo di decodifica originale.
        max_output_tokens = _RETRY_MAX_OUTPUT_TOKENS.get(attempt) if parse_error_seen else None

        try:
            raw = generate_with_limits(
                client, settings, prompt, temperature, stop_event=stop_event,
                max_output_tokens=max_output_tokens,
            )
            last_raw = raw
            logger.info("Risposta grezza del giudice (tentativo %d): %r", attempt, raw[:500])
            parsed = _extract_json(raw)
            if not parsed:
                parse_error_seen = True
                logger.warning("JSON di valutazione non interpretabile (tentativo %d): %r", attempt, raw[:500])
            else:
                # Restituisce sempre il punteggio realmente prodotto dal giudice.
                # Decidere se fidarsi di un punteggio uniforme spetta a
                # evaluate_run, che può chiedere un secondo giudizio: fabbricare
                # qui un -1 buttava via anche gli 0 legittimi (doc/patch.md A3).
                return Judgement(
                    scores={
                        key: max(0, min(100, _coerce_score(parsed.get(key, 0))))
                        for key in _SCORE_KEYS
                    },
                    raw=raw,
                    attempts=attempt,
                    temperature=temperature,
                )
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
        logger.warning("Parsing fallito dopo i tentativi; registro punteggi -1")
        # `raw` viene conservato proprio qui: è il caso in cui serve davvero,
        # perché permette di vedere *cosa* ha risposto il giudice invece di
        # avere solo un -1 muto.
        return Judgement(
            scores={key: -1 for key in _SCORE_KEYS},
            raw=last_raw,
            attempts=3,
            temperature=temperature,
        )

    if last_error is not None:
        logger.error("Errore di valutazione dopo i tentativi: %s", last_error)
    return None


def evaluate_run(
    run_id: int, version_id: int, settings: dict[str, str],
    progress_callback=None, stop_event=None, result_ids: list[int] | None = None,
) -> dict:
    """
    Evaluate all un-evaluated successful results for a run, within a single
    evaluation_versions (Fase 3, §7.2: una run può avere N valutazioni
    indipendenti — questa funzione ne popola esattamente una).
    Inserts rows into `evaluations` table.

    result_ids: se dato, restringe il substrato a QUESTI item invece che a
    "tutti i selezionati" (services/judge_campaign.py: la campagna congela
    l'insieme degli item all'avvio, così il reticolo giudice × generatore
    resta bilanciato anche se in seguito qualcuno deseleziona una riga).

    stop_event: threading.Event — when set, the current LLM call is abandoned
    as soon as possible (within poll_interval, default 0.5s).
    """
    with get_db() as conn:
        version_row = get_version(conn, version_id)
        if version_row is None:
            raise ValueError(f"evaluation_versions {version_id} not found")

        if result_ids is not None:
            if not result_ids:
                pending = []
            else:
                placeholders = ",".join("?" for _ in result_ids)
                pending = conn.execute(
                    f"""SELECT rr.* FROM run_results rr
                       LEFT JOIN evaluations e
                         ON e.result_id = rr.id AND e.evaluation_version_id = ?
                       WHERE rr.run_id = ? AND rr.status = 'success' AND e.id IS NULL
                         AND rr.id IN ({placeholders})""",
                    (version_id, run_id, *result_ids),
                ).fetchall()
        else:
            pending = conn.execute(
                """SELECT rr.* FROM run_results rr
                   LEFT JOIN evaluations e
                     ON e.result_id = rr.id AND e.evaluation_version_id = ?
                   WHERE rr.run_id = ? AND rr.is_selected = 1 AND rr.status = 'success' AND e.id IS NULL""",
                (version_id, run_id),
            ).fetchall()

        # Client e temperatura si leggono dalla RIGA della versione, non dalle
        # impostazioni globali: ogni versione è un giudice indipendente, che
        # può differire da quello configurato come default in Impostazioni
        # (Fase 3, §7.2). Risolti una sola volta per l'intero job.
        client = get_llm_client_for_version(conn, version_row, settings)

    evaluator_model = version_row["judge_model"]
    temperature = float(version_row["judge_temperature"])
    provider = version_row["provider_kind"]

    # Consuntivo restituito al chiamante: senza questo `result_data` conteneva
    # solo {"run_id": N} e non si sapeva quanti item fossero stati valutati,
    # saltati o rivalutati (doc/patch.md C1).
    stats = {
        "total": len(pending), "evaluated": 0, "skipped": 0,
        "failed_judgements": 0, "second_opinions": 0, "cancelled": False,
    }

    if not pending:
        logger.info("No pending evaluations for run %d", run_id)
        return stats

    logger.info(
        "Evaluating run %d (evaluation_version %d): %d items with %s/%s",
        run_id, version_id, len(pending), provider, evaluator_model,
    )
    # Stato del budget in apertura: se il job poi si ferma, il terminale mostra
    # subito quanto margine c'era invece di lasciare l'utente al buio. Risolto
    # per lo SCOPE di questo giudice (Impostazioni → Rate Limits), non più dal
    # vecchio budget globale — ogni giudice ha i suoi limiti indipendenti.
    rate_scope = getattr(client, "rate_scope", None)
    tpm_limit, rpm_limit, rpd_limit = resolve_limits_for_scope(rate_scope)
    logger.info(
        "Rate limiter (scope '%s'): %s | limiti tpm=%s rpm=%s rpd=%s",
        rate_scope, rate_limiter_snapshot(rate_scope), tpm_limit, rpm_limit, rpd_limit,
    )

    total = len(pending)

    # Tick iniziale PRIMA del primo item: pubblica il totale reale e porta il job
    # da 'pending' a 'running'. Senza questo il job resta a total=0 per tutta la
    # durata del primo item (e per sempre se quel item non finisce mai), e la UI
    # non mostra nemmeno il pulsante Stop.
    if progress_callback and progress_callback(0, total, "") is False:
        logger.info("Evaluation for run %d cancelled before starting", run_id)
        stats["cancelled"] = True
        return stats

    consecutive_failures = 0
    for i, row in enumerate(pending):
        # Check stop before each item
        if stop_event and stop_event.is_set():
            logger.info("Evaluation for run %d cancelled before item %d", run_id, i)
            stats["cancelled"] = True
            return stats

        # Annuncia l'item PRIMA di valutarlo: il tick post-item arriva solo a
        # giudizio ricevuto, quindi senza questo il frontend evidenziava sempre
        # la domanda appena valutata invece di quella in corso.
        if progress_callback and progress_callback(i, total, row["query"]) is False:
            logger.info("Evaluation for run %d cancelled before item %d", run_id, i)
            stats["cancelled"] = True
            return stats

        item = dict(row)
        judgement = _evaluate_single(item, settings, client, temperature, stop_event=stop_event)

        # _evaluate_single returns None on cancel too — check stop_event to distinguish
        if judgement is None:
            if stop_event and stop_event.is_set():
                logger.info("Evaluation for run %d cancelled during item %d", run_id, i)
                stats["cancelled"] = True
                return stats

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
            # Il progresso avanza anche sui fallimenti: il `continue` stava
            # PRIMA del callback, quindi un job che finiva con qualche item
            # fallito restava a "8/10" pur essendo 'done', senza che da nessuna
            # parte risultasse il perché (doc/patch.md C4).
            stats["skipped"] += 1
            if progress_callback and progress_callback(i + 1, total, row["query"]) is False:
                logger.info("Evaluation for run %d cancelled by progress_callback", run_id)
                stats["cancelled"] = True
                return stats
            continue

        consecutive_failures = 0

        ctx_has_text = _contexts_have_text(_parse_contexts(item))
        if judgement.failed:
            # Il giudice ha già esaurito i suoi tentativi senza produrre JSON
            # valido: un secondo giro sarebbe altre 3 chiamate sprecate contro
            # lo stesso muro. Si registra il fallimento e si prosegue.
            logger.warning(
                "Giudizio non interpretabile per result_id=%d: registrato come -1 "
                "(escluso dalle medie, rivalutabile da «Rivaluta metriche sospette»).",
                row["id"],
            )
            stats["failed_judgements"] += 1
        elif _scores_suspicious(judgement.scores, ctx_has_text):
            stats["second_opinions"] += 1
            logger.info(
                "Punteggio uniforme per result_id=%d (%s): chiedo un secondo giudizio.",
                row["id"], judgement.scores,
            )
            retry = _evaluate_single(item, settings, client, temperature, stop_event=stop_event)
            if retry is None:
                logger.warning(
                    "Secondo giudizio non riuscito per result_id=%d; tengo il primo.", row["id"]
                )
            elif retry.scores == judgement.scores:
                # Due giudizi indipendenti concordi: è un esito reale, non un
                # artefatto di parsing. Prima veniva scartato come -1.
                logger.info(
                    "Secondo giudizio concorde per result_id=%d: punteggio accettato come valido.",
                    row["id"],
                )
                # Conserva entrambe le risposte grezze: la concordanza è la
                # giustificazione del punteggio, quindi va potuta verificare.
                judgement = Judgement(
                    scores=judgement.scores,
                    raw=json.dumps(
                        {"giudizio_1": judgement.raw, "giudizio_2": retry.raw},
                        ensure_ascii=False,
                    ),
                    attempts=judgement.attempts + retry.attempts,
                    temperature=judgement.temperature,
                )
            else:
                logger.info(
                    "Secondo giudizio diverso per result_id=%d (%s): uso il secondo.",
                    row["id"], retry.scores,
                )
                retry.attempts += judgement.attempts
                judgement = retry

        with get_db() as conn:
            conn.execute(
                """INSERT OR REPLACE INTO evaluations
                   (evaluation_version_id, result_id, evaluator_model,
                    answer_correctness, context_relevance, faithfulness, answer_relevance,
                    raw_response, attempts, judge_temperature, prompt_hash, evaluated_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, strftime('%Y-%m-%dT%H:%M:%SZ','now'))""",
                (
                    version_id,
                    row["id"],
                    evaluator_model,
                    judgement.scores["answer_correctness"],
                    judgement.scores["context_relevance"],
                    judgement.scores["faithfulness"],
                    judgement.scores["answer_relevance"],
                    judgement.raw,
                    judgement.attempts,
                    judgement.temperature,
                    _PROMPT_HASH,
                ),
            )
        stats["evaluated"] += 1

        if progress_callback:
            should_continue = progress_callback(i + 1, total, row["query"])
            if should_continue is False:
                logger.info("Evaluation for run %d cancelled by progress_callback", run_id)
                stats["cancelled"] = True
                return stats

        # Interruptible delay for cloud rate-limiting
        if provider == "google":
            for _ in range(10):  # 10 × 0.1s = 1s total, interruptible
                if stop_event and stop_event.is_set():
                    stats["cancelled"] = True
                    return stats
                time.sleep(0.1)

    logger.info(
        "Valutazione run %d completata: %d valutati, %d saltati, "
        "%d giudizi non interpretabili, %d secondi giudizi richiesti.",
        run_id, stats["evaluated"], stats["skipped"],
        stats["failed_judgements"], stats["second_opinions"],
    )
    return stats