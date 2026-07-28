"""
Export service.
Converts DB records to the original JSON format used by run_tests.py / evaluate_tests.py,
plus numerical CSV exports for aggregate and per-question metrics.
"""
from __future__ import annotations

import json
import os
import platform
import subprocess
import re
import csv
import statistics
from io import StringIO
from datetime import datetime, timezone
from ..database import get_db
from .evaluations import resolve_version_id


def _get_hardware_info() -> dict:
    info = {
        "os": platform.system(),
        "kernel": platform.release(),
        "cpu_model": platform.processor() or "Unknown",
        "cpu_cores": os.cpu_count() or "Unknown",
        "ram_total": "Unknown",
        "gpu_model": "Unknown",
        "gpu_driver": "Unknown",
        "gpu_vram": "Unknown",
        "cuda_version": "Unknown"
    }

    if platform.system() == "Linux":
        try:
            with open("/etc/os-release") as f:
                lines = dict(l.strip().split("=", 1) for l in f if "=" in l)
                if "PRETTY_NAME" in lines:
                    info["os"] = lines["PRETTY_NAME"].strip('"')
            with open("/proc/meminfo") as f:
                for line in f:
                    if line.startswith("MemTotal:"):
                        kb = int(line.split()[1])
                        info["ram_total"] = f"{kb // 1024 // 1024}Gi"
                        break
            with open("/proc/cpuinfo") as f:
                for line in f:
                    if line.startswith("model name"):
                        info["cpu_model"] = line.split(":", 1)[1].strip()
                        break
        except Exception:
            pass

    try:
        smi = subprocess.check_output(
            ["nvidia-smi", "--query-gpu=name,driver_version,memory.total", "--format=csv,noheader"],
            text=True, timeout=2
        ).strip().split(', ')
        info["gpu_model"], info["gpu_driver"], info["gpu_vram"] = smi[0], smi[1], smi[2]
        
        smi_full = subprocess.check_output(["nvidia-smi"], text=True, timeout=2)
        match = re.search(r"CUDA Version:\s*([\d\.]+)", smi_full)
        if match:
            info["cuda_version"] = match.group(1)
    except Exception:
        pass

    return info


def export_run_json(
    run_id: int, include_evaluations: bool = False, evaluation_version_id: int | None = None
) -> dict:
    """
    Build the full run JSON matching the legacy format.

    `evaluation_version_id=None` risolve alla baseline (o alla più vecchia se
    la run non ne ha una): per i dati storici della campagna di tesi l'output
    resta identico byte per byte a prima della Fase 3 — è parte del criterio
    di accettazione della migrazione multi-giudice
    (scripts/verify_multijudge_migration.py).
    """
    with get_db() as conn:
        run = conn.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
        if not run:
            raise ValueError(f"Run {run_id} not found")

        results = conn.execute(
            "SELECT * FROM run_results WHERE run_id = ? ORDER BY id",
            (run_id,),
        ).fetchall()

        version_id = resolve_version_id(conn, run_id, evaluation_version_id)

        # Evaluations indexed by result_id
        evals = {}
        if include_evaluations and version_id is not None:
            rows = conn.execute(
                """SELECT e.*, rr.id as rr_id
                   FROM evaluations e
                   JOIN run_results rr ON rr.id = e.result_id
                   WHERE rr.run_id = ? AND e.evaluation_version_id = ?""",
                (run_id, version_id),
            ).fetchall()
            for row in rows:
                evals[row["result_id"]] = dict(row)

    run_dict = dict(run)
    metadata = {
        "timestamp": run_dict.get("started_at") or run_dict.get("created_at"),
        "rag_model": run_dict.get("rag_model", ""),
        "embedding_model": run_dict.get("embedding_model", ""),
        "retriever_config": {"top_k": run_dict.get("top_k", 8)},
        "evaluator_model": None,
        "hardware_info": _get_hardware_info(),
    }

    items = []
    for i, row in enumerate(results, 1):
        r = dict(row)

        retrieved_contexts = r.get("retrieved_contexts")
        if isinstance(retrieved_contexts, str):
            try:
                retrieved_contexts = json.loads(retrieved_contexts)
            except Exception:
                retrieved_contexts = []

        retrieval_scores = r.get("retrieval_scores")
        if isinstance(retrieval_scores, str):
            try:
                retrieval_scores = json.loads(retrieval_scores)
            except Exception:
                retrieval_scores = []
        
        raw_response = r.get("raw_response")
        if isinstance(raw_response, str) and raw_response:
            try:
                raw_response = json.loads(raw_response)
            except Exception:
                pass

        item = {
            "id": i,
            "category": r.get("category", "standard"),
            "query": r.get("query", ""),
            "expected_answer": r.get("expected_answer", ""),
            "generated_answer": r.get("generated_answer", ""),
            "raw_response": raw_response or "",
            "retrieved_contexts": retrieved_contexts or [],
            "latency_sec": r.get("latency_sec", 0.0),
            "status": r.get("status", "pending"),
            "n_retrieved": r.get("n_retrieved", 0),
            "retrieval_scores": retrieval_scores or [],
            "output_token_count": r.get("output_token_count", 0),
        }

        if include_evaluations and r["id"] in evals:
            ev = evals[r["id"]]
            item["evaluation"] = {
                "model": ev["evaluator_model"],
                "answer_correctness": ev["answer_correctness"],
                "context_relevance": ev["context_relevance"],
                "faithfulness": ev["faithfulness"],
                "answer_relevance": ev["answer_relevance"],
            }
            metadata["evaluator_model"] = ev["evaluator_model"]

        items.append(item)

    return {"run_metadata": metadata, "results": items}


def export_golden_dataset_json(project_id: int) -> list[dict]:
    with get_db() as conn:
        items = conn.execute(
            "SELECT * FROM golden_items WHERE project_id = ? ORDER BY id",
            (project_id,),
        ).fetchall()
    return [
        {
            "query": row["query"],
            "expected_answer": row["expected_answer"],
            "source_file": row["source_file"] or "",
            "category": row["category"],
        }
        for row in items
    ]


def export_run_metrics(
    run_id: int, include_per_query: bool = True, evaluation_version_id: int | None = None
) -> dict:
    """Esporta solo metriche aggregate e (opzionalmente) per query, senza overhead.

    `evaluation_version_id=None` risolve alla baseline (vedi export_run_json)."""
    with get_db() as conn:
        run_row = conn.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
        if not run_row:
            raise ValueError(f"Run {run_id} not found")
        run = dict(run_row)

        version_id = resolve_version_id(conn, run_id, evaluation_version_id)

        agg = dict(conn.execute("""
            SELECT
                COUNT(*) as total_queries,
                SUM(CASE WHEN status='success' THEN 1 ELSE 0 END) as success_count,
                AVG(latency_sec) as avg_latency_sec,
                AVG(output_token_count) as avg_output_tokens,
                SUM(output_token_count) as total_output_tokens
            FROM run_results WHERE run_id = ?
        """, (run_id,)).fetchone())

        # Il sentinella -1 (valutazione fallita) è escluso dalle medie via CASE WHEN.
        eval_agg = dict(conn.execute("""
            SELECT
                AVG(CASE WHEN answer_correctness >= 0 THEN answer_correctness END) as avg_answer_correctness,
                AVG(CASE WHEN context_relevance  >= 0 THEN context_relevance  END) as avg_context_relevance,
                AVG(CASE WHEN faithfulness       >= 0 THEN faithfulness       END) as avg_faithfulness,
                AVG(CASE WHEN answer_relevance   >= 0 THEN answer_relevance   END) as avg_answer_relevance,
                COUNT(e.id) as eval_count
            FROM evaluations e
            JOIN run_results rr ON rr.id = e.result_id
            WHERE rr.run_id = ? AND e.evaluation_version_id = ?
        """, (run_id, version_id)).fetchone())

        output = {
            "run_id": run_id,
            "run_name": run["name"],
            "created_at": run["created_at"],
            "status": run["status"],
            "rag_model": run["rag_model"],
            "embedding_model": run["embedding_model"],
            "top_k": run.get("top_k", 8),
            "eval_version_id": version_id,
            "aggregate_metrics": {
                "total_queries": agg["total_queries"],
                "success_rate": agg["success_count"] / agg["total_queries"] if agg["total_queries"] else 0,
                "avg_latency_sec": round(agg["avg_latency_sec"] or 0, 3),
                "avg_output_tokens": round(agg["avg_output_tokens"] or 0, 1),
                "total_output_tokens": agg["total_output_tokens"] or 0,
                "avg_answer_correctness": round(eval_agg["avg_answer_correctness"] or 0, 3),
                "avg_context_relevance": round(eval_agg["avg_context_relevance"] or 0, 3),
                "avg_faithfulness": round(eval_agg["avg_faithfulness"] or 0, 3),
                "avg_answer_relevance": round(eval_agg["avg_answer_relevance"] or 0, 3),
                "evaluated_queries": eval_agg["eval_count"] or 0,
            }
        }

        if include_per_query:
            rows = conn.execute("""
                SELECT
                    rr.id, rr.query, rr.expected_answer, rr.generated_answer,
                    rr.latency_sec, rr.output_token_count, rr.status,
                    e.answer_correctness, e.context_relevance, e.faithfulness, e.answer_relevance
                FROM run_results rr
                LEFT JOIN evaluations e ON e.result_id = rr.id AND e.evaluation_version_id = ?
                WHERE rr.run_id = ?
                ORDER BY rr.id
            """, (version_id, run_id)).fetchall()

            output["per_query_metrics"] = [
                {
                    "query_id": r["id"],
                    "query": (r["query"][:200] + "…") if len(r["query"]) > 200 else r["query"],
                    "expected_answer": (r["expected_answer"][:200] + "…") if r["expected_answer"] and len(r["expected_answer"]) > 200 else r["expected_answer"],
                    "generated_answer": (r["generated_answer"][:200] + "…") if r["generated_answer"] and len(r["generated_answer"]) > 200 else r["generated_answer"],
                    "latency_sec": r["latency_sec"],
                    "output_token_count": r["output_token_count"],
                    "status": r["status"],
                    "answer_correctness": _clean_score(r["answer_correctness"]),
                    "context_relevance": _clean_score(r["context_relevance"]),
                    "faithfulness": _clean_score(r["faithfulness"]),
                    "answer_relevance": _clean_score(r["answer_relevance"]),
                }
                for r in rows
            ]

    return output


def export_compare_metrics(
    run_ids: list[int], evaluation_version_ids: dict[int, int] | None = None
) -> list[dict]:
    """Esporta metriche lean per più run, utile per confronto.

    `evaluation_version_ids`: mappa opzionale run_id -> evaluation_version_id
    (selettore giudice della vista Compare). Una run non presente nella mappa
    usa la propria baseline."""
    evaluation_version_ids = evaluation_version_ids or {}
    return [
        export_run_metrics(rid, include_per_query=True, evaluation_version_id=evaluation_version_ids.get(rid))
        for rid in run_ids
    ]


def export_compare_metrics_csv(
    run_ids: list[int], evaluation_version_ids: dict[int, int] | None = None
) -> str:
    """Genera un CSV con metriche aggregate di più run (comodo per analisi esterne)."""
    data = export_compare_metrics(run_ids, evaluation_version_ids)
    output = StringIO()
    writer = csv.writer(output)

    writer.writerow([
        "run_id", "run_name", "created_at", "rag_model", "embedding_model", "top_k",
        "total_queries", "success_rate", "avg_latency_sec", "avg_output_tokens",
        "avg_answer_correctness", "avg_context_relevance", "avg_faithfulness", "avg_answer_relevance"
    ])

    for run in data:
        agg = run["aggregate_metrics"]
        writer.writerow([
            run["run_id"], run["run_name"], run["created_at"], run["rag_model"],
            run["embedding_model"], run["top_k"],
            agg["total_queries"], agg["success_rate"], agg["avg_latency_sec"],
            agg["avg_output_tokens"], agg["avg_answer_correctness"],
            agg["avg_context_relevance"], agg["avg_faithfulness"], agg["avg_answer_relevance"]
        ])

    return output.getvalue()


# ─────────────────────────────────────────────────
# NEW: Numerical CSV exports (aggregate + per question)
# ─────────────────────────────────────────────────

def export_aggregate_metrics_csv(
    run_ids: list[int], evaluation_version_ids: dict[int, int] | None = None
) -> str:
    """CSV with one row per run, including derived metrics (tokens/s, avg quality).

    `evaluation_version_ids`: mappa opzionale run_id -> evaluation_version_id;
    una run non presente usa la propria baseline."""
    evaluation_version_ids = evaluation_version_ids or {}
    with get_db() as conn:
        runs_data = []
        for run_id in run_ids:
            run = dict(conn.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone())
            if not run:
                continue

            version_id = resolve_version_id(conn, run_id, evaluation_version_ids.get(run_id))

            # Aggregate from run_results
            agg = dict(conn.execute("""
                SELECT
                    COUNT(*) as total,
                    SUM(CASE WHEN status='success' THEN 1 ELSE 0 END) as success,
                    AVG(latency_sec) as avg_latency,
                    AVG(output_token_count) as avg_tokens,
                    SUM(output_token_count) as sum_tokens,
                    AVG(n_retrieved) as avg_n_retrieved
                FROM run_results WHERE run_id = ?
            """, (run_id,)).fetchone())

            # Evaluation averages
            # Il sentinella -1 (valutazione fallita) è escluso dalle medie via CASE WHEN.
            ev_agg = dict(conn.execute("""
                SELECT
                    AVG(CASE WHEN e.answer_correctness >= 0 THEN e.answer_correctness END) as avg_correctness,
                    AVG(CASE WHEN e.context_relevance  >= 0 THEN e.context_relevance  END) as avg_context_rel,
                    AVG(CASE WHEN e.faithfulness       >= 0 THEN e.faithfulness       END) as avg_faithfulness,
                    AVG(CASE WHEN e.answer_relevance   >= 0 THEN e.answer_relevance   END) as avg_answer_rel
                FROM evaluations e
                JOIN run_results rr ON rr.id = e.result_id
                WHERE rr.run_id = ? AND e.evaluation_version_id = ?
            """, (run_id, version_id)).fetchone())

            # Derived metrics
            total = agg["total"] or 1
            success = agg["success"] or 0
            success_rate = round(success / total * 100, 1)
            avg_latency = round(agg["avg_latency"] or 0, 3)
            avg_tokens = round(agg["avg_tokens"] or 0, 1)
            sum_tokens = agg["sum_tokens"] or 0
            # Overall tokens per second (using total tokens / total latency of successful results)
            total_latency_row = conn.execute(
                "SELECT SUM(latency_sec) FROM run_results WHERE run_id = ? AND status='success'",
                (run_id,)
            ).fetchone()
            total_latency = total_latency_row[0] if total_latency_row[0] else 0
            avg_tps = round(sum_tokens / total_latency, 2) if total_latency > 0 else None

            # Average retrieval score
            retrieval_rows = conn.execute(
                "SELECT retrieval_scores FROM run_results WHERE run_id = ? AND retrieval_scores IS NOT NULL",
                (run_id,)
            ).fetchall()
            retrieval_vals = []
            for row in retrieval_rows:
                try:
                    scores = json.loads(row[0])
                    if isinstance(scores, list):
                        retrieval_vals.extend(scores)
                except:
                    pass
            avg_retrieval_score = round(sum(retrieval_vals) / len(retrieval_vals), 2) if retrieval_vals else None

            # Average quality from the four evaluation metrics
            qual_metrics = [
                ev_agg["avg_correctness"],
                ev_agg["avg_context_rel"],
                ev_agg["avg_faithfulness"],
                ev_agg["avg_answer_rel"],
            ]
            qual_vals = [v for v in qual_metrics if v is not None]
            avg_quality = round(sum(qual_vals) / len(qual_vals), 2) if qual_vals else None

            runs_data.append({
                "run_id": run_id,
                "run_name": run.get("name", ""),
                "model": run.get("rag_model", ""),
                "embedding": run.get("embedding_model", ""),
                "top_k": run.get("top_k", 8),
                "total_queries": total,
                "success_rate": success_rate,
                "avg_latency_sec": avg_latency,
                "avg_tokens_per_sec": avg_tps,
                "avg_output_tokens": avg_tokens,
                "avg_retrieval_score": avg_retrieval_score,
                "avg_n_retrieved": round(agg["avg_n_retrieved"], 1) if agg["avg_n_retrieved"] is not None else None,
                "correctness": round(ev_agg["avg_correctness"], 2) if ev_agg["avg_correctness"] is not None else None,
                "context_relevance": round(ev_agg["avg_context_rel"], 2) if ev_agg["avg_context_rel"] is not None else None,
                "faithfulness": round(ev_agg["avg_faithfulness"], 2) if ev_agg["avg_faithfulness"] is not None else None,
                "answer_relevance": round(ev_agg["avg_answer_rel"], 2) if ev_agg["avg_answer_rel"] is not None else None,
                "avg_quality": avg_quality,
            })

        if not runs_data:
            return ""

        output = StringIO()
        writer = csv.writer(output)
        headers = list(runs_data[0].keys())
        writer.writerow(headers)
        for row in runs_data:
            writer.writerow([row[h] if row[h] is not None else "" for h in headers])
        return output.getvalue()


def export_per_question_csv(
    run_ids: list[int], evaluation_version_ids: dict[int, int] | None = None
) -> str:
    """
    CSV with one row per distinct query across all runs.
    Columns: query_id, query_text, then for each run: run_i_quality, run_i_correctness,
    run_i_context_rel, run_i_faithfulness, run_i_answer_rel, run_i_latency,
    run_i_tokens_per_sec, run_i_output_tokens, run_i_n_retrieved, run_i_retrieval_score.

    `evaluation_version_ids`: mappa opzionale run_id -> evaluation_version_id;
    una run non presente usa la propria baseline.
    """
    evaluation_version_ids = evaluation_version_ids or {}
    with get_db() as conn:
        # Collect all unique queries in order of appearance
        queries = []
        seen = set()
        for run_id in run_ids:
            rows = conn.execute(
                "SELECT id, query FROM run_results WHERE run_id = ? ORDER BY id",
                (run_id,)
            ).fetchall()
            for row in rows:
                if row["query"] not in seen:
                    seen.add(row["query"])
                    queries.append(row["query"])

        # For each query and each run, gather metrics
        run_results_cache = {}
        for run_id in run_ids:
            version_id = resolve_version_id(conn, run_id, evaluation_version_ids.get(run_id))
            rows = conn.execute("""
                SELECT rr.query,
                       rr.latency_sec,
                       rr.output_token_count,
                       rr.n_retrieved,
                       rr.retrieval_scores,
                       e.answer_correctness,
                       e.context_relevance,
                       e.faithfulness,
                       e.answer_relevance
                FROM run_results rr
                LEFT JOIN evaluations e ON e.result_id = rr.id AND e.evaluation_version_id = ?
                WHERE rr.run_id = ?
            """, (version_id, run_id)).fetchall()
            cache = {}
            for row in rows:
                q = row["query"]
                # tokens_per_sec
                tps = None
                if row["latency_sec"] and row["output_token_count"] and row["latency_sec"] > 0:
                    tps = round(row["output_token_count"] / row["latency_sec"], 2)
                # avg retrieval score
                retrieval_scores = row["retrieval_scores"]
                avg_ret_score = None
                if retrieval_scores:
                    try:
                        scores = json.loads(retrieval_scores)
                        if scores:
                            avg_ret_score = round(sum(scores) / len(scores), 2)
                    except:
                        pass
                # Il sentinella -1 (valutazione fallita) diventa None: cella vuota nel CSV
                # ed escluso dal calcolo della quality.
                correctness = _clean_score(row["answer_correctness"])
                context_rel = _clean_score(row["context_relevance"])
                faithfulness = _clean_score(row["faithfulness"])
                answer_rel = _clean_score(row["answer_relevance"])
                cache[q] = {
                    "latency": row["latency_sec"],
                    "output_tokens": row["output_token_count"],
                    "n_retrieved": row["n_retrieved"],
                    "retrieval_score": avg_ret_score,
                    "correctness": correctness,
                    "context_rel": context_rel,
                    "faithfulness": faithfulness,
                    "answer_rel": answer_rel,
                    "tokens_per_sec": tps,
                }
                # quality = average of the four eval metrics
                ev_vals = [v for v in [correctness, context_rel, faithfulness, answer_rel]
                           if v is not None]
                cache[q]["quality"] = round(sum(ev_vals) / len(ev_vals), 2) if ev_vals else None
            run_results_cache[run_id] = cache

        # Build CSV
        output = StringIO()
        writer = csv.writer(output)
        # header
        header = ["query_id", "query_text"]
        for idx, rid in enumerate(run_ids):
            prefix = f"run{idx+1}_"
            header.extend([
                prefix + "quality",
                prefix + "correctness",
                prefix + "context_rel",
                prefix + "faithfulness",
                prefix + "answer_rel",
                prefix + "latency",
                prefix + "tokens_per_sec",
                prefix + "output_tokens",
                prefix + "n_retrieved",
                prefix + "retrieval_score",
            ])
        writer.writerow(header)

        for qi, q in enumerate(queries):
            row = [qi + 1, q[:100] + ("…" if len(q) > 100 else "")]
            for rid in run_ids:
                cache = run_results_cache[rid]
                qdata = cache.get(q, {})
                prefix = ""  # not needed here as we're building row directly
                row.extend([
                    qdata.get("quality"),
                    qdata.get("correctness"),
                    qdata.get("context_rel"),
                    qdata.get("faithfulness"),
                    qdata.get("answer_rel"),
                    qdata.get("latency"),
                    qdata.get("tokens_per_sec"),
                    qdata.get("output_tokens"),
                    qdata.get("n_retrieved"),
                    qdata.get("retrieval_score"),
                ])
            writer.writerow(row)

        return output.getvalue()


# ─────────────────────────────────────────────────
# AI digest (Markdown) — metriche pre-aggregate, zero testo di domande/risposte.
# Pensato per essere incollato in una chat: ogni riga è già una conclusione.
# ─────────────────────────────────────────────────

def _clean_score(v):
    """Il -1 è il sentinella 'valutazione fallita' (evaluator.py): va trattato come
    valore mancante, non come punteggio su scala 0–100. Ritorna None se assente o < 0."""
    if v is None or v < 0:
        return None
    return v


def _fmt(v, decimals: int = 1) -> str:
    """Formatta un numero per la tabella markdown, '—' se assente."""
    if v is None:
        return "—"
    if decimals == 0:
        return str(int(round(v)))
    return f"{round(v, decimals):.{decimals}f}"


def _row_quality(r: dict) -> float | None:
    """Media delle 4 metriche di qualità presenti in una riga run_results+eval."""
    vals = [r[k] for k in ("answer_correctness", "context_relevance",
                           "faithfulness", "answer_relevance") if r[k] is not None]
    return sum(vals) / len(vals) if vals else None


def _load_run_digest_rows(conn, run_id: int, version_id: int | None) -> list[dict]:
    """Righe grezze (una per domanda) di una run, con metriche di qualità e performance."""
    rows = conn.execute("""
        SELECT rr.category, rr.status, rr.latency_sec, rr.output_token_count,
               rr.n_retrieved, rr.retrieval_scores,
               e.answer_correctness, e.context_relevance,
               e.faithfulness, e.answer_relevance
        FROM run_results rr
        LEFT JOIN evaluations e ON e.result_id = rr.id AND e.evaluation_version_id = ?
        WHERE rr.run_id = ?
        ORDER BY rr.id
    """, (version_id, run_id)).fetchall()
    out = []
    for r in rows:
        d = dict(r)
        # Normalizza il sentinella -1 a None così tutte le aggregazioni a valle
        # (media/categoria/distribuzione) lo escludono come valore mancante.
        for k in ("answer_correctness", "context_relevance", "faithfulness", "answer_relevance"):
            d[k] = _clean_score(d[k])
        out.append(d)
    return out


def _aggregate_run(rows: list[dict]) -> dict:
    """Calcola le 10 metriche aggregate a partire dalle righe di una run."""
    total = len(rows)
    success = [r for r in rows if r["status"] == "success"]

    def _avg(key):
        vals = [r[key] for r in rows if r[key] is not None]
        return sum(vals) / len(vals) if vals else None

    correctness = _avg("answer_correctness")
    context_rel = _avg("context_relevance")
    faithfulness = _avg("faithfulness")
    answer_rel = _avg("answer_relevance")
    qual_vals = [v for v in (correctness, context_rel, faithfulness, answer_rel) if v is not None]
    avg_quality = sum(qual_vals) / len(qual_vals) if qual_vals else None

    # tokens/s complessivo = somma token / somma latenza (solo success)
    sum_tokens = sum((r["output_token_count"] or 0) for r in success)
    sum_latency = sum((r["latency_sec"] or 0) for r in success)
    avg_tps = sum_tokens / sum_latency if sum_latency > 0 else None

    # retrieval score = media di tutti gli score piatti
    ret_vals = []
    for r in rows:
        if r["retrieval_scores"]:
            try:
                scores = json.loads(r["retrieval_scores"])
                if isinstance(scores, list):
                    ret_vals.extend(scores)
            except Exception:
                pass

    return {
        "total": total,
        "success_rate": (len(success) / total * 100) if total else None,
        "correctness": correctness,
        "context_rel": context_rel,
        "faithfulness": faithfulness,
        "answer_rel": answer_rel,
        "avg_quality": avg_quality,
        "avg_latency": _avg("latency_sec"),
        "avg_tps": avg_tps,
        "avg_tokens": _avg("output_token_count"),
        "avg_ret_score": (sum(ret_vals) / len(ret_vals)) if ret_vals else None,
        "avg_n_retrieved": _avg("n_retrieved"),
    }


def export_ai_digest_md(
    run_ids: list[int], evaluation_version_ids: dict[int, int] | None = None
) -> str:
    """
    Digest Markdown, sole metriche numeriche (nessun testo di domande/risposte),
    ottimizzato per valutazioni quantitative tramite AI. Tre livelli:
      1. Tabella aggregata (una riga per run, 10 metriche).
      2. Breakdown per categoria (qualità per categoria × run).
      3. Distribuzione inter-domanda (media/mediana/std/min/max per metrica).

    `evaluation_version_ids`: mappa opzionale run_id -> evaluation_version_id;
    una run non presente usa la propria baseline.
    """
    evaluation_version_ids = evaluation_version_ids or {}
    QUALITY_KEYS = [
        ("answer_correctness", "Correctness"),
        ("context_relevance", "Context Rel."),
        ("faithfulness", "Faithfulness"),
        ("answer_relevance", "Answer Rel."),
    ]

    with get_db() as conn:
        runs = []
        for rid in run_ids:
            run_row = conn.execute("SELECT * FROM runs WHERE id = ?", (rid,)).fetchone()
            if not run_row:
                continue
            run = dict(run_row)
            version_id = resolve_version_id(conn, rid, evaluation_version_ids.get(rid))
            rows = _load_run_digest_rows(conn, rid, version_id)
            # Conta le valutazioni con almeno un punteggio sentinella -1 (escluse dai calcoli).
            invalid = conn.execute("""
                SELECT COUNT(*) FROM evaluations e
                JOIN run_results rr ON rr.id = e.result_id
                WHERE rr.run_id = ? AND e.evaluation_version_id = ?
                  AND (e.answer_correctness < 0 OR e.context_relevance < 0
                       OR e.faithfulness < 0 OR e.answer_relevance < 0)
            """, (rid, version_id)).fetchone()[0]
            runs.append({
                "id": rid,
                "label": run.get("name") or f"run {rid}",
                "model": run.get("rag_model") or "—",
                "embedding": run.get("embedding_model") or "—",
                "top_k": run.get("top_k", 8),
                "eval_version_id": version_id,
                "rows": rows,
                "agg": _aggregate_run(rows),
                "invalid_evals": invalid,
            })

    if not runs:
        return "# Nessuna run valida trovata\n"

    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    out: list[str] = []
    out.append("# RAG-Tester — Digest per analisi AI")
    out.append("")
    total_invalid = sum(r["invalid_evals"] for r in runs)
    out.append(f"_Generato: {now} · {len(runs)} run · metriche 0–100 (qualità), "
               "solo aggregati numerici (nessun testo di domande/risposte)._")
    out.append("")
    if total_invalid:
        out.append(f"> ⚠️ {total_invalid} valutazioni invalide (sentinella -1, giudice fallito) "
                   "escluse da tutti i calcoli come valori mancanti. Dettaglio per run nella colonna "
                   "«Eval invalide».")
        out.append("")
    out.append("Legenda run:")
    out.append("")
    out.append("| # | Run | Modello | Embedding | top_k | # domande | Eval invalide |")
    out.append("|---|-----|---------|-----------|-------|-----------|---------------|")
    for i, r in enumerate(runs, 1):
        out.append(f"| R{i} | {r['label']} | {r['model']} | {r['embedding']} "
                   f"| {r['top_k']} | {r['agg']['total']} | {r['invalid_evals']} |")
    out.append("")

    # ── Livello 1: aggregato ──────────────────────────────────
    out.append("## 1. Metriche aggregate (una riga per run)")
    out.append("")
    out.append("| Run | Correctness | Context Rel. | Faithfulness | Answer Rel. | "
               "Avg Quality | Success % | Avg Latency (s) ↓ | Avg Tok/s ↑ | "
               "Avg Tokens | Avg Ret.Score | Avg N Retrieved |")
    out.append("|-----|------------|-------------|-------------|------------|"
               "------------|-----------|-------------------|-------------|"
               "-----------|---------------|-----------------|")
    for i, r in enumerate(runs, 1):
        a = r["agg"]
        out.append(
            f"| R{i} | {_fmt(a['correctness'])} | {_fmt(a['context_rel'])} "
            f"| {_fmt(a['faithfulness'])} | {_fmt(a['answer_rel'])} "
            f"| {_fmt(a['avg_quality'])} | {_fmt(a['success_rate'])} "
            f"| {_fmt(a['avg_latency'], 2)} | {_fmt(a['avg_tps'], 1)} "
            f"| {_fmt(a['avg_tokens'], 0)} | {_fmt(a['avg_ret_score'], 3)} "
            f"| {_fmt(a['avg_n_retrieved'], 1)} |"
        )
    out.append("")

    # ── Livello 2: per categoria ──────────────────────────────
    # Categorie ordinate: quelle presenti, in ordine di prima apparizione.
    categories: list[str] = []
    for r in runs:
        for row in r["rows"]:
            cat = row["category"] or "uncategorized"
            if cat not in categories:
                categories.append(cat)

    out.append("## 2. Qualità per categoria (media delle metriche di qualità)")
    out.append("")
    for cat in categories:
        out.append(f"### Categoria: `{cat}`")
        out.append("")
        out.append("| Run | Correctness | Context Rel. | Faithfulness | Answer Rel. "
                   "| Avg Quality | # domande |")
        out.append("|-----|------------|-------------|-------------|------------"
                   "|------------|-----------|")
        for i, r in enumerate(runs, 1):
            cat_rows = [row for row in r["rows"] if (row["category"] or "uncategorized") == cat]
            n = len(cat_rows)
            if n == 0:
                out.append(f"| R{i} | — | — | — | — | — | 0 |")
                continue

            def _cavg(key):
                vals = [row[key] for row in cat_rows if row[key] is not None]
                return sum(vals) / len(vals) if vals else None

            c = _cavg("answer_correctness")
            cr = _cavg("context_relevance")
            f = _cavg("faithfulness")
            ar = _cavg("answer_relevance")
            qv = [v for v in (c, cr, f, ar) if v is not None]
            q = sum(qv) / len(qv) if qv else None
            out.append(f"| R{i} | {_fmt(c)} | {_fmt(cr)} | {_fmt(f)} | {_fmt(ar)} "
                       f"| {_fmt(q)} | {n} |")
        out.append("")

    # ── Livello 3: distribuzione inter-domanda ────────────────
    out.append("## 3. Distribuzione inter-domanda (per metrica di qualità)")
    out.append("")
    out.append("_Statistiche calcolate sulle singole domande valutate di ogni run — "
               "utili per giudicare robustezza/varianza oltre alla sola media "
               "(unica varianza disponibile: single-run per configurazione)._")
    out.append("")
    for i, r in enumerate(runs, 1):
        out.append(f"### R{i} — {r['label']} ({r['model']})")
        out.append("")
        out.append("| Metrica | Media | Mediana | Std | Min | Max | N |")
        out.append("|---------|-------|---------|-----|-----|-----|---|")
        for key, label in QUALITY_KEYS:
            vals = [row[key] for row in r["rows"] if row[key] is not None]
            if not vals:
                out.append(f"| {label} | — | — | — | — | — | 0 |")
                continue
            mean = statistics.mean(vals)
            median = statistics.median(vals)
            std = statistics.pstdev(vals) if len(vals) > 1 else 0.0
            out.append(f"| {label} | {_fmt(mean)} | {_fmt(median)} | {_fmt(std)} "
                       f"| {_fmt(min(vals))} | {_fmt(max(vals))} | {len(vals)} |")
        out.append("")

    return "\n".join(out)