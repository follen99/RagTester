"""
Statistica della meta-valutazione (Cap. 4 Parte II della tesi): modello
additivo per il self-enhancement bias, ranking corretto, alpha di
Krippendorff (metrica a intervalli), bootstrap a grappoli sulla domanda e
TOST. Tutto calcolato in-app, senza dipendenze esterne (niente numpy/scipy),
sul substrato congelato da una judge_campaign (services/judge_campaign.py).

Riusa i primitivi già esistenti in judge_agreement.py (._clean, _spearman,
compute_self_consistency) invece di duplicarli.
"""
from __future__ import annotations

import random
import sqlite3

_METRICS = ("answer_correctness", "context_relevance", "faithfulness", "answer_relevance")


def _clean(v):
    if v is None or v < 0:
        return None
    return v


def _row_quality(row) -> float | None:
    vals = [_clean(row[k]) for k in _METRICS]
    vals = [v for v in vals if v is not None]
    return sum(vals) / len(vals) if vals else None


# ── Caricamento dati dalla campagna ─────────────────────────────────────────

def load_cell_means(conn: sqlite3.Connection, campaign_id: int, metric: str = "avg_quality", repetition: int = 1) -> list[dict]:
    """
    Una riga per cella (giudice, run) alla ripetizione indicata (default: la
    prima — convenzione condivisa con judge_agreement._first_repetition_by_run):
    {judge_model, run_id, rag_model, affinity, mean_score, n_items}.
    """
    rows = conn.execute(
        """SELECT c.judge_model, c.run_id, c.affinity, c.evaluation_version_id, r.rag_model
           FROM judge_campaign_cells c JOIN runs r ON r.id = c.run_id
           WHERE c.campaign_id = ? AND c.repetition = ? AND c.evaluation_version_id IS NOT NULL
             AND c.status = 'done'""",
        (campaign_id, repetition),
    ).fetchall()

    out = []
    for row in rows:
        vid = row["evaluation_version_id"]
        if metric == "avg_quality":
            score_rows = conn.execute(
                """SELECT answer_correctness, context_relevance, faithfulness, answer_relevance
                   FROM evaluations WHERE evaluation_version_id = ?""",
                (vid,),
            ).fetchall()
            vals = [v for v in (_row_quality(r) for r in score_rows) if v is not None]
        else:
            score_rows = conn.execute(
                f"SELECT {metric} as v FROM evaluations WHERE evaluation_version_id = ?", (vid,)
            ).fetchall()
            vals = [r["v"] for r in score_rows if _clean(r["v"]) is not None]
        if not vals:
            continue
        out.append({
            "judge_model": row["judge_model"], "run_id": row["run_id"], "rag_model": row["rag_model"],
            "affinity": row["affinity"], "mean_score": sum(vals) / len(vals), "n_items": len(vals),
        })
    return out


def load_item_scores(
    conn: sqlite3.Connection, campaign_id: int, metric: str = "avg_quality",
    repetition: int = 1, exclude_affinities: tuple[str, ...] = ("self",),
) -> dict[tuple[int, int], dict[str, float]]:
    """
    {(run_id, result_id): {judge_model: score}} — esclude di default le celle
    'self': l'accordo (L3) va misurato su celle non contaminate dal
    self-enhancement, che si stima separatamente (Cap. 4 §4.10.4 punto 3).
    """
    cells = conn.execute(
        """SELECT judge_model, run_id, affinity, evaluation_version_id
           FROM judge_campaign_cells
           WHERE campaign_id = ? AND repetition = ? AND evaluation_version_id IS NOT NULL
             AND status = 'done'""",
        (campaign_id, repetition),
    ).fetchall()

    out: dict[tuple[int, int], dict[str, float]] = {}
    for c in cells:
        if c["affinity"] in exclude_affinities:
            continue
        vid = c["evaluation_version_id"]
        if metric == "avg_quality":
            rows = conn.execute(
                """SELECT result_id, answer_correctness, context_relevance, faithfulness, answer_relevance
                   FROM evaluations WHERE evaluation_version_id = ?""",
                (vid,),
            ).fetchall()
            for r in rows:
                v = _row_quality(r)
                if v is None:
                    continue
                out.setdefault((c["run_id"], r["result_id"]), {})[c["judge_model"]] = v
        else:
            rows = conn.execute(
                f"SELECT result_id, {metric} as v FROM evaluations WHERE evaluation_version_id = ?", (vid,)
            ).fetchall()
            for r in rows:
                v = _clean(r["v"])
                if v is None:
                    continue
                out.setdefault((c["run_id"], r["result_id"]), {})[c["judge_model"]] = v
    return out


# ── Modello additivo e self-enhancement (Cap. 4 §4.10.3) ────────────────────

def additive_model(cells: list[dict], max_iter: int = 200, tol: float = 1e-6) -> dict:
    """
    q_{j,g} = mu + alpha_j + beta_g + eps_{j,g}, stimato SOLO sulle celle
    'hetero' (Gauss-Seidel iterativo, identificabilità: somma alpha = somma
    beta = 0). Includere le celle 'self'/'family' nella stima farebbe
    rifluire l'effetto cercato dentro i coefficienti di riferimento,
    mascherandolo — è il punto centrale del §4.10.3.
    """
    hetero = [c for c in cells if c["affinity"] == "hetero"]
    judges = sorted({c["judge_model"] for c in hetero})
    gens = sorted({c["run_id"] for c in hetero})
    if not hetero or not judges or not gens:
        return {"mu": None, "alpha": {}, "beta": {}, "n_cells": len(hetero)}

    by_judge: dict[str, list[dict]] = {}
    by_gen: dict[int, list[dict]] = {}
    for c in hetero:
        by_judge.setdefault(c["judge_model"], []).append(c)
        by_gen.setdefault(c["run_id"], []).append(c)

    mu = sum(c["mean_score"] for c in hetero) / len(hetero)
    alpha = {j: 0.0 for j in judges}
    beta = {g: 0.0 for g in gens}

    for _ in range(max_iter):
        max_delta = 0.0
        for j in judges:
            rows = by_judge[j]
            new_a = sum(c["mean_score"] - mu - beta[c["run_id"]] for c in rows) / len(rows)
            max_delta = max(max_delta, abs(new_a - alpha[j]))
            alpha[j] = new_a
        for g in gens:
            rows = by_gen[g]
            new_b = sum(c["mean_score"] - mu - alpha[c["judge_model"]] for c in rows) / len(rows)
            max_delta = max(max_delta, abs(new_b - beta[g]))
            beta[g] = new_b
        mean_a = sum(alpha.values()) / len(alpha)
        mean_b = sum(beta.values()) / len(beta)
        for j in alpha:
            alpha[j] -= mean_a
        for g in beta:
            beta[g] -= mean_b
        mu += mean_a + mean_b
        if max_delta < tol:
            break

    return {
        "mu": round(mu, 4),
        "alpha": {k: round(v, 4) for k, v in alpha.items()},
        "beta": {k: round(v, 4) for k, v in beta.items()},
        "n_cells": len(hetero),
    }


def self_enhancement(cells: list[dict], model: dict) -> dict:
    """
    Residuo di OGNI cella rispetto al modello additivo (stimato sulle sole
    celle eterologhe). Delta_self/Delta_family sono le medie dei residui
    diagonali/di famiglia; la matrice COMPLETA dei residui è sempre
    restituita — è il controllo di falsificazione del §4.10.5: se i residui
    diagonali non eccedono la dispersione di quelli eterologhi, non si è
    dimostrato alcun self-enhancement.
    """
    mu, alpha, beta = model.get("mu"), model.get("alpha", {}), model.get("beta", {})
    residuals = []
    for c in cells:
        a, b = alpha.get(c["judge_model"]), beta.get(c["run_id"])
        if mu is None or a is None or b is None:
            continue
        predicted = mu + a + b
        residuals.append({
            "judge_model": c["judge_model"], "run_id": c["run_id"], "rag_model": c["rag_model"],
            "affinity": c["affinity"], "observed": round(c["mean_score"], 3),
            "predicted": round(predicted, 3), "residual": round(c["mean_score"] - predicted, 3),
        })

    def _vals(aff):
        return [r["residual"] for r in residuals if r["affinity"] == aff]

    def _avg(vals):
        return round(sum(vals) / len(vals), 4) if vals else None

    def _sd(vals):
        if len(vals) < 2:
            return None
        m = sum(vals) / len(vals)
        return round((sum((v - m) ** 2 for v in vals) / len(vals)) ** 0.5, 4)

    self_vals, fam_vals, hetero_vals = _vals("self"), _vals("family"), _vals("hetero")
    return {
        "residuals": residuals,
        "delta_self": _avg(self_vals), "delta_self_n": len(self_vals), "delta_self_sd": _sd(self_vals),
        "delta_family": _avg(fam_vals), "delta_family_n": len(fam_vals),
        "hetero_residual_sd": _sd(hetero_vals),
    }


# ── Graduatoria corretta e concordanza ordinale (Cap. 4 §4.10.4, §4.9.4) ────

def _kendall_tau(order_a: list, order_b: list) -> float | None:
    """Tau (senza correzione per i pari merito) fra due ordinamenti sullo stesso insieme."""
    items = list(order_a)
    if set(order_a) != set(order_b) or len(items) < 2:
        return None
    pos_b = {item: i for i, item in enumerate(order_b)}
    n = len(items)
    concordant = discordant = 0
    for i in range(n):
        for j in range(i + 1, n):
            if pos_b[items[i]] < pos_b[items[j]]:
                concordant += 1
            elif pos_b[items[i]] > pos_b[items[j]]:
                discordant += 1
    total = concordant + discordant
    return round((concordant - discordant) / total, 4) if total else None


def corrected_ranking(cells: list[dict], model: dict) -> dict:
    """
    Graduatoria dei generatori su medie grezze e su beta_g corretto — se
    coincidono, il self-enhancement (per quanto misurabile) non altera le
    conclusioni: è il risultato più forte che questa analisi possa produrre
    (§4.10.4 punto 2).
    """
    raw_by_gen: dict[int, list[float]] = {}
    for c in cells:
        raw_by_gen.setdefault(c["run_id"], []).append(c["mean_score"])
    raw_mean = {g: sum(v) / len(v) for g, v in raw_by_gen.items()}

    beta = model.get("beta", {})
    raw_rank = sorted(raw_mean, key=lambda g: raw_mean[g], reverse=True)
    corrected_rank = sorted(beta, key=lambda g: beta[g], reverse=True)
    tau = _kendall_tau(raw_rank, corrected_rank) if raw_rank and set(raw_rank) == set(corrected_rank) else None

    return {
        "raw_mean": {k: round(v, 3) for k, v in raw_mean.items()},
        "beta_corrected": beta,
        "raw_ranking": raw_rank,
        "corrected_ranking": corrected_rank,
        "kendall_tau": tau,
    }


# ── Alpha di Krippendorff, metrica a intervalli (Cap. 4 §4.9.3) ────────────

def krippendorff_alpha_interval(units: list[list[float]]) -> dict:
    """
    Formula chiusa per dati a intervalli con mancanti (Hayes & Krippendorff
    2007): Do e De ricavati dalle somme dei quadrati entro-unità e sul pool
    totale (identità Sum_ij (xi-xj)^2 = 2*m*S), senza costruire una matrice
    di coincidenza — equivalente ma più semplice da verificare a mano.
    `units`: una lista per item, coi punteggi validi dei soli giudici che
    l'hanno valutato (i mancanti sono semplicemente assenti, non zero).
    """
    do_sum = 0.0
    pooled: list[float] = []
    n_pairable_units = 0
    for values in units:
        m = len(values)
        if m < 2:
            continue
        n_pairable_units += 1
        mean_u = sum(values) / m
        s_u = sum((v - mean_u) ** 2 for v in values)
        do_sum += 2 * m * s_u / (m - 1)
        pooled.extend(values)

    n = len(pooled)
    if n < 2 or n_pairable_units == 0:
        return {"alpha": None, "n_units": n_pairable_units, "n_pairable_values": n}

    do = do_sum / n
    mean_total = sum(pooled) / n
    s_total = sum((v - mean_total) ** 2 for v in pooled)
    de = 2 * s_total / (n - 1)

    if de == 0:
        # Nessuna variabilità nel pool (tutti i giudici hanno dato lo stesso
        # punteggio a tutto): accordo perfetto per definizione, non 0/0.
        alpha = 1.0 if do == 0 else 0.0
    else:
        alpha = 1 - do / de

    return {"alpha": round(alpha, 4), "n_units": n_pairable_units, "n_pairable_values": n}


def krippendorff_alpha_for_campaign(
    conn: sqlite3.Connection, campaign_id: int, metric: str = "avg_quality", repetition: int = 1,
) -> dict:
    item_scores = load_item_scores(conn, campaign_id, metric, repetition)
    units = [list(d.values()) for d in item_scores.values()]
    return krippendorff_alpha_interval(units)


# ── Pavimento di rumore (L2) e rapporto eta (Cap. 4 §4.9.3, eq. 4.1) ───────

def mae_intra(conn: sqlite3.Connection, campaign_id: int, judge_model: str, metric: str = "avg_quality") -> dict:
    """MAE fra ripetizione 1 e 2 dello stesso giudice sugli stessi item — richiede repetition=2 esistente."""
    r1 = load_item_scores(conn, campaign_id, metric, repetition=1, exclude_affinities=())
    r2 = load_item_scores(conn, campaign_id, metric, repetition=2, exclude_affinities=())
    deltas = []
    for key, scores1 in r1.items():
        if judge_model not in scores1:
            continue
        scores2 = r2.get(key, {})
        if judge_model not in scores2:
            continue
        deltas.append(abs(scores1[judge_model] - scores2[judge_model]))
    mae = sum(deltas) / len(deltas) if deltas else None
    return {"judge_model": judge_model, "mae_intra": round(mae, 3) if mae is not None else None, "n_pairs": len(deltas)}


def eta_ratio(mae_inter: float | None, mae_intra_a: float | None, mae_intra_b: float | None) -> float | None:
    """eta = MAE(A,B) / media(MAE_intra_A, MAE_intra_B) — eq. 4.1: eta≈1 ⇒ disaccordo indistinguibile dal rumore."""
    if mae_inter is None:
        return None
    floor_vals = [v for v in (mae_intra_a, mae_intra_b) if v is not None]
    if not floor_vals:
        return None
    floor = sum(floor_vals) / len(floor_vals)
    if floor == 0:
        return None
    return round(mae_inter / floor, 3)


# ── Bootstrap a grappoli sulla domanda e TOST (Cap. 4 §4.9.4, §4.10.1) ─────

def clustered_bootstrap_pair(
    conn: sqlite3.Connection, campaign_id: int, judge_model: str, run_id_a: int, run_id_b: int,
    metric: str = "avg_quality", repetition: int = 1, n_boot: int = 1000, seed: int = 42, ci: float = 0.95,
) -> dict:
    """
    IC bootstrap per la differenza di qualità fra due run (generatori)
    valutate dallo STESSO giudice, ricampionando per golden_item_id — non
    per riga, perché la stessa domanda ricorre in run diverse e trattarne le
    occorrenze come indipendenti sottostimerebbe l'incertezza (§4.9.4 punto 4).
    """
    def _rows(run_id):
        return conn.execute(
            """SELECT rr.golden_item_id, e.answer_correctness, e.context_relevance,
                      e.faithfulness, e.answer_relevance
               FROM judge_campaign_cells c
               JOIN evaluations e ON e.evaluation_version_id = c.evaluation_version_id
               JOIN run_results rr ON rr.id = e.result_id
               WHERE c.campaign_id = ? AND c.run_id = ? AND c.judge_model = ? AND c.repetition = ?
                 AND rr.golden_item_id IS NOT NULL""",
            (campaign_id, run_id, judge_model, repetition),
        ).fetchall()

    def _score_by_item(rows):
        out = {}
        for r in rows:
            v = _row_quality(r) if metric == "avg_quality" else _clean(r[metric])
            if v is not None:
                out[r["golden_item_id"]] = v
        return out

    by_item_a = _score_by_item(_rows(run_id_a))
    by_item_b = _score_by_item(_rows(run_id_b))
    common = sorted(set(by_item_a) & set(by_item_b))
    if not common:
        return {"n_items": 0, "observed_diff": None, "ci_low": None, "ci_high": None}

    n = len(common)
    observed_diff = sum(by_item_a[i] - by_item_b[i] for i in common) / n

    rng = random.Random(seed)
    diffs = []
    for _ in range(n_boot):
        sample = [common[rng.randrange(n)] for _ in range(n)]
        diffs.append(sum(by_item_a[i] - by_item_b[i] for i in sample) / n)
    diffs.sort()
    lo_idx = int((1 - ci) / 2 * n_boot)
    hi_idx = min(n_boot - 1, int((1 - (1 - ci) / 2) * n_boot))

    return {
        "n_items": n, "observed_diff": round(observed_diff, 3),
        "ci_low": round(diffs[lo_idx], 3), "ci_high": round(diffs[hi_idx], 3), "n_boot": n_boot,
    }


def tost_equivalence(ci_low: float | None, ci_high: float | None, epsilon: float) -> dict:
    """TOST (Lakens 2017, §4.10.1): equivalenza entro ±epsilon se l'IC è INTERAMENTE dentro [-eps, +eps]."""
    if ci_low is None or ci_high is None:
        return {"equivalent": None, "epsilon": epsilon}
    return {"equivalent": (ci_low >= -epsilon) and (ci_high <= epsilon), "epsilon": epsilon}


def epsilon_from_noise_floor(mean_avg_quality_stdev: float | None, factor: float = 2.0) -> float | None:
    """eps proposto di default = factor * sigma_agg (§4.10.1) — modificabile e registrato nei parametri della campagna."""
    if mean_avg_quality_stdev is None:
        return None
    return round(factor * mean_avg_quality_stdev, 3)
