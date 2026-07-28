"""
Fase 3 — confronto fra giudici (accordo, affidabilità operativa).

Rotte a livello di progetto (non di run singola), perché la domanda che ci
si pone — "questo giudice si comporta come quello?" — attraversa tutte le
run del corpus, non solo una (vedi doc/context/sperimentazione.md §7).
"""
from __future__ import annotations

from flask import Blueprint, jsonify, request

from ..database import get_db
from ..services.judge_agreement import (
    compute_agreement,
    top_disagreements,
    aggregate_reliability,
)

bp = Blueprint("judges", __name__, url_prefix="/api/projects/<int:pid>/judges")


@bp.get("/")
def list_judges(pid: int):
    """
    Elenco delle identità-giudice distinte usate nel progetto (provider_kind +
    judge_model), ciascuna con l'elenco delle run/versioni in cui è stata
    applicata e l'affidabilità operativa aggregata su tutte.
    """
    with get_db() as conn:
        rows = conn.execute(
            """SELECT ev.id as version_id, ev.run_id, ev.label, ev.judge_model,
                      ev.provider_kind, ev.judge_temperature, ev.prompt_hash,
                      ev.is_baseline, ev.status, ev.created_at,
                      r.name as run_name, r.rag_model
               FROM evaluation_versions ev
               JOIN runs r ON r.id = ev.run_id
               WHERE r.project_id = ?
               ORDER BY ev.judge_model, ev.run_id, ev.created_at""",
            (pid,),
        ).fetchall()

        judges: dict[tuple, dict] = {}
        for row in rows:
            key = (row["provider_kind"], row["judge_model"])
            if key not in judges:
                judges[key] = {
                    "judge_model": row["judge_model"],
                    "provider_kind": row["provider_kind"],
                    "judge_temperature": row["judge_temperature"],
                    "prompt_hash": row["prompt_hash"],
                    "applications": [],
                }
            judges[key]["applications"].append({
                "run_id": row["run_id"],
                "run_name": row["run_name"],
                "rag_model": row["rag_model"],
                "version_id": row["version_id"],
                "label": row["label"],
                "is_baseline": bool(row["is_baseline"]),
                "status": row["status"],
                "created_at": row["created_at"],
            })

        for judge in judges.values():
            version_ids = [a["version_id"] for a in judge["applications"]]
            judge["reliability"] = aggregate_reliability(conn, version_ids)

    return jsonify(list(judges.values()))


def _parse_pairs(data: dict) -> list[tuple[int, int, int]] | None:
    """Body: pairs = [{run_id, version_a, version_b}, ...] — una tripla per run."""
    raw = data.get("pairs")
    if not isinstance(raw, list) or not raw:
        return None
    try:
        return [(int(p["run_id"]), int(p["version_a"]), int(p["version_b"])) for p in raw]
    except (KeyError, TypeError, ValueError):
        return None


@bp.post("/agreement")
def agreement(pid: int):
    """
    Body: {"pairs": [{"run_id":.., "version_a":.., "version_b":..}, ...], "group_by": null|"run"|"category"}
    Ogni tripla confronta due giudici sugli item di UNA run; più triple
    (una per run) uniscono il confronto sull'intero corpus.
    """
    data = request.json or {}
    pairs = _parse_pairs(data)
    if pairs is None:
        return jsonify({"error": "pairs deve contenere almeno una tripla {run_id, version_a, version_b}"}), 400

    group_by = data.get("group_by")
    if group_by not in (None, "run", "category"):
        return jsonify({"error": "group_by deve essere null, 'run' o 'category'"}), 400

    with get_db() as conn:
        result = compute_agreement(conn, pairs, group_by=group_by)

    return jsonify(result)


@bp.post("/disagreements")
def disagreements(pid: int):
    """
    Body: {"pairs": [...], "metric": "avg_quality"|"answer_correctness"|..., "limit": 20}
    Top-N item per disaccordo assoluto fra i due giudici, con testo della
    domanda/risposta per la citazione qualitativa nella tesi.
    """
    data = request.json or {}
    pairs = _parse_pairs(data)
    if pairs is None:
        return jsonify({"error": "pairs deve contenere almeno una tripla {run_id, version_a, version_b}"}), 400

    metric = data.get("metric", "avg_quality")
    valid_metrics = ("avg_quality", "answer_correctness", "context_relevance", "faithfulness", "answer_relevance")
    if metric not in valid_metrics:
        return jsonify({"error": f"metric deve essere uno di {valid_metrics}"}), 400

    limit = data.get("limit", 20)
    try:
        limit = max(1, min(200, int(limit)))
    except (TypeError, ValueError):
        limit = 20

    with get_db() as conn:
        result = top_disagreements(conn, pairs, metric=metric, limit=limit)

    return jsonify(result)
