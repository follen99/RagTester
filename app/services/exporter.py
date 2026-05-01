"""
Export service.
Converts DB records to the original JSON format used by run_tests.py / evaluate_tests.py.
"""
from __future__ import annotations


import json
import os
import platform
import subprocess
import re
from datetime import datetime, timezone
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

    # Try to fetch NVIDIA GPU data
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

from ..database import get_db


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

        # Deserialize JSON strings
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
