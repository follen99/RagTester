#!/usr/bin/env python3
"""
Disaggregazioni §4.12 di una campagna di meta-valutazione — la parte che
RagTester NON calcola già.

Tutto il resto (L1-L4: affidabilità, α di Krippendorff, η, modello additivo,
self-enhancement, graduatoria corretta, bootstrap a grappoli, TOST) è nel
digest dell'app, che va esportato con `campaign_id`:

    POST /api/projects/<pid>/judges/export-digest-md  {"campaign_id": N}

Questo script aggiunge le tre disaggregazioni previste dal protocollo (per
metrica di giudizio, per categoria di domanda, per configurazione valutata),
il collegio come giudice sintetico (§4.12.1) e il costo per giudice (§4.12.2),
e scrive un digest condensato: poche pagine, non il dataset. È il file che una
chat futura legge al posto dei CSV grezzi, che per una campagna 8×7×3 sono
~67k righe.

Nessuna dipendenza esterna (niente pandas/numpy), come il resto del progetto:
i primitivi statistici vengono da app/services/judge_stats.py e
judge_agreement.py, così le formule restano una sola.

Uso:
    python scripts/analyze_campaign.py --campaign-id 2
    python scripts/analyze_campaign.py --campaign-id 2 --out doc/campagna2.md
"""
from __future__ import annotations

import argparse
import statistics
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from app.database import get_db  # noqa: E402
from app.services import judge_stats  # noqa: E402
from app.services.judge_agreement import _spearman  # noqa: E402

METRICS = ("avg_quality", "answer_correctness", "context_relevance", "faithfulness", "answer_relevance")


def _fmt(v, nd=2):
    return "—" if v is None else f"{v:.{nd}f}"


def _mean(vals):
    return sum(vals) / len(vals) if vals else None


def _parse_ts(s: str | None):
    if not s:
        return None
    try:
        return datetime.fromisoformat(s.replace("Z", "+00:00"))
    except ValueError:
        return None


# ── Contesto della campagna ────────────────────────────────────────────────

def load_context(conn, campaign_id: int) -> dict:
    cells = conn.execute(
        """SELECT judge_model, provider_kind, run_id, repetition, affinity,
                  evaluation_version_id AS vid, completed_at
           FROM judge_campaign_cells
           WHERE campaign_id = ? AND status = 'done' AND evaluation_version_id IS NOT NULL""",
        (campaign_id,),
    ).fetchall()
    if not cells:
        raise SystemExit(f"Campagna {campaign_id}: nessuna cella completata.")

    category = {
        r["id"]: r["category"]
        for r in conn.execute(
            """SELECT rr.id, rr.category FROM run_results rr
               JOIN judge_campaign_items i ON i.result_id = rr.id
               WHERE i.campaign_id = ?""",
            (campaign_id,),
        )
    }
    return {
        "cells": [dict(c) for c in cells],
        "judges": sorted({c["judge_model"] for c in cells}),
        "runs": sorted({c["run_id"] for c in cells}),
        "repetitions": sorted({c["repetition"] for c in cells}),
        "provider_kind": {c["judge_model"]: c["provider_kind"] for c in cells},
        "category": category,
        "rag_model": {
            r["id"]: r["rag_model"]
            for r in conn.execute("SELECT id, rag_model FROM runs")
        },
    }


# ── §4.12 — per metrica di giudizio ────────────────────────────────────────

def section_per_metric(conn, campaign_id: int, ctx: dict) -> list[str]:
    """
    L'app calcola il modello additivo e la graduatoria su una metrica alla
    volta; qui si scorrono tutte, perché una conclusione che regge su
    avg_quality ma si rovescia su faithfulness non è la stessa conclusione.
    """
    rep = ctx["repetitions"][0]
    out = ["## 1. Disaggregazione per metrica di giudizio (§4.12)", ""]
    out.append(f"_Ripetizione {rep}. α_giudice = severità stimata sulle sole celle eterologhe._")
    out.append("")
    out.append("| Metrica | α Krippendorff | τ grezza↔corretta | Δ_self | sd residui hetero | Graduatoria corretta |")
    out.append("|---------|----------------|-------------------|--------|-------------------|----------------------|")
    per_metric_alpha = {}
    for metric in METRICS:
        cells = judge_stats.load_cell_means(conn, campaign_id, metric, rep)
        model = judge_stats.additive_model(cells)
        enh = judge_stats.self_enhancement(cells, model)
        rank = judge_stats.corrected_ranking(cells, model)
        kripp = judge_stats.krippendorff_alpha_for_campaign(conn, campaign_id, metric, rep)
        per_metric_alpha[metric] = model["alpha"]
        order = " > ".join(str(r) for r in rank["corrected_ranking"])
        out.append(
            f"| {metric} | {_fmt(kripp.get('alpha'), 3)} | {_fmt(rank['kendall_tau'], 3)} "
            f"| {_fmt(enh['delta_self'], 3)} | {_fmt(enh['hetero_residual_sd'], 3)} | {order} |"
        )
    out.append("")

    out.append("Severità α per giudice e metrica (positivo = giudica più generosamente del previsto):")
    out.append("")
    out.append("| Giudice | " + " | ".join(METRICS) + " |")
    out.append("|---|" + "---|" * len(METRICS))
    for judge in ctx["judges"]:
        vals = [_fmt(per_metric_alpha[m].get(judge), 2) for m in METRICS]
        out.append(f"| {judge} | " + " | ".join(vals) + " |")
    out.append("")
    return out


# ── §4.12 — per categoria di domanda ───────────────────────────────────────

def section_per_category(conn, campaign_id: int, ctx: dict) -> list[str]:
    """
    Accordo e severità disaggregati per categoria: è dove ci si aspetta che i
    giudici piccoli cedano per primi (avversariali, astensione) senza che la
    media complessiva lo mostri.
    """
    rep = ctx["repetitions"][0]
    scores = judge_stats.load_item_scores(conn, campaign_id, "avg_quality", rep)

    by_cat: dict[str, list[dict]] = defaultdict(list)
    for (_run_id, result_id), per_judge in scores.items():
        by_cat[ctx["category"].get(result_id, "?")].append(per_judge)

    out = ["## 2. Disaggregazione per categoria di domanda (§4.12)", ""]
    out.append(f"_avg_quality, ripetizione {rep}, celle diagonali escluse (§4.10.4)._")
    out.append("")
    out.append("| Categoria | N item | α Krippendorff | Media fra giudici | Escursione fra giudici |")
    out.append("|-----------|--------|----------------|-------------------|------------------------|")
    for cat in sorted(by_cat):
        units = [list(d.values()) for d in by_cat[cat]]
        kripp = judge_stats.krippendorff_alpha_interval(units)
        per_judge: dict[str, list[float]] = defaultdict(list)
        for d in by_cat[cat]:
            for judge, v in d.items():
                per_judge[judge].append(v)
        judge_means = [_mean(v) for v in per_judge.values()]
        out.append(
            f"| {cat} | {len(by_cat[cat])} | {_fmt(kripp.get('alpha'), 3)} "
            f"| {_fmt(_mean(judge_means))} | {_fmt(max(judge_means) - min(judge_means))} |"
        )
    out.append("")

    out.append("Punteggio medio per giudice e categoria:")
    out.append("")
    cats = sorted(by_cat)
    out.append("| Giudice | " + " | ".join(cats) + " |")
    out.append("|---|" + "---|" * len(cats))
    for judge in ctx["judges"]:
        row = []
        for cat in cats:
            vals = [d[judge] for d in by_cat[cat] if judge in d]
            row.append(_fmt(_mean(vals)))
        out.append(f"| {judge} | " + " | ".join(row) + " |")
    out.append("")
    return out


# ── §4.12 — per configurazione valutata ────────────────────────────────────

def section_per_config(conn, campaign_id: int, ctx: dict) -> list[str]:
    rep = ctx["repetitions"][0]
    cells = judge_stats.load_cell_means(conn, campaign_id, "avg_quality", rep)
    by_run: dict[int, dict[str, float]] = defaultdict(dict)
    for c in cells:
        by_run[c["run_id"]][c["judge_model"]] = c["mean_score"]

    out = ["## 3. Disaggregazione per configurazione valutata (§4.12)", ""]
    out.append(f"_avg_quality per cella, ripetizione {rep}. `self` = giudice e generatore coincidono._")
    out.append("")
    out.append("| Run | Modello generatore | " + " | ".join(ctx["judges"]) + " | media | dev.std |")
    out.append("|---|---|" + "---|" * (len(ctx["judges"]) + 2))
    affinity = {(c["judge_model"], c["run_id"]): c["affinity"] for c in ctx["cells"]}
    for run_id in ctx["runs"]:
        vals = []
        for judge in ctx["judges"]:
            v = by_run[run_id].get(judge)
            mark = "*" if affinity.get((judge, run_id)) == "self" else ""
            vals.append(_fmt(v, 1) + mark)
        numeric = [v for v in by_run[run_id].values()]
        out.append(
            f"| {run_id} | {ctx['rag_model'].get(run_id, '?')} | " + " | ".join(vals)
            + f" | {_fmt(_mean(numeric), 1)} "
            + f"| {_fmt(statistics.pstdev(numeric) if len(numeric) > 1 else None, 2)} |"
        )
    out.append("")
    out.append("_`*` = cella diagonale: entra nell'analisi del bias, non in quella della concordanza._")
    out.append("")
    return out


# ── §4.12.1 — il collegio come giudice sintetico ───────────────────────────

def section_panel(conn, campaign_id: int, ctx: dict, reference: str) -> list[str]:
    """
    Collegio = mediana, per item, dei giudici locali (provider ollama). La
    mediana e non la media: con giudici degeneri o che falliscono la mediana
    non si lascia trascinare da un singolo valore estremo.

    Da riportare come ESPLORATIVA: la regola di aggregazione è stata fissata a
    priori e non ottimizzata sui dati, ma resta una scelta fra molte possibili.
    """
    panel_members = [j for j in ctx["judges"] if ctx["provider_kind"].get(j) == "ollama"]
    out = ["## 4. Collegio come giudice sintetico (§4.12.1) — esplorativa", ""]
    if len(panel_members) < 3 or reference not in ctx["judges"]:
        out.append("_Non calcolabile: servono almeno 3 giudici locali e un giudice di riferimento._")
        out.append("")
        return out

    out.append(
        f"Collegio = **mediana per item** di {len(panel_members)} giudici locali "
        f"({', '.join(panel_members)}). Riferimento: `{reference}`. "
        "Regola di aggregazione fissata a priori, non ottimizzata sui dati."
    )
    out.append("")

    # Stabilità del collegio fra ripetizioni + accordo col riferimento, per rip.
    out.append("| Ripetizione | N item | Media collegio | Media riferimento | Bias | MAE | ρ Spearman |")
    out.append("|---|---|---|---|---|---|---|")
    panel_by_rep: dict[int, dict[tuple, float]] = {}
    for rep in ctx["repetitions"]:
        # exclude_affinities=() perché il collegio è una media di giudici: la
        # diagonale di UN membro non contamina la mediana come contaminerebbe
        # un giudice singolo, e toglierla renderebbe il collegio incoerente
        # fra un item e l'altro.
        scores = judge_stats.load_item_scores(conn, campaign_id, "avg_quality", rep, exclude_affinities=())
        panel, ref, keys = [], [], []
        collapsed = {}
        for key, per_judge in scores.items():
            members = [per_judge[m] for m in panel_members if m in per_judge]
            if len(members) < 3 or reference not in per_judge:
                continue
            collapsed[key] = statistics.median(members)
            panel.append(collapsed[key])
            ref.append(per_judge[reference])
            keys.append(key)
        panel_by_rep[rep] = collapsed
        if not panel:
            continue
        deltas = [p - r for p, r in zip(panel, ref)]
        out.append(
            f"| {rep} | {len(panel)} | {_fmt(_mean(panel))} | {_fmt(_mean(ref))} "
            f"| {_fmt(_mean(deltas))} | {_fmt(_mean([abs(d) for d in deltas]))} "
            f"| {_fmt(_spearman(panel, ref), 3)} |"
        )
    out.append("")

    # L2 del collegio: quanto varia il collegio fra ripetizioni sugli stessi item.
    if len(ctx["repetitions"]) >= 2:
        r1, r2 = ctx["repetitions"][0], ctx["repetitions"][1]
        common = set(panel_by_rep[r1]) & set(panel_by_rep[r2])
        intra = [abs(panel_by_rep[r1][k] - panel_by_rep[r2][k]) for k in common]
        out.append(
            f"**L2 del collegio:** MAE fra ripetizione {r1} e {r2} = {_fmt(_mean(intra), 3)} "
            f"su {len(intra)} item — da confrontare con il MAE_intra dei singoli giudici "
            "nella sezione 3.1 del digest dell'app."
        )
        out.append("")

    # L4 del collegio: la graduatoria dei generatori che ne discende.
    rep = ctx["repetitions"][0]
    scores = judge_stats.load_item_scores(conn, campaign_id, "avg_quality", rep, exclude_affinities=())
    by_run: dict[int, list[float]] = defaultdict(list)
    for (run_id, result_id), per_judge in scores.items():
        members = [per_judge[m] for m in panel_members if m in per_judge]
        if len(members) >= 3:
            by_run[run_id].append(statistics.median(members))
    panel_rank = sorted(by_run, key=lambda r: _mean(by_run[r]), reverse=True)

    cells = judge_stats.load_cell_means(conn, campaign_id, "avg_quality", rep)
    corrected = judge_stats.corrected_ranking(cells, judge_stats.additive_model(cells))
    tau = judge_stats._kendall_tau(panel_rank, corrected["corrected_ranking"])
    out.append("| Run | Media collegio | Posizione collegio | Posizione graduatoria corretta |")
    out.append("|---|---|---|---|")
    for run_id in panel_rank:
        pos_corr = corrected["corrected_ranking"].index(run_id) + 1
        out.append(
            f"| {run_id} | {_fmt(_mean(by_run[run_id]))} "
            f"| {panel_rank.index(run_id) + 1} | {pos_corr} |"
        )
    out.append("")
    out.append(f"**τ di Kendall collegio ↔ graduatoria corretta su β̂: {_fmt(tau, 3)}**")
    out.append("")
    return out


# ── §4.12.2 — costo per giudice ────────────────────────────────────────────

def section_cost(conn, campaign_id: int, ctx: dict) -> list[str]:
    """
    Tempo per item dai timestamp di `evaluations`, non da
    `completed_at - created_at` della cella: una cella creata resta in coda
    finché la campagna non la raggiunge, e quella differenza misura l'attesa,
    non il giudizio (per questa campagna la sovrastima è di un ordine di
    grandezza). Si usa la MEDIANA degli intervalli fra valutazioni
    consecutive, che è insensibile alle pause fra una sessione e l'altra; la
    media è riportata accanto proprio per rendere visibile quella distorsione.
    """
    out = ["## 5. Costo per giudice (§4.12.2)", ""]
    out.append(
        "_Mediana degli intervalli fra valutazioni consecutive dentro la stessa cella. "
        "La media include le pause fra sessioni e le attese in coda: è riportata solo "
        "come controllo, non come stima._"
    )
    out.append("")
    out.append("| Giudice | Provider | Celle | Sec/item (mediana) | Sec/item (media, distorta) | Stima 100 item |")
    out.append("|---------|----------|-------|--------------------|-----------------------------|----------------|")

    gaps_by_judge: dict[str, list[float]] = defaultdict(list)
    for cell in ctx["cells"]:
        ts = [
            _parse_ts(r["evaluated_at"])
            for r in conn.execute(
                "SELECT evaluated_at FROM evaluations WHERE evaluation_version_id = ? ORDER BY evaluated_at",
                (cell["vid"],),
            )
        ]
        ts = [t for t in ts if t]
        gaps_by_judge[cell["judge_model"]].extend(
            (b - a).total_seconds() for a, b in zip(ts, ts[1:])
        )

    for judge in sorted(ctx["judges"], key=lambda j: statistics.median(gaps_by_judge[j]) if gaps_by_judge[j] else 0):
        gaps = gaps_by_judge[judge]
        if not gaps:
            continue
        med = statistics.median(gaps)
        n_cells = sum(1 for c in ctx["cells"] if c["judge_model"] == judge)
        out.append(
            f"| {judge} | {ctx['provider_kind'].get(judge)} | {n_cells} | {_fmt(med, 1)} "
            f"| {_fmt(statistics.mean(gaps), 1)} | {_fmt(med * 100 / 60, 1)} min |"
        )
    out.append("")
    return out


# ── Composizione ───────────────────────────────────────────────────────────

def build_report(conn, campaign_id: int, reference: str) -> str:
    ctx = load_context(conn, campaign_id)
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    n_items = conn.execute(
        "SELECT COUNT(*) FROM judge_campaign_items WHERE campaign_id = ?", (campaign_id,)
    ).fetchone()[0]

    out = [
        f"# Campagna #{campaign_id} — disaggregazioni §4.12",
        "",
        f"_Generato: {now} · {len(ctx['judges'])} giudici × {len(ctx['runs'])} run × "
        f"{len(ctx['repetitions'])} ripetizioni = {len(ctx['cells'])} celle · "
        f"substrato {n_items} item._",
        "",
        "L1-L4 (affidabilità, α, η, self-enhancement, graduatoria corretta, bootstrap, TOST) "
        "stanno nel digest dell'app, esportato con `campaign_id`. Qui c'è solo ciò che "
        "l'app non calcola.",
        "",
    ]
    out += section_per_metric(conn, campaign_id, ctx)
    out += section_per_category(conn, campaign_id, ctx)
    out += section_per_config(conn, campaign_id, ctx)
    out += section_panel(conn, campaign_id, ctx, reference)
    out += section_cost(conn, campaign_id, ctx)
    return "\n".join(out)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--campaign-id", type=int, required=True)
    ap.add_argument("--reference", default="gemini-3.1-flash-lite-preview",
                    help="Giudice di riferimento per il confronto col collegio (default: il giudice esterno §4.10.5)")
    ap.add_argument("--out", type=Path, help="File di destinazione (default: stdout)")
    args = ap.parse_args()

    with get_db() as conn:
        report = build_report(conn, args.campaign_id, args.reference)

    if args.out:
        args.out.write_text(report, encoding="utf-8")
        print(f"Scritto {args.out} ({len(report) // 1024} KB)")
    else:
        print(report)


if __name__ == "__main__":
    main()
