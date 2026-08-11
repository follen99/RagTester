"""
Fase 3 — motore di accordo fra giudici.

Risponde alla domanda dell'utente: "un SLM locale si comporta come un LLM
grande quando è usato come giudice, o serve per forza un LLM?" (vedi
~/Documents/uni-repos/tesi-magistrale/doc/context/sperimentazione.md §7).

Deroga consapevole al §7.6 della specifica ("non calcolare le metriche di
accordo dentro il tool"): l'utente ha chiesto esplicitamente di vederle
in-app. Qui restano SOLO misure descrittive senza dipendenze esterne e con
calcolo trasparente (bias medio, MAE, % entro tolleranza, ρ di Spearman via
ranghi+Pearson, ~15 righe). α di Krippendorff e κ pesato — che richiedono
scelte metodologiche non banali (peso quadratico, binning 0-100) — restano
fuori dal tool, disponibili via export (Blocco 7) per l'analisi esterna.

Nessuna chiamata LLM qui: solo calcolo su dati già in `evaluations`.
"""
from __future__ import annotations

import sqlite3
import statistics

_METRICS = ("answer_correctness", "context_relevance", "faithfulness", "answer_relevance")
_ALL_KEYS = _METRICS + ("avg_quality",)


def _clean(v):
    """Il -1 è il sentinella 'valutazione fallita' (evaluator.py): va trattato
    come valore mancante, non come punteggio 0-100. Stesso criterio di
    exporter._clean_score."""
    if v is None or v < 0:
        return None
    return v


def _quality(row: dict, prefix: str) -> float | None:
    """Media delle metriche valide di un lato (a_ o b_) per un item — None se nessuna è valida."""
    vals = [_clean(row.get(f"{prefix}_{k}")) for k in _METRICS]
    vals = [v for v in vals if v is not None]
    return sum(vals) / len(vals) if vals else None


def _row_quality(row: dict) -> float | None:
    """Come _quality ma su una riga non prefissata (colonne dirette di `evaluations`)."""
    vals = [_clean(row.get(k)) for k in _METRICS]
    vals = [v for v in vals if v is not None]
    return sum(vals) / len(vals) if vals else None


def _pearson(xs: list[float], ys: list[float]) -> float | None:
    n = len(xs)
    if n < 2:
        return None
    mean_x = sum(xs) / n
    mean_y = sum(ys) / n
    cov = sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, ys))
    var_x = sum((x - mean_x) ** 2 for x in xs)
    var_y = sum((y - mean_y) ** 2 for y in ys)
    denom = (var_x * var_y) ** 0.5
    if denom == 0:
        return None
    return cov / denom


def _ranks(values: list[float]) -> list[float]:
    """Ranghi 1-based con rango medio sui pari merito (necessario per Spearman su scale 0-100,
    dove i pareggi sono frequenti)."""
    n = len(values)
    order = sorted(range(n), key=lambda i: values[i])
    ranks = [0.0] * n
    i = 0
    while i < n:
        j = i
        while j + 1 < n and values[order[j + 1]] == values[order[i]]:
            j += 1
        avg_rank = (i + j) / 2 + 1
        for k in range(i, j + 1):
            ranks[order[k]] = avg_rank
        i = j + 1
    return ranks


def _spearman(xs: list[float], ys: list[float]) -> float | None:
    if len(xs) < 2:
        return None
    return _pearson(_ranks(xs), _ranks(ys))


def _pair_stats(pairs: list[tuple[float, float]]) -> dict:
    """
    Statistiche descrittive su una lista di coppie (punteggio_A, punteggio_B)
    già filtrata a coppie valide (§7.5: esclusione a coppie, non a liste — un
    fallimento del giudice A su un item non deve scartare l'item anche per B,
    e questo filtro è già stato applicato da chi costruisce `pairs`).
    """
    n = len(pairs)
    if n == 0:
        return {
            "n_pairs": 0, "mean_delta": None, "mae": None, "sd_delta": None,
            "spearman_rho": None, "pct_within_10": None, "pct_within_20": None,
        }
    deltas = [b - a for a, b in pairs]
    abs_deltas = [abs(d) for d in deltas]
    mean_delta = sum(deltas) / n
    mae = sum(abs_deltas) / n
    sd_delta = (sum((d - mean_delta) ** 2 for d in deltas) / n) ** 0.5 if n > 1 else 0.0
    pct10 = sum(1 for d in abs_deltas if d <= 10) / n * 100
    pct20 = sum(1 for d in abs_deltas if d <= 20) / n * 100
    rho = _spearman([a for a, _ in pairs], [b for _, b in pairs])
    return {
        "n_pairs": n,
        "mean_delta": round(mean_delta, 3),
        "mae": round(mae, 3),
        "sd_delta": round(sd_delta, 3),
        "spearman_rho": round(rho, 4) if rho is not None else None,
        "pct_within_10": round(pct10, 1),
        "pct_within_20": round(pct20, 1),
    }


def load_paired_rows(
    conn: sqlite3.Connection, pairs: list[tuple[int, int, int]]
) -> list[dict]:
    """
    `pairs`: lista di (run_id, version_a_id, version_b_id) — una tripla per
    run in cui si vogliono confrontare due giudici. Ogni evaluation_versions
    appartiene a UNA run (schema), quindi confrontare due giudici attraverso
    più run richiede una tripla per run — è così che si risponde alla domanda
    reale dell'utente ("questo giudice si comporta come quello su TUTTE le
    run del corpus", non solo su una).

    Ritorna una riga per ogni item valutato da ENTRAMBE le versioni indicate,
    con i punteggi grezzi di entrambi i lati — l'esclusione a coppie avviene
    a valle, per metrica, non qui (un item può essere valido per
    answer_correctness ma invalido per faithfulness).
    """
    all_rows: list[dict] = []
    for run_id, version_a, version_b in pairs:
        rows = conn.execute(
            """SELECT rr.id as result_id, rr.run_id, rr.category,
                      ea.answer_correctness as a_answer_correctness,
                      eb.answer_correctness as b_answer_correctness,
                      ea.context_relevance as a_context_relevance,
                      eb.context_relevance as b_context_relevance,
                      ea.faithfulness as a_faithfulness,
                      eb.faithfulness as b_faithfulness,
                      ea.answer_relevance as a_answer_relevance,
                      eb.answer_relevance as b_answer_relevance
               FROM run_results rr
               JOIN evaluations ea ON ea.result_id = rr.id AND ea.evaluation_version_id = ?
               JOIN evaluations eb ON eb.result_id = rr.id AND eb.evaluation_version_id = ?
               WHERE rr.run_id = ?""",
            (version_a, version_b, run_id),
        ).fetchall()
        all_rows.extend(dict(r) for r in rows)
    return all_rows


def _pairs_for_metric(rows: list[dict], metric: str) -> list[tuple[float, float]]:
    out = []
    for r in rows:
        if metric == "avg_quality":
            a, b = _quality(r, "a"), _quality(r, "b")
        else:
            a, b = _clean(r.get(f"a_{metric}")), _clean(r.get(f"b_{metric}"))
        if a is not None and b is not None:
            out.append((a, b))
    return out


def compute_agreement(
    conn: sqlite3.Connection,
    pairs: list[tuple[int, int, int]],
    group_by: str | None = None,
) -> dict:
    """
    Calcola l'accordo fra due giudici sull'unione degli item delle run indicate.

    group_by: None | 'run' | 'category' — disaggregazione richiesta dal Cap. 9
    (verificare se il disaccordo si concentra su modelli deboli o su
    categorie specifiche, es. negation/astensione).

    Ritorna {"overall": {metrica: stats}, "groups": {chiave: {metrica: stats}}}.
    """
    rows = load_paired_rows(conn, pairs)
    overall = {m: _pair_stats(_pairs_for_metric(rows, m)) for m in _ALL_KEYS}

    groups: dict[str, dict] = {}
    if group_by == "run":
        for run_id in sorted({r["run_id"] for r in rows}):
            subset = [r for r in rows if r["run_id"] == run_id]
            groups[str(run_id)] = {m: _pair_stats(_pairs_for_metric(subset, m)) for m in _ALL_KEYS}
    elif group_by == "category":
        for category in sorted({r["category"] for r in rows}):
            subset = [r for r in rows if r["category"] == category]
            groups[category] = {m: _pair_stats(_pairs_for_metric(subset, m)) for m in _ALL_KEYS}

    return {"overall": overall, "groups": groups}


def top_disagreements(
    conn: sqlite3.Connection,
    pairs: list[tuple[int, int, int]],
    metric: str = "avg_quality",
    limit: int = 20,
) -> list[dict]:
    """Item con il disaccordo più marcato fra i due giudici — gli esempi qualitativi da citare."""
    rows = load_paired_rows(conn, pairs)
    scored = []
    for r in rows:
        if metric == "avg_quality":
            a, b = _quality(r, "a"), _quality(r, "b")
        else:
            a, b = _clean(r.get(f"a_{metric}")), _clean(r.get(f"b_{metric}"))
        if a is None or b is None:
            continue
        scored.append({
            "result_id": r["result_id"], "run_id": r["run_id"], "category": r["category"],
            "score_a": a, "score_b": b, "delta": round(b - a, 2), "abs_delta": round(abs(b - a), 2),
        })
    scored.sort(key=lambda x: x["abs_delta"], reverse=True)
    top = scored[:limit]

    for item in top:
        rr = conn.execute(
            "SELECT query, expected_answer, generated_answer FROM run_results WHERE id = ?",
            (item["result_id"],),
        ).fetchone()
        if rr:
            item["query"] = rr["query"]
            item["expected_answer"] = rr["expected_answer"]
            item["generated_answer"] = rr["generated_answer"]

    return top


def _build_judges(
    conn: sqlite3.Connection,
    rows: list,
    eligible_by_run: dict[int, int] | None = None,
) -> list[dict]:
    """
    Raggruppa righe (una per evaluation_versions) in identità-giudice
    (provider_kind + judge_model). Se una riga porta già `repetition` quella
    vale; altrimenti le ripetizioni vengono numerate per ordine cronologico.

    `eligible_by_run` sovrascrive il denominatore della copertura: serve alle
    campagne, dove gli item eleggibili sono quelli del substrato congelato e
    non la selezione corrente nella vista Run.
    """
    judges: dict[tuple, dict] = {}
    # Più valutazioni dello stesso giudice sulla STESSA run sono ripetizioni
    # (test-retest): numerarle è ciò che permette di misurare quanto un giudice
    # varia rivalutando gli stessi identici item — vedi compute_self_consistency.
    repetition_counter: dict[tuple, int] = {}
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
        rep_key = (row["provider_kind"], row["judge_model"], row["run_id"])
        repetition_counter[rep_key] = repetition_counter.get(rep_key, 0) + 1
        repetition = row["repetition"] if "repetition" in row.keys() else None
        judges[key]["applications"].append({
            "run_id": row["run_id"],
            "run_name": row["run_name"],
            "rag_model": row["rag_model"],
            "version_id": row["version_id"],
            "label": row["label"],
            "is_baseline": bool(row["is_baseline"]),
            "status": row["status"],
            "created_at": row["created_at"],
            "repetition": repetition if repetition is not None else repetition_counter[rep_key],
        })

    for judge in judges.values():
        judge["reliability"] = aggregate_reliability(
            conn,
            [(a["version_id"], a["run_id"]) for a in judge["applications"]],
            eligible_by_run,
        )
        judge["max_repetitions"] = max((a["repetition"] for a in judge["applications"]), default=0)
        judge["n_runs"] = len({a["run_id"] for a in judge["applications"]})

    return list(judges.values())


def list_project_judges(conn: sqlite3.Connection, project_id: int) -> list[dict]:
    """
    Identità-giudice distinte (provider_kind + judge_model) usate nel progetto,
    ciascuna con l'elenco delle run/versioni in cui è stata applicata e
    l'affidabilità operativa aggregata su tutte. Condivisa fra la rotta
    GET /judges/ e gli export (judge_export.py), per non duplicare la logica
    di raggruppamento.

    Attenzione: raccoglie TUTTE le versioni del progetto, comprese baseline
    storiche, valutazioni manuali e campagne precedenti. Per l'analisi di UNA
    campagna usare list_campaign_judges, che è l'unico scoping in cui
    `repetition` corrisponde alla ripetizione del disegno sperimentale.
    """
    rows = conn.execute(
        """SELECT ev.id as version_id, ev.run_id, ev.label, ev.judge_model,
                  ev.provider_kind, ev.judge_temperature, ev.prompt_hash,
                  ev.is_baseline, ev.status, ev.created_at,
                  r.name as run_name, r.rag_model
           FROM evaluation_versions ev
           JOIN runs r ON r.id = ev.run_id
           WHERE r.project_id = ?
           ORDER BY ev.judge_model, ev.run_id, ev.created_at, ev.id""",
        (project_id,),
    ).fetchall()
    return _build_judges(conn, rows)


def campaign_eligible_by_run(conn: sqlite3.Connection, campaign_id: int) -> dict[int, int]:
    """run_id -> numero di item del substrato CONGELATO (judge_campaign_items).

    È il denominatore corretto della copertura L1 di una campagna: quello di
    version_reliability segue la selezione corrente nella vista Run, che può
    cambiare dopo la chiusura della campagna e falsificarne i numeri a posteriori.
    """
    return {
        r["run_id"]: r["n"]
        for r in conn.execute(
            "SELECT run_id, COUNT(*) AS n FROM judge_campaign_items WHERE campaign_id = ? GROUP BY run_id",
            (campaign_id,),
        ).fetchall()
    }


def list_campaign_judges(conn: sqlite3.Connection, campaign_id: int) -> list[dict]:
    """
    Come list_project_judges ma ristretto alle celle completate di UNA campagna:
    esclude le versioni estranee al disegno (baseline storiche, valutazioni
    manuali, campagne precedenti) e usa la `repetition` vera della cella al
    posto dell'ordine cronologico delle versioni.

    Senza questo scoping l'accordo fra giudici finisce per confrontare una
    ripetizione di campagna di un giudice con una valutazione fuori campagna di
    un altro, e la stabilità test-retest conta come ripetizione una versione che
    non lo è — gonfiando σ_agg, cioè il pavimento di rumore da cui discende ε.
    """
    rows = conn.execute(
        """SELECT ev.id as version_id, c.run_id, ev.label, c.judge_model,
                  c.provider_kind, ev.judge_temperature, ev.prompt_hash,
                  ev.is_baseline, ev.status, ev.created_at,
                  r.name as run_name, r.rag_model, c.repetition
           FROM judge_campaign_cells c
           JOIN evaluation_versions ev ON ev.id = c.evaluation_version_id
           JOIN runs r ON r.id = c.run_id
           WHERE c.campaign_id = ? AND c.status = 'done'
             AND c.evaluation_version_id IS NOT NULL
           ORDER BY c.judge_model, c.run_id, c.repetition""",
        (campaign_id,),
    ).fetchall()
    return _build_judges(conn, rows, campaign_eligible_by_run(conn, campaign_id))


def list_judges(
    conn: sqlite3.Connection, project_id: int, campaign_id: int | None = None
) -> list[dict]:
    """Scoping unico per gli export: campagna se indicata, altrimenti progetto."""
    if campaign_id is not None:
        return list_campaign_judges(conn, campaign_id)
    return list_project_judges(conn, project_id)


def _first_repetition_by_run(judge: dict) -> dict[int, int]:
    """
    run_id -> version_id della PRIMA ripetizione del giudice su quella run.

    Con più ripetizioni serve una scelta deterministica, altrimenti il
    confronto fra due giudici cambierebbe a seconda di quale ripetizione
    capita: si usa sempre la prima, e la variabilità fra ripetizioni si misura
    separatamente con compute_self_consistency.
    """
    out: dict[int, int] = {}
    for a in sorted(judge["applications"], key=lambda x: x.get("repetition", 1)):
        out.setdefault(a["run_id"], a["version_id"])
    return out


def pairs_for_judge_models(
    judges: list[dict], judge_a_model: str, judge_b_model: str
) -> list[tuple[int, int, int]]:
    """
    Due giudici sono confrontabili solo run per run (ogni evaluation_versions
    appartiene a UNA run): l'unione delle run in cui ENTRAMBI sono stati
    applicati è il confronto sull'intero corpus. Stessa logica di
    judges.js::_buildPairsForJudges, lato Python per gli export.
    """
    ja = next((j for j in judges if j["judge_model"] == judge_a_model), None)
    jb = next((j for j in judges if j["judge_model"] == judge_b_model), None)
    if not ja or not jb:
        return []
    runs_a = _first_repetition_by_run(ja)
    runs_b = _first_repetition_by_run(jb)
    return [
        (run_id, version_a, runs_b[run_id])
        for run_id, version_a in sorted(runs_a.items()) if run_id in runs_b
    ]


def compute_self_consistency(
    conn: sqlite3.Connection, project_id: int, judge_model: str,
    provider_kind: str | None = None, campaign_id: int | None = None,
) -> dict:
    """
    Stabilità test-retest di UN giudice: quanto varia rivalutando gli stessi
    identici item (stessa run, stesse risposte, stesso prompt, stessa
    temperatura). È il termine di paragone che manca all'accordo fra giudici
    diversi: se il giudice A dissente da B con MAE 15 ma dissente da SÉ STESSO
    con MAE 12, quasi tutto lo scarto è rumore, non differenza di giudizio.

    Richiede almeno 2 valutazioni dello stesso giudice sulla stessa run.

    Con `campaign_id` conta come ripetizioni SOLO le celle di quella campagna:
    fuori scoping una valutazione manuale o di una campagna precedente entra
    nel calcolo come se fosse una ripetizione, e σ_agg — da cui discende ε per
    il TOST — ne risulta gonfiato.
    """
    judges = list_judges(conn, project_id, campaign_id)
    judge = next(
        (j for j in judges
         if j["judge_model"] == judge_model
         and (provider_kind is None or j["provider_kind"] == provider_kind)),
        None,
    )
    empty = {
        "judge_model": judge_model,
        "provider_kind": provider_kind,
        "n_runs_with_repetitions": 0,
        "runs": [],
        "overall": {},
    }
    if judge is None:
        return empty

    by_run: dict[int, list[dict]] = {}
    for a in judge["applications"]:
        by_run.setdefault(a["run_id"], []).append(a)
    repeated = {rid: apps for rid, apps in by_run.items() if len(apps) >= 2}
    if not repeated:
        empty["provider_kind"] = judge["provider_kind"]
        return empty

    per_run = []
    pooled_stdevs: dict[str, list[float]] = {m: [] for m in _ALL_KEYS}
    pooled_aggregate_stdevs: list[float] = []

    for run_id, apps in sorted(repeated.items()):
        ordered = sorted(apps, key=lambda x: x["repetition"])
        version_ids = [a["version_id"] for a in ordered]
        placeholders = ",".join("?" for _ in version_ids)
        rows = conn.execute(
            f"""SELECT e.result_id, e.evaluation_version_id AS vid,
                       e.answer_correctness, e.context_relevance,
                       e.faithfulness, e.answer_relevance
                FROM evaluations e
                WHERE e.evaluation_version_id IN ({placeholders})""",
            version_ids,
        ).fetchall()

        by_item: dict[int, dict[int, dict]] = {}
        for r in rows:
            by_item.setdefault(r["result_id"], {})[r["vid"]] = dict(r)

        metric_stats = {}
        for metric in _ALL_KEYS:
            stdevs: list[float] = []
            identical = 0
            for per_version in by_item.values():
                vals = []
                for vid in version_ids:
                    row = per_version.get(vid)
                    if row is None:
                        continue
                    v = _row_quality(row) if metric == "avg_quality" else _clean(row.get(metric))
                    if v is not None:
                        vals.append(v)
                # Serve almeno una coppia sullo STESSO item: un item valutato da
                # una sola ripetizione non dice nulla sulla stabilità.
                if len(vals) >= 2:
                    sd = statistics.pstdev(vals)
                    stdevs.append(sd)
                    if sd == 0:
                        identical += 1
            metric_stats[metric] = {
                "n_items": len(stdevs),
                "mean_item_stdev": round(sum(stdevs) / len(stdevs), 3) if stdevs else None,
                "max_item_stdev": round(max(stdevs), 3) if stdevs else None,
                "pct_identical": round(identical / len(stdevs) * 100, 1) if stdevs else None,
            }
            pooled_stdevs[metric].extend(stdevs)

        # Deviazione standard del punteggio AGGREGATO fra ripetizioni: è il
        # numero che finisce nelle tabelle della tesi, quindi la sua variabilità
        # dice direttamente quanto è riproducibile un risultato pubblicato.
        quality_per_repetition = []
        for vid in version_ids:
            vals = [
                _row_quality(per_version[vid])
                for per_version in by_item.values() if vid in per_version
            ]
            vals = [v for v in vals if v is not None]
            if vals:
                quality_per_repetition.append(round(sum(vals) / len(vals), 3))

        agg_stdev = (
            round(statistics.pstdev(quality_per_repetition), 3)
            if len(quality_per_repetition) >= 2 else None
        )
        if agg_stdev is not None:
            pooled_aggregate_stdevs.append(agg_stdev)

        per_run.append({
            "run_id": run_id,
            "run_name": ordered[0]["run_name"],
            "rag_model": ordered[0]["rag_model"],
            "n_repetitions": len(ordered),
            "version_ids": version_ids,
            "avg_quality_per_repetition": quality_per_repetition,
            "avg_quality_stdev": agg_stdev,
            "avg_quality_range": (
                round(max(quality_per_repetition) - min(quality_per_repetition), 3)
                if len(quality_per_repetition) >= 2 else None
            ),
            "metrics": metric_stats,
        })

    overall = {
        metric: {
            "n_items": len(vals),
            "mean_item_stdev": round(sum(vals) / len(vals), 3) if vals else None,
            "max_item_stdev": round(max(vals), 3) if vals else None,
        }
        for metric, vals in pooled_stdevs.items()
    }
    overall["aggregate"] = {
        "mean_avg_quality_stdev": (
            round(sum(pooled_aggregate_stdevs) / len(pooled_aggregate_stdevs), 3)
            if pooled_aggregate_stdevs else None
        ),
        "max_avg_quality_stdev": round(max(pooled_aggregate_stdevs), 3) if pooled_aggregate_stdevs else None,
    }

    return {
        "judge_model": judge_model,
        "provider_kind": judge["provider_kind"],
        "n_runs_with_repetitions": len(per_run),
        "runs": per_run,
        "overall": overall,
    }


def version_reliability(
    conn: sqlite3.Connection, version_id: int, n_eligible: int | None = None
) -> dict:
    """
    Affidabilità operativa di UNA evaluation_versions: un giudice che non
    produce un giudizio valido non è utilizzabile a prescindere da quanto
    concordi quando ci riesce — metà della risposta a "l'SLM può fare da
    giudice?" (l'altra metà è l'accordo, sopra).

    `n_eligible` esplicito (dal substrato congelato di una campagna) ha la
    precedenza sul conteggio live delle righe selezionate: quest'ultimo
    cambierebbe la copertura di una campagna già chiusa se qualcuno tocca le
    spunte nella vista Run.
    """
    version = conn.execute(
        "SELECT * FROM evaluation_versions WHERE id = ?", (version_id,)
    ).fetchone()
    if version is None:
        return {}

    run_id = version["run_id"]
    if n_eligible is None:
        n_eligible = conn.execute(
            "SELECT COUNT(*) FROM run_results WHERE run_id = ? AND is_selected = 1 AND status = 'success'",
            (run_id,),
        ).fetchone()[0]

    row = conn.execute(
        """SELECT COUNT(*) as n_scored,
                  SUM(CASE WHEN answer_correctness < 0 OR context_relevance < 0
                           OR faithfulness < 0 OR answer_relevance < 0 THEN 1 ELSE 0 END) as n_failed,
                  AVG(attempts) as mean_attempts
           FROM evaluations WHERE evaluation_version_id = ?""",
        (version_id,),
    ).fetchone()

    n_scored = row["n_scored"] or 0
    n_failed = row["n_failed"] or 0
    return {
        "evaluation_version_id": version_id,
        "run_id": run_id,
        "n_eligible": n_eligible,
        "n_scored": n_scored,
        "n_failed": n_failed,
        "n_second_opinions": version["n_second_opinions"] or 0,
        "mean_attempts": round(row["mean_attempts"], 2) if row["mean_attempts"] is not None else None,
        "coverage_pct": round(n_scored / n_eligible * 100, 1) if n_eligible else None,
    }


def aggregate_reliability(
    conn: sqlite3.Connection,
    versions: list[tuple[int, int]] | list[int],
    eligible_by_run: dict[int, int] | None = None,
) -> dict:
    """
    Somma l'affidabilità di un giudice su più run (più versioni della stessa
    identità). `versions` è una lista di (version_id, run_id) — o di soli
    version_id, per i chiamanti che non hanno il denominatore di campagna.
    """
    per_version = []
    for v in versions:
        version_id, run_id = v if isinstance(v, tuple) else (v, None)
        n_eligible = (eligible_by_run or {}).get(run_id) if run_id is not None else None
        per_version.append(version_reliability(conn, version_id, n_eligible))
    per_version = [v for v in per_version if v]
    if not per_version:
        return {}

    n_eligible = sum(v["n_eligible"] for v in per_version)
    n_scored = sum(v["n_scored"] for v in per_version)
    n_failed = sum(v["n_failed"] for v in per_version)
    n_second_opinions = sum(v["n_second_opinions"] for v in per_version)
    attempts_vals = [v["mean_attempts"] for v in per_version if v["mean_attempts"] is not None]

    return {
        "n_runs": len(per_version),
        "n_eligible": n_eligible,
        "n_scored": n_scored,
        "n_failed": n_failed,
        "n_second_opinions": n_second_opinions,
        "mean_attempts": round(sum(attempts_vals) / len(attempts_vals), 2) if attempts_vals else None,
        "coverage_pct": round(n_scored / n_eligible * 100, 1) if n_eligible else None,
    }
