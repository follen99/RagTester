"""
Fase 3 — export multi-giudice.

`export_run_json` (exporter.py) resta l'API pubblica invariata (default
baseline, forma byte-per-byte identica ai dati storici — vedi
scripts/verify_multijudge_migration.py). Questo modulo aggiunge gli export
che servono all'analisi *fuori* dal tool (§7.5): α di Krippendorff e κ pesato
restano deliberatamente fuori dal tool stesso (§7.6), calcolabili da questi
CSV con pandas/scipy/krippendorff.
"""
from __future__ import annotations

import csv
import json
import statistics
from datetime import datetime, timezone
from io import StringIO

from ..database import get_db
from .evaluations import list_versions
from .exporter import _get_hardware_info, _fmt
from .judge_agreement import (
    list_project_judges,
    pairs_for_judge_models,
    compute_agreement,
    compute_self_consistency,
    version_reliability,
)

_SCORE_KEYS = ("answer_correctness", "context_relevance", "faithfulness", "answer_relevance")


def export_run_multi_judge_json(run_id: int) -> dict:
    """
    Superset di export_run_json: TUTTE le evaluation_versions di una run in un
    unico file. `result_id`/`golden_item_id` sono identificativi stabili per
    allineare i giudici sullo stesso item (l'export legacy usa un indice
    posizionale che non serve a questo scopo). Ogni valutazione porta
    `"failed": true/false` esplicito, così un fallimento del giudice A non
    scarta l'item anche per il giudice B (esclusione a coppie, §7.5).
    """
    with get_db() as conn:
        run = conn.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
        if not run:
            raise ValueError(f"Run {run_id} not found")

        results = conn.execute(
            "SELECT * FROM run_results WHERE run_id = ? ORDER BY id", (run_id,)
        ).fetchall()

        versions = list_versions(conn, run_id)

        evals_by_result: dict[int, list[dict]] = {}
        if versions:
            version_ids = [v["id"] for v in versions]
            placeholders = ",".join("?" for _ in version_ids)
            rows = conn.execute(
                f"SELECT * FROM evaluations WHERE evaluation_version_id IN ({placeholders})",
                version_ids,
            ).fetchall()
            for row in rows:
                evals_by_result.setdefault(row["result_id"], []).append(dict(row))

    run_dict = dict(run)
    metadata = {
        "timestamp": run_dict.get("started_at") or run_dict.get("created_at"),
        "rag_model": run_dict.get("rag_model", ""),
        "embedding_model": run_dict.get("embedding_model", ""),
        "retriever_config": {"top_k": run_dict.get("top_k", 8)},
        "hardware_info": _get_hardware_info(),
        "evaluation_versions": [
            {
                "evaluation_version_id": v["id"],
                "label": v["label"],
                "judge_model": v["judge_model"],
                "provider_kind": v["provider_kind"],
                "judge_temperature": v["judge_temperature"],
                "prompt_hash": v["prompt_hash"],
                "is_baseline": bool(v["is_baseline"]),
                "n_scored": v["n_scored"],
                "n_failed": v["n_scored_failed"],
            }
            for v in versions
        ],
    }

    items = []
    for row in results:
        r = dict(row)
        retrieved_contexts = r.get("retrieved_contexts")
        if isinstance(retrieved_contexts, str):
            try:
                retrieved_contexts = json.loads(retrieved_contexts)
            except Exception:
                retrieved_contexts = []

        item = {
            "result_id": r["id"],
            "golden_item_id": r.get("golden_item_id"),
            "category": r.get("category", "standard"),
            "query": r.get("query", ""),
            "expected_answer": r.get("expected_answer", ""),
            "generated_answer": r.get("generated_answer", ""),
            "status": r.get("status", "pending"),
            "retrieved_contexts": retrieved_contexts or [],
            "latency_sec": r.get("latency_sec", 0.0),
            "output_token_count": r.get("output_token_count", 0),
            "evaluations": [],
        }
        for ev in evals_by_result.get(r["id"], []):
            failed = any(ev.get(k) is not None and ev.get(k) < 0 for k in _SCORE_KEYS)
            item["evaluations"].append({
                "evaluation_version_id": ev["evaluation_version_id"],
                "judge_model": ev["evaluator_model"],
                "answer_correctness": ev["answer_correctness"],
                "context_relevance": ev["context_relevance"],
                "faithfulness": ev["faithfulness"],
                "answer_relevance": ev["answer_relevance"],
                "attempts": ev["attempts"],
                "evaluated_at": ev["evaluated_at"],
                "failed": failed,
            })
        items.append(item)

    return {"run_metadata": metadata, "results": items}


def export_judge_scores_csv(run_ids: list[int]) -> str:
    """
    CSV long/tidy: una riga per (run, item, giudice, metrica). Include TUTTE
    le evaluation_versions delle run indicate (non solo la baseline) — è il
    formato che pandas.pivot + krippendorff/scipy consumano direttamente per
    α di Krippendorff, κ pesato, ρ di Spearman, disaggregabili per categoria.
    """
    headers = [
        "run_id", "run_name", "rag_model", "project_id", "golden_item_id", "result_id",
        "category", "evaluation_version_id", "judge_label", "judge_model", "repetition",
        "judge_temperature", "prompt_hash", "metric", "score", "failed", "attempts",
    ]

    with get_db() as conn:
        rows_out = []
        for run_id in run_ids:
            run = conn.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
            if not run:
                continue
            versions = list_versions(conn, run_id)
            # `repetition` distingue più valutazioni dello STESSO giudice sulla
            # stessa run: senza, in pandas non si può separare la variabilità
            # test-retest del giudice da quella fra giudici diversi.
            repetition_by_version: dict[int, int] = {}
            seen_per_judge: dict[str, int] = {}
            for v in versions:  # già ordinate per created_at, id
                seen_per_judge[v["judge_model"]] = seen_per_judge.get(v["judge_model"], 0) + 1
                repetition_by_version[v["id"]] = seen_per_judge[v["judge_model"]]

            for v in versions:
                evals = conn.execute(
                    """SELECT e.*, rr.golden_item_id, rr.category
                       FROM evaluations e JOIN run_results rr ON rr.id = e.result_id
                       WHERE e.evaluation_version_id = ?""",
                    (v["id"],),
                ).fetchall()
                for ev in evals:
                    for metric in _SCORE_KEYS:
                        score = ev[metric]
                        failed = score is not None and score < 0
                        rows_out.append({
                            "run_id": run_id, "run_name": run["name"], "rag_model": run["rag_model"],
                            "project_id": run["project_id"], "golden_item_id": ev["golden_item_id"],
                            "result_id": ev["result_id"], "category": ev["category"],
                            "evaluation_version_id": v["id"], "judge_label": v["label"],
                            "judge_model": v["judge_model"],
                            "repetition": repetition_by_version[v["id"]],
                            "judge_temperature": v["judge_temperature"],
                            "prompt_hash": v["prompt_hash"], "metric": metric,
                            "score": None if failed else score, "failed": failed,
                            "attempts": ev["attempts"],
                        })

    output = StringIO()
    writer = csv.writer(output)
    writer.writerow(headers)
    for row in rows_out:
        writer.writerow([row[h] if row[h] is not None else "" for h in headers])
    return output.getvalue()


def export_judge_agreement_csv(project_id: int, judge_models: list[str] | None = None) -> str:
    """
    Una riga per (coppia di giudici × metrica × gruppo), gruppo in
    {overall, run, category} — tutti e tre insieme, non uno a scelta: un CSV
    va dumpato per intero e filtrato poi in pandas. Se `judge_models` non è
    specificato, confronta TUTTE le coppie di giudici distinti nel progetto.
    """
    headers = [
        "project_id", "group_type", "group_key", "judge_a", "judge_b", "metric",
        "n_pairs", "mean_delta", "mae", "sd_delta", "spearman_rho", "pct_within_10", "pct_within_20",
    ]

    with get_db() as conn:
        judges = list_project_judges(conn, project_id)
        models = judge_models or [j["judge_model"] for j in judges]

        rows_out = []
        for i in range(len(models)):
            for j in range(i + 1, len(models)):
                model_a, model_b = models[i], models[j]
                pairs = pairs_for_judge_models(judges, model_a, model_b)
                if not pairs:
                    continue
                result_run = compute_agreement(conn, pairs, group_by="run")
                result_cat = compute_agreement(conn, pairs, group_by="category")

                def _add(group_type, group_key, by_metric):
                    for metric, stats in by_metric.items():
                        rows_out.append({
                            "project_id": project_id, "group_type": group_type, "group_key": group_key,
                            "judge_a": model_a, "judge_b": model_b, "metric": metric,
                            **{k: stats.get(k) for k in (
                                "n_pairs", "mean_delta", "mae", "sd_delta",
                                "spearman_rho", "pct_within_10", "pct_within_20",
                            )},
                        })

                _add("overall", "", result_run["overall"])
                for run_id, by_metric in result_run["groups"].items():
                    _add("run", run_id, by_metric)
                for category, by_metric in result_cat["groups"].items():
                    _add("category", category, by_metric)

    output = StringIO()
    writer = csv.writer(output)
    writer.writerow(headers)
    for row in rows_out:
        writer.writerow([row[h] if row[h] is not None else "" for h in headers])
    return output.getvalue()


def export_judge_reliability_csv(project_id: int) -> str:
    """Una riga per (giudice × run): il dato dietro «un SLM come giudice fallisce nel X% dei casi»."""
    headers = [
        "judge_label", "judge_model", "provider_kind", "run_id", "rag_model",
        "n_eligible", "n_scored", "n_failed", "n_second_opinions", "mean_attempts", "coverage_pct",
    ]

    with get_db() as conn:
        judges = list_project_judges(conn, project_id)
        rows_out = []
        for j in judges:
            for app in j["applications"]:
                rel = version_reliability(conn, app["version_id"])
                rows_out.append({
                    "judge_label": app["label"], "judge_model": j["judge_model"],
                    "provider_kind": j["provider_kind"], "run_id": app["run_id"],
                    "rag_model": app["rag_model"],
                    "n_eligible": rel.get("n_eligible"), "n_scored": rel.get("n_scored"),
                    "n_failed": rel.get("n_failed"), "n_second_opinions": rel.get("n_second_opinions"),
                    "mean_attempts": rel.get("mean_attempts"), "coverage_pct": rel.get("coverage_pct"),
                })

    output = StringIO()
    writer = csv.writer(output)
    writer.writerow(headers)
    for row in rows_out:
        writer.writerow([row[h] if row[h] is not None else "" for h in headers])
    return output.getvalue()


def export_judge_stability_csv(project_id: int) -> str:
    """
    Stabilità test-retest: una riga per (giudice × run × metrica), più una riga
    `metric='__aggregate__'` con la deviazione standard dell'Avg Quality fra
    ripetizioni — quest'ultima è la variabilità del numero che finisce nelle
    tabelle della tesi. Solo per i giudici con ≥2 ripetizioni sulla stessa run.
    """
    headers = [
        "project_id", "judge_model", "provider_kind", "run_id", "run_name", "rag_model",
        "n_repetitions", "metric", "n_items", "mean_item_stdev", "max_item_stdev",
        "pct_identical", "avg_quality_per_repetition", "avg_quality_stdev", "avg_quality_range",
    ]

    with get_db() as conn:
        judges = list_project_judges(conn, project_id)
        rows_out = []
        for j in judges:
            if j.get("max_repetitions", 0) < 2:
                continue
            sc = compute_self_consistency(conn, project_id, j["judge_model"], j["provider_kind"])
            for run in sc.get("runs", []):
                base = {
                    "project_id": project_id, "judge_model": j["judge_model"],
                    "provider_kind": j["provider_kind"], "run_id": run["run_id"],
                    "run_name": run["run_name"], "rag_model": run["rag_model"],
                    "n_repetitions": run["n_repetitions"],
                }
                for metric, stats in run["metrics"].items():
                    rows_out.append({
                        **base, "metric": metric,
                        "n_items": stats["n_items"],
                        "mean_item_stdev": stats["mean_item_stdev"],
                        "max_item_stdev": stats["max_item_stdev"],
                        "pct_identical": stats["pct_identical"],
                        "avg_quality_per_repetition": None,
                        "avg_quality_stdev": None, "avg_quality_range": None,
                    })
                rows_out.append({
                    **base, "metric": "__aggregate__",
                    "n_items": None, "mean_item_stdev": None,
                    "max_item_stdev": None, "pct_identical": None,
                    "avg_quality_per_repetition": " | ".join(
                        str(v) for v in run["avg_quality_per_repetition"]
                    ),
                    "avg_quality_stdev": run["avg_quality_stdev"],
                    "avg_quality_range": run["avg_quality_range"],
                })

    output = StringIO()
    writer = csv.writer(output)
    writer.writerow(headers)
    for row in rows_out:
        writer.writerow([row[h] if row[h] is not None else "" for h in headers])
    return output.getvalue()


def export_judge_digest_md(project_id: int, judge_models: list[str] | None = None) -> str:
    """
    Digest Markdown sul modello di exporter.export_ai_digest_md, con l'asse
    giudice al posto dell'asse run: affidabilità → matrice di accordo →
    disaggregazione per categoria → top disaccordi. Solo id e punteggi,
    nessun testo di domande/risposte nella parte aggregata (la sezione dei
    top disaccordi cita il testo, come l'equivalente per-run già esistente).
    """
    with get_db() as conn:
        judges = list_project_judges(conn, project_id)
        models = judge_models or [j["judge_model"] for j in judges]

    if not judges:
        return "# Nessun giudice trovato per questo progetto\n"

    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    out: list[str] = []
    out.append("# RAG-Tester — Digest confronto fra giudici")
    out.append("")
    out.append(f"_Generato: {now} · {len(models)} giudici · metriche 0-100 (qualità)._")
    out.append("")

    # ── Livello 1: affidabilità operativa ──────────────────────────────
    out.append("## 1. Affidabilità operativa per giudice")
    out.append("")
    out.append("| Giudice | Provider | Run | Copertura | Falliti | Secondi giudizi | Tentativi medi |")
    out.append("|---------|----------|-----|-----------|---------|------------------|----------------|")
    for j in judges:
        if j["judge_model"] not in models:
            continue
        r = j["reliability"]
        cov = f"{r.get('coverage_pct')}%" if r.get("coverage_pct") is not None else "—"
        out.append(
            f"| {j['judge_model']} | {j['provider_kind']} | {r.get('n_runs', 0)} "
            f"| {cov} ({r.get('n_scored', 0)}/{r.get('n_eligible', 0)}) "
            f"| {r.get('n_failed', 0)} | {r.get('n_second_opinions', 0)} "
            f"| {_fmt(r.get('mean_attempts'), 2)} |"
        )
    out.append("")

    # ── Livello 1-bis: stabilità test-retest ──────────────────────────
    # Va letta PRIMA dell'accordo fra giudici: è il pavimento di rumore contro
    # cui interpretarlo. Un disaccordo fra A e B più piccolo della variabilità
    # di A con sé stesso non è una differenza di giudizio, è rumore.
    with get_db() as conn:
        stability = [
            (j, compute_self_consistency(conn, project_id, j["judge_model"], j["provider_kind"]))
            for j in judges
            if j["judge_model"] in models and j.get("max_repetitions", 0) >= 2
        ]

    out.append("## 1-bis. Stabilità test-retest (stesso giudice, stessi item)")
    out.append("")
    if not stability:
        out.append("_Nessun giudice ha ripetizioni (≥2 valutazioni sulla stessa run): "
                   "la variabilità interna al giudice non è misurabile._")
        out.append("")
    else:
        out.append("| Giudice | Run con rip. | Dev.std media per item (Avg Quality) | Dev.std Avg Quality aggregata | Max |")
        out.append("|---------|--------------|--------------------------------------|-------------------------------|-----|")
        for j, sc in stability:
            ov = sc.get("overall", {})
            item_sd = ov.get("avg_quality", {}).get("mean_item_stdev")
            agg = ov.get("aggregate", {})
            out.append(
                f"| {j['judge_model']} | {sc.get('n_runs_with_repetitions', 0)} "
                f"| {_fmt(item_sd, 2)} | {_fmt(agg.get('mean_avg_quality_stdev'), 3)} "
                f"| {_fmt(agg.get('max_avg_quality_stdev'), 3)} |"
            )
        out.append("")
        for j, sc in stability:
            out.append(f"### {j['judge_model']} — dettaglio per run")
            out.append("")
            out.append("| Run | Modello RAG | Rip. | Avg Quality per ripetizione | Dev.std | Escursione |")
            out.append("|-----|-------------|------|------------------------------|---------|------------|")
            for run in sc.get("runs", []):
                per_rep = " · ".join(str(v) for v in run["avg_quality_per_repetition"])
                out.append(
                    f"| {run['run_name']} | {run['rag_model']} | {run['n_repetitions']} "
                    f"| {per_rep} | {_fmt(run['avg_quality_stdev'], 3)} "
                    f"| {_fmt(run['avg_quality_range'], 3)} |"
                )
            out.append("")

    # ── Livello 2: matrice di accordo (overall, per coppia) ────────────
    out.append("## 2. Accordo fra coppie di giudici (overall)")
    out.append("")
    with get_db() as conn:
        for i in range(len(models)):
            for k in range(i + 1, len(models)):
                model_a, model_b = models[i], models[k]
                pairs = pairs_for_judge_models(judges, model_a, model_b)
                if not pairs:
                    continue
                result = compute_agreement(conn, pairs, group_by="category")
                out.append(f"### {model_a} vs {model_b} ({len(pairs)} run in comune)")
                out.append("")
                out.append("| Metrica | N coppie | Bias (B−A) | MAE | Dev.std Δ | Entro ±10 | ρ Spearman |")
                out.append("|---------|----------|------------|-----|-----------|-----------|------------|")
                for metric, stats in result["overall"].items():
                    out.append(
                        f"| {metric} | {stats['n_pairs']} | {_fmt(stats['mean_delta'])} "
                        f"| {_fmt(stats['mae'])} | {_fmt(stats['sd_delta'])} "
                        f"| {_fmt(stats['pct_within_10'])}% | {_fmt(stats['spearman_rho'], 3)} |"
                    )
                out.append("")

                # ── Livello 3: disaggregazione per categoria ───────────
                out.append(f"#### {model_a} vs {model_b} — per categoria (avg_quality)")
                out.append("")
                out.append("| Categoria | N coppie | Bias (B−A) | MAE | ρ Spearman |")
                out.append("|-----------|----------|------------|-----|------------|")
                for category, by_metric in result["groups"].items():
                    stats = by_metric.get("avg_quality", {})
                    if not stats.get("n_pairs"):
                        continue
                    out.append(
                        f"| {category} | {stats['n_pairs']} | {_fmt(stats['mean_delta'])} "
                        f"| {_fmt(stats['mae'])} | {_fmt(stats['spearman_rho'], 3)} |"
                    )
                out.append("")

    return "\n".join(out)
