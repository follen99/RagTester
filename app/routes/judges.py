"""
Fase 3 — confronto fra giudici (accordo, affidabilità operativa).

Rotte a livello di progetto (non di run singola), perché la domanda che ci
si pone — "questo giudice si comporta come quello?" — attraversa tutte le
run del corpus, non solo una (vedi doc/context/sperimentazione.md §7).
"""
from __future__ import annotations

from flask import Blueprint, jsonify, request, Response

from ..database import get_db
from ..services.judge_agreement import (
    compute_agreement,
    top_disagreements,
    list_project_judges,
    compute_self_consistency,
)
from ..services.judge_export import (
    export_judge_scores_csv,
    export_judge_agreement_csv,
    export_judge_reliability_csv,
    export_judge_stability_csv,
    export_judge_digest_md,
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
        judges = list_project_judges(conn, pid)
    return jsonify(judges)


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


@bp.post("/self-consistency")
def self_consistency(pid: int):
    """
    Body: {"judge_model": str, "provider_kind": str|null}
    Stabilità test-retest di un giudice: richiede almeno 2 valutazioni dello
    stesso giudice sulla stessa run (ripetizioni).
    """
    data = request.json or {}
    judge_model = (data.get("judge_model") or "").strip()
    if not judge_model:
        return jsonify({"error": "judge_model è obbligatorio"}), 400

    with get_db() as conn:
        result = compute_self_consistency(
            conn, pid, judge_model, data.get("provider_kind") or None
        )

    return jsonify(result)


# ── Export (§7.5) — analisi di accordo fatta fuori dal tool ────────────────
# Body comune: {"run_ids": [...], "judge_models": [...]?} — run_ids per lo
# scores-csv (per-run), judge_models opzionale per limitare le coppie negli
# altri tre (default: tutte le coppie di giudici del progetto).

@bp.post("/export-scores-csv")
def export_scores_csv(pid: int):
    data = request.json or {}
    run_ids = data.get("run_ids") or []
    if not run_ids:
        return jsonify({"error": "Seleziona almeno una run"}), 400

    csv_data = export_judge_scores_csv(run_ids)
    return Response(
        csv_data, mimetype="text/csv",
        headers={"Content-Disposition": f"attachment; filename=judge_scores_{pid}.csv"},
    )


@bp.post("/export-agreement-csv")
def export_agreement_csv_route(pid: int):
    data = request.json or {}
    judge_models = data.get("judge_models") or None
    csv_data = export_judge_agreement_csv(pid, judge_models)
    return Response(
        csv_data, mimetype="text/csv",
        headers={"Content-Disposition": f"attachment; filename=judge_agreement_{pid}.csv"},
    )


@bp.post("/export-reliability-csv")
def export_reliability_csv_route(pid: int):
    csv_data = export_judge_reliability_csv(pid)
    return Response(
        csv_data, mimetype="text/csv",
        headers={"Content-Disposition": f"attachment; filename=judge_reliability_{pid}.csv"},
    )


@bp.post("/export-stability-csv")
def export_stability_csv_route(pid: int):
    csv_data = export_judge_stability_csv(pid)
    return Response(
        csv_data, mimetype="text/csv",
        headers={"Content-Disposition": f"attachment; filename=judge_stability_{pid}.csv"},
    )


@bp.post("/export-digest-md")
def export_digest_md_route(pid: int):
    data = request.json or {}
    judge_models = data.get("judge_models") or None
    md = export_judge_digest_md(pid, judge_models)
    return Response(
        md, mimetype="text/markdown",
        headers={"Content-Disposition": f"attachment; filename=judge_digest_{pid}.md"},
    )
