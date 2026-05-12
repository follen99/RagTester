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
from io import StringIO
from datetime import datetime, timezone
from ..database import get_db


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


def export_run_json(run_id: int, include_evaluations: bool = False) -> dict:
    """Build the full run JSON matching the legacy format."""
    with get_db() as conn:
        run = conn.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
        if not run:
            raise ValueError(f"Run {run_id} not found")

        results = conn.execute(
            "SELECT * FROM run_results WHERE run_id = ? ORDER BY id",
            (run_id,),
        ).fetchall()

        # Evaluations indexed by result_id
        evals = {}
        if include_evaluations:
            rows = conn.execute(
                """SELECT e.*, rr.id as rr_id
                   FROM evaluations e
                   JOIN run_results rr ON rr.id = e.result_id
                   WHERE rr.run_id = ?""",
                (run_id,),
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


def export_run_metrics(run_id: int, include_per_query: bool = True) -> dict:
    """Esporta solo metriche aggregate e (opzionalmente) per query, senza overhead."""
    with get_db() as conn:
        run_row = conn.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
        if not run_row:
            raise ValueError(f"Run {run_id} not found")
        run = dict(run_row)

        agg = dict(conn.execute("""
            SELECT
                COUNT(*) as total_queries,
                SUM(CASE WHEN status='success' THEN 1 ELSE 0 END) as success_count,
                AVG(latency_sec) as avg_latency_sec,
                AVG(output_token_count) as avg_output_tokens,
                SUM(output_token_count) as total_output_tokens
            FROM run_results WHERE run_id = ?
        """, (run_id,)).fetchone())

        eval_agg = dict(conn.execute("""
            SELECT
                AVG(answer_correctness) as avg_answer_correctness,
                AVG(context_relevance) as avg_context_relevance,
                AVG(faithfulness) as avg_faithfulness,
                AVG(answer_relevance) as avg_answer_relevance,
                COUNT(e.id) as eval_count
            FROM evaluations e
            JOIN run_results rr ON rr.id = e.result_id
            WHERE rr.run_id = ?
        """, (run_id,)).fetchone())

        output = {
            "run_id": run_id,
            "run_name": run["name"],
            "created_at": run["created_at"],
            "status": run["status"],
            "rag_model": run["rag_model"],
            "embedding_model": run["embedding_model"],
            "top_k": run.get("top_k", 8),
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
                LEFT JOIN evaluations e ON e.result_id = rr.id
                WHERE rr.run_id = ?
                ORDER BY rr.id
            """, (run_id,)).fetchall()

            output["per_query_metrics"] = [
                {
                    "query_id": r["id"],
                    "query": (r["query"][:200] + "…") if len(r["query"]) > 200 else r["query"],
                    "expected_answer": (r["expected_answer"][:200] + "…") if r["expected_answer"] and len(r["expected_answer"]) > 200 else r["expected_answer"],
                    "generated_answer": (r["generated_answer"][:200] + "…") if r["generated_answer"] and len(r["generated_answer"]) > 200 else r["generated_answer"],
                    "latency_sec": r["latency_sec"],
                    "output_token_count": r["output_token_count"],
                    "status": r["status"],
                    "answer_correctness": r["answer_correctness"],
                    "context_relevance": r["context_relevance"],
                    "faithfulness": r["faithfulness"],
                    "answer_relevance": r["answer_relevance"],
                }
                for r in rows
            ]

    return output


def export_compare_metrics(run_ids: list[int]) -> list[dict]:
    """Esporta metriche lean per più run, utile per confronto."""
    return [export_run_metrics(rid, include_per_query=True) for rid in run_ids]


def export_compare_metrics_csv(run_ids: list[int]) -> str:
    """Genera un CSV con metriche aggregate di più run (comodo per analisi esterne)."""
    data = export_compare_metrics(run_ids)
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

def export_aggregate_metrics_csv(run_ids: list[int]) -> str:
    """CSV with one row per run, including derived metrics (tokens/s, avg quality)."""
    with get_db() as conn:
        runs_data = []
        for run_id in run_ids:
            run = dict(conn.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone())
            if not run:
                continue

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
            ev_agg = dict(conn.execute("""
                SELECT
                    AVG(e.answer_correctness) as avg_correctness,
                    AVG(e.context_relevance) as avg_context_rel,
                    AVG(e.faithfulness) as avg_faithfulness,
                    AVG(e.answer_relevance) as avg_answer_rel
                FROM evaluations e
                JOIN run_results rr ON rr.id = e.result_id
                WHERE rr.run_id = ?
            """, (run_id,)).fetchone())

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


def export_per_question_csv(run_ids: list[int]) -> str:
    """
    CSV with one row per distinct query across all runs.
    Columns: query_id, query_text, then for each run: run_i_quality, run_i_correctness,
    run_i_context_rel, run_i_faithfulness, run_i_answer_rel, run_i_latency,
    run_i_tokens_per_sec, run_i_output_tokens, run_i_n_retrieved, run_i_retrieval_score.
    """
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
                LEFT JOIN evaluations e ON e.result_id = rr.id
                WHERE rr.run_id = ?
            """, (run_id,)).fetchall()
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
                cache[q] = {
                    "latency": row["latency_sec"],
                    "output_tokens": row["output_token_count"],
                    "n_retrieved": row["n_retrieved"],
                    "retrieval_score": avg_ret_score,
                    "correctness": row["answer_correctness"],
                    "context_rel": row["context_relevance"],
                    "faithfulness": row["faithfulness"],
                    "answer_rel": row["answer_relevance"],
                    "tokens_per_sec": tps,
                }
                # quality = average of the four eval metrics
                ev_vals = [v for v in [row["answer_correctness"], row["context_relevance"],
                                       row["faithfulness"], row["answer_relevance"]] if v is not None]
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