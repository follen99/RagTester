"""
Fase 3 — confronto fra giudici (accordo, affidabilità operativa).

Rotte a livello di progetto (non di run singola), perché la domanda che ci
si pone — "questo giudice si comporta come quello?" — attraversa tutte le
run del corpus, non solo una (vedi doc/context/sperimentazione.md §7).
"""
from __future__ import annotations

import logging
import threading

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
from ..services import judge_campaign, judge_stats
from ..services.job_manager import (
    register_stop_event, unregister_stop_event, signal_stop_event,
)

logger = logging.getLogger(__name__)

bp = Blueprint("judges", __name__, url_prefix="/api/projects/<int:pid>/judges")

# Un solo stop_event per campagna attiva in questo processo — mirror del
# registro di runs.py, ma qui non serve passare per async_jobs perché lo
# stato "chi sta girando" vive già sulla riga judge_campaigns.status.
_CAMPAIGN_JOB_KEY = "jcamp_{}"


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
# Body comune: {"run_ids": [...], "judge_models": [...]?, "campaign_id": N?} —
# run_ids per lo scores-csv (per-run), judge_models opzionale per limitare le
# coppie negli altri tre (default: tutte le coppie di giudici del progetto).
#
# `campaign_id` restringe l'export alle celle di quella campagna: senza,
# l'export è project-wide e include baseline storiche, valutazioni manuali e
# campagne precedenti sulle stesse run, con la ripetizione dedotta dall'ordine
# cronologico invece che dal disegno. Per analizzare una campagna va passato
# sempre — vedi judge_agreement.list_campaign_judges.

def _campaign_id_for_project(data: dict, pid: int) -> tuple[int | None, tuple | None]:
    """Estrae e valida campaign_id dal body: deve appartenere a questo progetto."""
    raw = data.get("campaign_id")
    if raw in (None, ""):
        return None, None
    try:
        campaign_id = int(raw)
    except (TypeError, ValueError):
        return None, (jsonify({"error": "campaign_id non valido"}), 400)
    with get_db() as conn:
        row = conn.execute(
            "SELECT id FROM judge_campaigns WHERE id = ? AND project_id = ?", (campaign_id, pid)
        ).fetchone()
    if row is None:
        return None, (jsonify({"error": "Campagna non trovata in questo progetto"}), 404)
    return campaign_id, None


def _export_suffix(campaign_id: int | None, pid: int) -> str:
    return f"campaign_{campaign_id}" if campaign_id is not None else str(pid)


@bp.post("/export-scores-csv")
def export_scores_csv(pid: int):
    data = request.json or {}
    campaign_id, err = _campaign_id_for_project(data, pid)
    if err:
        return err
    run_ids = data.get("run_ids") or []
    if not run_ids:
        return jsonify({"error": "Seleziona almeno una run"}), 400

    csv_data = export_judge_scores_csv(run_ids, campaign_id)
    name = f"judge_scores_{_export_suffix(campaign_id, pid)}.csv"
    return Response(
        csv_data, mimetype="text/csv",
        headers={"Content-Disposition": f"attachment; filename={name}"},
    )


@bp.post("/export-agreement-csv")
def export_agreement_csv_route(pid: int):
    data = request.json or {}
    campaign_id, err = _campaign_id_for_project(data, pid)
    if err:
        return err
    judge_models = data.get("judge_models") or None
    csv_data = export_judge_agreement_csv(pid, judge_models, campaign_id)
    name = f"judge_agreement_{_export_suffix(campaign_id, pid)}.csv"
    return Response(
        csv_data, mimetype="text/csv",
        headers={"Content-Disposition": f"attachment; filename={name}"},
    )


@bp.post("/export-reliability-csv")
def export_reliability_csv_route(pid: int):
    campaign_id, err = _campaign_id_for_project(request.json or {}, pid)
    if err:
        return err
    csv_data = export_judge_reliability_csv(pid, campaign_id)
    name = f"judge_reliability_{_export_suffix(campaign_id, pid)}.csv"
    return Response(
        csv_data, mimetype="text/csv",
        headers={"Content-Disposition": f"attachment; filename={name}"},
    )


@bp.post("/export-stability-csv")
def export_stability_csv_route(pid: int):
    campaign_id, err = _campaign_id_for_project(request.json or {}, pid)
    if err:
        return err
    csv_data = export_judge_stability_csv(pid, campaign_id)
    name = f"judge_stability_{_export_suffix(campaign_id, pid)}.csv"
    return Response(
        csv_data, mimetype="text/csv",
        headers={"Content-Disposition": f"attachment; filename={name}"},
    )


@bp.post("/export-digest-md")
def export_digest_md_route(pid: int):
    data = request.json or {}
    campaign_id, err = _campaign_id_for_project(data, pid)
    if err:
        return err
    judge_models = data.get("judge_models") or None
    md = export_judge_digest_md(pid, judge_models, campaign_id)
    name = f"judge_digest_{_export_suffix(campaign_id, pid)}.md"
    return Response(
        md, mimetype="text/markdown",
        headers={"Content-Disposition": f"attachment; filename={name}"},
    )


# ── Campagna di meta-valutazione (Cap. 4 Parte II della tesi) ──────────────
# Reticolo giudice x generatore su un substrato congelato — vedi
# services/judge_campaign.py per il disegno completo.

def _get_settings() -> dict[str, str]:
    with get_db() as conn:
        rows = conn.execute("SELECT key, value FROM settings").fetchall()
    return {r["key"]: r["value"] for r in rows}


def _parse_judge_specs(data: dict) -> list[dict] | None:
    raw = data.get("judge_specs")
    if not isinstance(raw, list) or not raw:
        return None
    specs = []
    for s in raw:
        if not isinstance(s, dict) or not (s.get("judge_model") or "").strip():
            return None
        specs.append({
            "judge_model": s["judge_model"].strip(),
            "provider_kind": s.get("provider_kind") or "ollama",
            "provider_id": s.get("provider_id"),
        })
    return specs


@bp.post("/campaign/preflight")
def campaign_preflight(pid: int):
    data = request.json or {}
    run_ids = data.get("run_ids") or []
    judge_specs = _parse_judge_specs(data) or []
    if not run_ids:
        return jsonify({"error": "Seleziona almeno una run"}), 400
    settings = _get_settings()
    with get_db() as conn:
        result = judge_campaign.preflight(conn, pid, run_ids, judge_specs, settings=settings)
    return jsonify(result)


@bp.post("/campaign")
def create_campaign(pid: int):
    data = request.json or {}
    run_ids = data.get("run_ids") or []
    judge_specs = _parse_judge_specs(data)
    repetitions = data.get("repetitions", 1)
    name = (data.get("name") or "").strip() or "Campagna senza nome"
    if not run_ids:
        return jsonify({"error": "Seleziona almeno una run"}), 400
    if judge_specs is None:
        return jsonify({"error": "judge_specs deve contenere almeno un giudice con judge_model"}), 400
    try:
        repetitions = max(1, min(5, int(repetitions)))
    except (TypeError, ValueError):
        repetitions = 1

    settings = _get_settings()
    with get_db() as conn:
        pre = judge_campaign.preflight(conn, pid, run_ids, judge_specs, settings=settings)
        if not pre["can_start"]:
            return jsonify({"error": "Preflight fallito", "blockers": pre["blockers"]}), 400
        campaign_id = judge_campaign.create_campaign(conn, pid, name, run_ids, judge_specs, repetitions)

    return jsonify({"campaign_id": campaign_id}), 201


@bp.get("/campaign")
def list_campaigns_route(pid: int):
    with get_db() as conn:
        campaigns = judge_campaign.list_campaigns(conn, pid)
    return jsonify(campaigns)


@bp.get("/campaign/<int:campaign_id>")
def get_campaign_route(pid: int, campaign_id: int):
    with get_db() as conn:
        campaign = judge_campaign.get_campaign(conn, campaign_id)
    if campaign is None or campaign["project_id"] != pid:
        return jsonify({"error": "Campaign not found"}), 404
    return jsonify(campaign)


@bp.put("/campaign/<int:campaign_id>")
def rename_campaign_route(pid: int, campaign_id: int):
    """Body: {"name": "..."} — l'unico campo modificabile: il disegno è congelato."""
    data = request.json or {}
    with get_db() as conn:
        campaign = conn.execute(
            "SELECT id FROM judge_campaigns WHERE id = ? AND project_id = ?", (campaign_id, pid)
        ).fetchone()
        if campaign is None:
            return jsonify({"error": "Campaign not found"}), 404
        try:
            judge_campaign.rename_campaign(conn, campaign_id, data.get("name"))
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400
        return jsonify(judge_campaign.get_campaign(conn, campaign_id))


@bp.get("/campaign/<int:campaign_id>/deletion-preview")
def campaign_deletion_preview(pid: int, campaign_id: int):
    """Cosa verrebbe cancellato, prima di cancellarlo: celle, substrato, versioni e punteggi."""
    with get_db() as conn:
        campaign = conn.execute(
            "SELECT id FROM judge_campaigns WHERE id = ? AND project_id = ?", (campaign_id, pid)
        ).fetchone()
        if campaign is None:
            return jsonify({"error": "Campaign not found"}), 404
        return jsonify(judge_campaign.deletion_preview(conn, campaign_id))


@bp.delete("/campaign/<int:campaign_id>")
def delete_campaign_route(pid: int, campaign_id: int):
    """
    Query: ?purge_evaluations=1 per cancellare anche le valutazioni prodotte
    dalla campagna. Senza, restano come versioni sciolte sulle run — visibili
    negli export project-wide ma non più attribuibili a un disegno.
    """
    purge = (request.args.get("purge_evaluations") or "").lower() in ("1", "true", "yes")
    with get_db() as conn:
        campaign = conn.execute(
            "SELECT id FROM judge_campaigns WHERE id = ? AND project_id = ?", (campaign_id, pid)
        ).fetchone()
        if campaign is None:
            return jsonify({"error": "Campaign not found"}), 404
        try:
            result = judge_campaign.delete_campaign(conn, campaign_id, purge)
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 409
    return jsonify(result)


@bp.post("/campaign/<int:campaign_id>/start")
def start_campaign(pid: int, campaign_id: int):
    """Avvia (o riprende) l'esecuzione: le celle già 'done' non vengono ritoccate, quindi funziona identicamente per un primo avvio o una ripresa dopo pausa/cancel."""
    with get_db() as conn:
        campaign = conn.execute(
            "SELECT * FROM judge_campaigns WHERE id = ? AND project_id = ?", (campaign_id, pid)
        ).fetchone()
        if campaign is None:
            return jsonify({"error": "Campaign not found"}), 404
        if campaign["status"] == "running":
            return jsonify({"error": "La campagna è già in esecuzione"}), 409
        # Scritto QUI, sincrono, prima di rispondere: run_campaign() lo
        # riscrive comunque appena parte nel thread, ma se lo facesse solo
        # lì la GET immediata del frontend (subito dopo la 202) potrebbe
        # ancora leggere lo stato vecchio — la UI concludeva "non è successo
        # nulla" e non avviava il polling perché lo stato non era 'running'.
        conn.execute(
            "UPDATE judge_campaigns SET status = 'running', pause_reason = NULL WHERE id = ?",
            (campaign_id,),
        )

    settings = _get_settings()
    job_key = _CAMPAIGN_JOB_KEY.format(campaign_id)
    stop_event = threading.Event()
    register_stop_event(job_key, stop_event)

    def _run():
        try:
            stats = judge_campaign.run_campaign(campaign_id, settings, stop_event=stop_event)
            logger.info("Campagna %d: %s", campaign_id, stats)
        except Exception as exc:
            logger.error("Campagna %d fallita: %s", campaign_id, exc)
            with get_db() as conn:
                conn.execute("UPDATE judge_campaigns SET status = 'error' WHERE id = ?", (campaign_id,))
        finally:
            unregister_stop_event(job_key)

    threading.Thread(target=_run, daemon=True).start()
    return jsonify({"status": "started"}), 202


@bp.post("/campaign/<int:campaign_id>/cancel")
def cancel_campaign(pid: int, campaign_id: int):
    job_key = _CAMPAIGN_JOB_KEY.format(campaign_id)
    signal_stop_event(job_key)
    return jsonify({"status": "cancelling"})


@bp.post("/campaign/<int:campaign_id>/cells/<int:cell_id>/retry")
def retry_campaign_cell(pid: int, campaign_id: int, cell_id: int):
    """Rimette una cella 'error' in 'pending' (riprenderà dagli item già valutati, non da zero) — non riavvia da sola l'esecuzione, l'utente preme poi «Avvia»/«Riprendi»."""
    with get_db() as conn:
        campaign = conn.execute(
            "SELECT id FROM judge_campaigns WHERE id = ? AND project_id = ?", (campaign_id, pid)
        ).fetchone()
        if campaign is None:
            return jsonify({"error": "Campaign not found"}), 404
        ok = judge_campaign.requeue_cell(conn, campaign_id, cell_id)
    if not ok:
        return jsonify({"error": "Cella non trovata o non in errore"}), 400
    return jsonify({"ok": True})


@bp.post("/campaign/<int:campaign_id>/cells/<int:cell_id>/purge")
def purge_campaign_cell(pid: int, campaign_id: int, cell_id: int):
    """
    Body: {"confirm": true} — cancella le valutazioni con tutti i punteggi a
    -1 di questa cella (es. un giudice 'thinking' rimasto senza JSON prima
    del fix del client) e la riporta a 'pending' per la rivalutazione.
    Azione distruttiva su dati sperimentali: richiede una conferma esplicita
    nel corpo, non solo il click sul pulsante lato UI.
    """
    data = request.json or {}
    if data.get("confirm") is not True:
        return jsonify({"error": 'Conferma richiesta: {"confirm": true}'}), 400
    with get_db() as conn:
        campaign = conn.execute(
            "SELECT id FROM judge_campaigns WHERE id = ? AND project_id = ?", (campaign_id, pid)
        ).fetchone()
        if campaign is None:
            return jsonify({"error": "Campaign not found"}), 404
        try:
            result = judge_campaign.purge_cell_evaluations(conn, campaign_id, cell_id)
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 404
    logger.info(
        "Campagna %d, cella %d: purge (%d righe -1 cancellate)",
        campaign_id, cell_id, result.get("n_purged", 0),
    )
    return jsonify(result)


def _parse_run_ids(data: dict) -> list[int] | None:
    """`run_ids` assente/vuoto = tutte le run della campagna; una lista lo restringe."""
    raw = data.get("run_ids")
    if raw is None:
        return None
    if not isinstance(raw, list):
        raise ValueError("run_ids deve essere una lista di interi")
    out = []
    for v in raw:
        try:
            out.append(int(v))
        except (TypeError, ValueError):
            raise ValueError(f"run_id non valido: {v!r}")
    return out or None


@bp.post("/campaign/<int:campaign_id>/substrate/preview")
def campaign_substrate_preview(pid: int, campaign_id: int):
    """
    Body: {"run_ids": [...]?} — cosa verrebbe aggiunto al substrato congelato
    e quante celle verrebbero rimesse in coda. Non scrive nulla.
    """
    try:
        run_ids = _parse_run_ids(request.json or {})
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    with get_db() as conn:
        campaign = conn.execute(
            "SELECT id FROM judge_campaigns WHERE id = ? AND project_id = ?", (campaign_id, pid)
        ).fetchone()
        if campaign is None:
            return jsonify({"error": "Campaign not found"}), 404
        result = judge_campaign.substrate_preview(conn, campaign_id, run_ids)
    return jsonify(result)


@bp.post("/campaign/<int:campaign_id>/substrate/extend")
def campaign_substrate_extend(pid: int, campaign_id: int):
    """
    Body: {"run_ids": [...]?} — aggiunge al substrato gli item oggi eleggibili
    e non ancora congelati, rimettendo in coda le celle interessate su tutte
    le ripetizioni. Additivo: nessuna valutazione già acquisita viene persa.
    Non riavvia l'esecuzione: l'utente preme poi «Riprendi».
    """
    try:
        run_ids = _parse_run_ids(request.json or {})
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    with get_db() as conn:
        campaign = conn.execute(
            "SELECT id FROM judge_campaigns WHERE id = ? AND project_id = ?", (campaign_id, pid)
        ).fetchone()
        if campaign is None:
            return jsonify({"error": "Campaign not found"}), 404
        try:
            result = judge_campaign.extend_substrate(conn, campaign_id, run_ids)
        except ValueError as exc:
            # Bloccanti del preview (campagna in esecuzione, run estranea...):
            # 409, non 500 — è uno stato illecito, non un guasto.
            return jsonify({"error": str(exc)}), 409
    logger.info(
        "Campagna %d: substrato esteso (%d item, %d celle)",
        campaign_id, result.get("n_added", 0), result.get("n_cells_requeued", 0),
    )
    return jsonify(result)


@bp.get("/campaign/<int:campaign_id>/repetition-diagnostics")
def campaign_repetition_diagnostics(pid: int, campaign_id: int):
    with get_db() as conn:
        campaign = conn.execute(
            "SELECT id FROM judge_campaigns WHERE id = ? AND project_id = ?", (campaign_id, pid)
        ).fetchone()
        if campaign is None:
            return jsonify({"error": "Campaign not found"}), 404
        diagnostics = judge_campaign.repetition_diagnostics(conn, campaign_id)
    return jsonify(diagnostics)


@bp.post("/campaign/<int:campaign_id>/repetitions")
def queue_campaign_repetitions(pid: int, campaign_id: int):
    """Body: {judge_model, provider_kind, provider_id?, run_ids?} — accoda una ripetizione in più sullo stesso substrato congelato."""
    data = request.json or {}
    judge_model = (data.get("judge_model") or "").strip()
    provider_kind = (data.get("provider_kind") or "").strip()
    if not judge_model or not provider_kind:
        return jsonify({"error": "judge_model e provider_kind sono obbligatori"}), 400
    with get_db() as conn:
        campaign = conn.execute(
            "SELECT id FROM judge_campaigns WHERE id = ? AND project_id = ?", (campaign_id, pid)
        ).fetchone()
        if campaign is None:
            return jsonify({"error": "Campaign not found"}), 404
        created = judge_campaign.queue_repetitions(
            conn, campaign_id, judge_model, provider_kind,
            provider_id=data.get("provider_id"), run_ids=data.get("run_ids"),
        )
    return jsonify({"created": created})


def _parse_optional_int(data: dict, key: str) -> int | None:
    raw = data.get(key)
    if raw is None:
        return None
    try:
        return int(raw)
    except (TypeError, ValueError):
        raise ValueError(f"'{key}' deve essere un intero")


@bp.get("/campaign/<int:campaign_id>/repetition-plan")
def campaign_repetition_plan(pid: int, campaign_id: int):
    """
    Query: ?target=N — cosa align_campaign_to_repetition() FAREBBE: matrice
    ripetizioni per giudice, celle mancanti, stima di costo. Senza `target`,
    ripetizione_massima+1 se la matrice è completa, altrimenti la ripetizione
    massima esistente (recupero dei buchi). Non scrive nulla.
    """
    try:
        target = _parse_optional_int(request.args.to_dict(), "target")
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    with get_db() as conn:
        campaign = conn.execute(
            "SELECT id FROM judge_campaigns WHERE id = ? AND project_id = ?", (campaign_id, pid)
        ).fetchone()
        if campaign is None:
            return jsonify({"error": "Campaign not found"}), 404
        result = judge_campaign.repetition_plan(conn, campaign_id, target=target)
    return jsonify(result)


@bp.post("/campaign/<int:campaign_id>/repetitions/align")
def campaign_repetitions_align(pid: int, campaign_id: int):
    """
    Body: {"target": N?} — crea le celle 'pending' mancanti per portare OGNI
    coppia (giudice, run) alla ripetizione bersaglio (vedi repetition-plan per
    il default). Non avvia l'esecuzione: l'utente preme poi «Avvia»/«Riprendi»,
    quante volte serve — è così che una ripetizione lunga si spezza a blocchi.
    """
    data = request.json or {}
    try:
        target = _parse_optional_int(data, "target")
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    with get_db() as conn:
        campaign = conn.execute(
            "SELECT id FROM judge_campaigns WHERE id = ? AND project_id = ?", (campaign_id, pid)
        ).fetchone()
        if campaign is None:
            return jsonify({"error": "Campaign not found"}), 404
        try:
            result = judge_campaign.align_campaign_to_repetition(conn, campaign_id, target=target)
        except ValueError as exc:
            # Bloccanti del plan (campagna/celle in esecuzione...): 409, non 500.
            return jsonify({"error": str(exc)}), 409
    logger.info(
        "Campagna %d: allineata alla ripetizione %s (%d celle create)",
        campaign_id, result.get("target_repetition"), result.get("n_cells_to_create", 0),
    )
    return jsonify(result)


# ── Aggiunta di un giudice a campagna già congelata (§4.10.5) ──────────────

@bp.post("/campaign/<int:campaign_id>/judges/preflight")
def campaign_judges_preflight(pid: int, campaign_id: int):
    """
    Body: {"judge_specs": [...], "repetitions": N?} — sonda per davvero i
    giudici candidati (stesso probe della creazione campagna) e calcola
    l'affinità che avrebbero su ogni run già congelata. Non scrive nulla.
    """
    data = request.json or {}
    judge_specs = _parse_judge_specs(data)
    if judge_specs is None:
        return jsonify({"error": "judge_specs deve contenere almeno un giudice con judge_model"}), 400
    try:
        repetitions = _parse_optional_int(data, "repetitions")
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    settings = _get_settings()
    with get_db() as conn:
        campaign = conn.execute(
            "SELECT id FROM judge_campaigns WHERE id = ? AND project_id = ?", (campaign_id, pid)
        ).fetchone()
        if campaign is None:
            return jsonify({"error": "Campaign not found"}), 404
        result = judge_campaign.judges_preflight(
            conn, campaign_id, judge_specs, settings=settings, repetitions=repetitions,
        )
    return jsonify(result)


@bp.post("/campaign/<int:campaign_id>/judges")
def campaign_add_judges(pid: int, campaign_id: int):
    """
    Body: {"judge_specs": [...], "repetitions": N?} — aggiunge i giudici sul
    substrato già congelato (mai toccato) con celle 'pending'. `repetitions`
    di default = la ripetizione massima già completa degli altri giudici,
    così il nuovo entra allineato invece di partire indietro.
    """
    data = request.json or {}
    judge_specs = _parse_judge_specs(data)
    if judge_specs is None:
        return jsonify({"error": "judge_specs deve contenere almeno un giudice con judge_model"}), 400
    try:
        repetitions = _parse_optional_int(data, "repetitions")
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    settings = _get_settings()
    with get_db() as conn:
        campaign = conn.execute(
            "SELECT id FROM judge_campaigns WHERE id = ? AND project_id = ?", (campaign_id, pid)
        ).fetchone()
        if campaign is None:
            return jsonify({"error": "Campaign not found"}), 404
        try:
            result = judge_campaign.add_judges_to_campaign(
                conn, campaign_id, judge_specs, settings=settings, repetitions=repetitions,
            )
        except ValueError as exc:
            # Bloccanti del preflight (giudice già presente, campagna in
            # esecuzione, sonda fallita in modo fatale...): 409, non 500.
            return jsonify({"error": str(exc)}), 409
    logger.info(
        "Campagna %d: aggiunti %d giudici, %d celle create",
        campaign_id, len(result.get("judges", [])), result.get("n_cells_created", 0),
    )
    return jsonify(result), 201


# ── Priorità di esecuzione manuale ──────────────────────────────────────────

@bp.get("/campaign/<int:campaign_id>/run-priorities")
def campaign_run_priorities(pid: int, campaign_id: int):
    with get_db() as conn:
        campaign = conn.execute(
            "SELECT id FROM judge_campaigns WHERE id = ? AND project_id = ?", (campaign_id, pid)
        ).fetchone()
        if campaign is None:
            return jsonify({"error": "Campaign not found"}), 404
        result = judge_campaign.get_run_priorities(conn, campaign_id)
    return jsonify(result)


@bp.put("/campaign/<int:campaign_id>/runs/<int:run_id>/priority")
def campaign_set_run_priority(pid: int, campaign_id: int, run_id: int):
    """
    Body: {"priority": int} — valori più bassi eseguono prima. Applicabile
    anche a campagna in esecuzione: cambia solo quale cella la prossima
    selezione di run_campaign() sceglierà.
    """
    data = request.json or {}
    try:
        priority = int(data.get("priority"))
    except (TypeError, ValueError):
        return jsonify({"error": "priority deve essere un intero"}), 400
    with get_db() as conn:
        campaign = conn.execute(
            "SELECT id FROM judge_campaigns WHERE id = ? AND project_id = ?", (campaign_id, pid)
        ).fetchone()
        if campaign is None:
            return jsonify({"error": "Campaign not found"}), 404
        updated = judge_campaign.set_run_priority(conn, campaign_id, run_id, priority)
    if updated == 0:
        return jsonify({"error": "Nessuna cella trovata per questa run in questa campagna"}), 404
    logger.info("Campagna %d: priorità run %d impostata a %d (%d celle)", campaign_id, run_id, priority, updated)
    return jsonify({"ok": True, "n_cells_updated": updated})


@bp.put("/campaign/<int:campaign_id>/runs/<int:run_id>/enabled")
def campaign_set_run_enabled(pid: int, campaign_id: int, run_id: int):
    """
    Body: {"enabled": bool} — una run disattivata non viene MAI selezionata
    da run_campaign(), qualunque sia lo stato delle sue celle. Applicabile
    anche a campagna in esecuzione (vedi judge_campaign.py::set_run_enabled
    per tutte le eventualità gestite): prende effetto dalla prossima
    selezione, non tocca celle già 'running'/'done'/'error'.
    """
    data = request.json or {}
    if "enabled" not in data:
        return jsonify({"error": "enabled è obbligatorio"}), 400
    enabled = bool(data["enabled"])
    with get_db() as conn:
        campaign = conn.execute(
            "SELECT id FROM judge_campaigns WHERE id = ? AND project_id = ?", (campaign_id, pid)
        ).fetchone()
        if campaign is None:
            return jsonify({"error": "Campaign not found"}), 404
        updated = judge_campaign.set_run_enabled(conn, campaign_id, run_id, enabled)
    if updated == 0:
        return jsonify({"error": "Nessuna cella trovata per questa run in questa campagna"}), 404
    logger.info(
        "Campagna %d: run %d %s (%d celle)",
        campaign_id, run_id, "abilitata" if enabled else "disabilitata", updated,
    )
    return jsonify({"ok": True, "n_cells_updated": updated})


@bp.post("/campaign/<int:campaign_id>/judges/enabled")
def campaign_set_judge_enabled(pid: int, campaign_id: int):
    """
    Body: {"judge_model": str, "provider_kind": str, "enabled": bool} — un
    giudice disattivato non viene MAI selezionato da run_campaign() su
    NESSUNA run, qualunque sia lo stato delle sue celle. POST (non PUT su
    path) perché judge_model può contenere '/' (es.
    'tripolskypetr/gemma4-uncensored-aggressive:latest'), che romperebbe un
    segmento di URL.

    Dimensione GIUDICE, complementare a .../runs/<run_id>/enabled
    (dimensione RUN) — vedi judge_campaign.py::set_judge_enabled per tutte
    le eventualità gestite. Applicabile anche a campagna in esecuzione:
    prende effetto dalla prossima selezione.
    """
    data = request.json or {}
    judge_model = (data.get("judge_model") or "").strip()
    provider_kind = (data.get("provider_kind") or "").strip()
    if not judge_model or not provider_kind:
        return jsonify({"error": "judge_model e provider_kind sono obbligatori"}), 400
    if "enabled" not in data:
        return jsonify({"error": "enabled è obbligatorio"}), 400
    enabled = bool(data["enabled"])
    with get_db() as conn:
        campaign = conn.execute(
            "SELECT id FROM judge_campaigns WHERE id = ? AND project_id = ?", (campaign_id, pid)
        ).fetchone()
        if campaign is None:
            return jsonify({"error": "Campaign not found"}), 404
        updated = judge_campaign.set_judge_enabled(conn, campaign_id, judge_model, provider_kind, enabled)
    if updated == 0:
        return jsonify({"error": "Nessuna cella trovata per questo giudice in questa campagna"}), 404
    logger.info(
        "Campagna %d: giudice %s (%s) %s (%d celle)",
        campaign_id, judge_model, provider_kind, "abilitato" if enabled else "disabilitato", updated,
    )
    return jsonify({"ok": True, "n_cells_updated": updated})


# ── Statistica L1-L4 (Cap. 4 §4.9-4.10) ─────────────────────────────────────

@bp.get("/campaign/<int:campaign_id>/stats")
def campaign_stats(pid: int, campaign_id: int):
    """
    Query: ?metric=avg_quality&repetition=1 — modello additivo, self-
    enhancement (matrice residui completa), graduatoria grezza/corretta e
    alpha di Krippendorff, tutto sulla stessa ripetizione. Il pavimento di
    rumore (MAE_intra/eta) va calcolato a parte, per giudice, con
    /campaign/<id>/noise-floor: richiede repetition=2 esistente per ciascuno.
    """
    metric = request.args.get("metric", "avg_quality")
    try:
        repetition = int(request.args.get("repetition", 1))
    except ValueError:
        repetition = 1

    with get_db() as conn:
        campaign = conn.execute(
            "SELECT id FROM judge_campaigns WHERE id = ? AND project_id = ?", (campaign_id, pid)
        ).fetchone()
        if campaign is None:
            return jsonify({"error": "Campaign not found"}), 404

        cells = judge_stats.load_cell_means(conn, campaign_id, metric, repetition)
        model = judge_stats.additive_model(cells)
        self_enh = judge_stats.self_enhancement(cells, model)
        ranking = judge_stats.corrected_ranking(cells, model)
        alpha = judge_stats.krippendorff_alpha_for_campaign(conn, campaign_id, metric, repetition)

    return jsonify({
        "metric": metric, "repetition": repetition,
        "additive_model": model, "self_enhancement": self_enh,
        "ranking": ranking, "krippendorff_alpha": alpha,
    })


@bp.get("/campaign/<int:campaign_id>/noise-floor")
def campaign_noise_floor(pid: int, campaign_id: int):
    """Query: ?judge_model=...&metric=avg_quality — MAE fra ripetizione 1 e 2 dello stesso giudice: richiede almeno 2 ripetizioni 'done'."""
    judge_model = request.args.get("judge_model", "")
    metric = request.args.get("metric", "avg_quality")
    if not judge_model:
        return jsonify({"error": "judge_model è obbligatorio"}), 400
    with get_db() as conn:
        campaign = conn.execute(
            "SELECT id FROM judge_campaigns WHERE id = ? AND project_id = ?", (campaign_id, pid)
        ).fetchone()
        if campaign is None:
            return jsonify({"error": "Campaign not found"}), 404
        result = judge_stats.mae_intra(conn, campaign_id, judge_model, metric)
    return jsonify(result)


@bp.post("/campaign/<int:campaign_id>/bootstrap")
def campaign_bootstrap(pid: int, campaign_id: int):
    """
    Body: {judge_model, run_id_a, run_id_b, metric?, repetition?, epsilon?}
    IC bootstrap (grappoli sulla domanda) per la differenza fra due run sotto
    lo stesso giudice, più l'esito TOST se `epsilon` è dato — altrimenti va
    letto insieme a /noise-floor per fissarlo prima di interpretare l'esito
    (§4.10.1: eps ~ 2*sigma_agg del giudice di riferimento).
    """
    data = request.json or {}
    judge_model = (data.get("judge_model") or "").strip()
    run_id_a, run_id_b = data.get("run_id_a"), data.get("run_id_b")
    if not judge_model or run_id_a is None or run_id_b is None:
        return jsonify({"error": "judge_model, run_id_a e run_id_b sono obbligatori"}), 400
    metric = data.get("metric", "avg_quality")
    try:
        repetition = int(data.get("repetition", 1))
    except (TypeError, ValueError):
        repetition = 1

    with get_db() as conn:
        campaign = conn.execute(
            "SELECT id FROM judge_campaigns WHERE id = ? AND project_id = ?", (campaign_id, pid)
        ).fetchone()
        if campaign is None:
            return jsonify({"error": "Campaign not found"}), 404
        result = judge_stats.clustered_bootstrap_pair(
            conn, campaign_id, judge_model, int(run_id_a), int(run_id_b), metric=metric, repetition=repetition,
        )

    epsilon = data.get("epsilon")
    if epsilon is not None:
        result["tost"] = judge_stats.tost_equivalence(result["ci_low"], result["ci_high"], float(epsilon))
    return jsonify(result)
