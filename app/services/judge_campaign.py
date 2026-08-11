"""
Orchestrazione della campagna di meta-valutazione (Cap. 4 Parte II della
tesi): un reticolo completo giudice x generatore sulle risposte già
archiviate. Il substrato viene CONGELATO all'avvio (judge_campaign_items),
così il bilanciamento — tutti i giudici sugli stessi identici item — è
garantito per costruzione e non da disciplina manuale: una deselezione fatta
a campagna avviata non lo altera più.

Ogni cella (giudice x run x ripetizione) riusa evaluate_run() esistente
senza toccarne il prompt/gli invarianti — l'unica differenza è restringere
il substrato agli item congelati (parametro result_ids).
"""
from __future__ import annotations

import json
import logging
import sqlite3
from datetime import datetime

from ..database import get_db
from .evaluations import create_version, get_version, update_version_stats
from .evaluator import evaluate_run, _PROMPT_HASH as _EVAL_PROMPT_HASH
from .llm_client import get_llm_client_for_version, has_capacity_now, RateLimitTimeout
from .job_manager import (
    create_job_if_none_active, update_job_progress,
    set_job_done, set_job_error, set_job_cancelled,
)
from . import model_identity

logger = logging.getLogger(__name__)


# Mirror di routes/runs.py::_version_status_from_stats — duplicata qui (poche
# righe) per non introdurre una dipendenza incrociata fra routes/ e services/
# solo per una funzione pura.
def _version_status_from_stats(stats: dict | None, cancelled: bool) -> str:
    if cancelled:
        return "cancelled"
    stats = stats or {}
    if stats.get("evaluated", 0) == 0 and stats.get("skipped", 0) > 0:
        return "error"
    return "done"


def _version_counts(conn: sqlite3.Connection, version_id: int) -> dict:
    """
    Conteggio VERO dalla tabella `evaluations`, non il delta restituito
    dall'ultima chiamata a evaluate_run(): una cella ripresa più volte (dopo
    un cancel, un errore, una pausa per rate limit) processa a ogni chiamata
    SOLO gli item ancora privi di valutazione, quindi fidarsi del solo
    `cell_stats` di quella chiamata sottostima il totale — è il bug per cui
    una cella arrivata a 40/100 mostrava "3" dopo un'interruzione seguita da
    ripresa: 3 era quanto aveva fatto SOLO l'ultima chiamata, non il totale.
    """
    row = conn.execute(
        """SELECT COUNT(*) as n_scored,
                  SUM(CASE WHEN answer_correctness < 0 OR context_relevance < 0
                           OR faithfulness < 0 OR answer_relevance < 0 THEN 1 ELSE 0 END) as n_failed
           FROM evaluations WHERE evaluation_version_id = ?""",
        (version_id,),
    ).fetchone()
    return {"n_scored": row["n_scored"] or 0, "n_failed": row["n_failed"] or 0}


# ── Preflight ────────────────────────────────────────────────────────────

# Frammenti che identificano un errore DEFINITIVO del provider (il modello non
# esiste, le credenziali non valgono): riprovare più tardi non cambierebbe
# nulla, quindi vale come bloccante. Tutto il resto (timeout, connessione
# rifiutata, 5xx) è transitorio — un modello locale grosso può semplicemente
# metterci più del timeout del probe a caricarsi la prima volta — e diventa
# un avviso, non un blocco.
_FATAL_PROBE_HINTS = (
    "404", "not found", "401", "403", "unauthorized", "permission denied",
    "invalid api key", "api key not valid", "unexpected model name",
)


def _probe_judge(conn: sqlite3.Connection, spec: dict, settings: dict[str, str]) -> tuple[bool, str, bool]:
    """
    Interroga DAVVERO il giudice con una generate() minima, esattamente come
    farebbe una cella: è l'unico modo di sapere che quel (provider, modello)
    risponde. Ritorna (ok, errore, fatale).

    Esiste perché un nome di modello sbagliato non si vedeva prima di aver
    avviato la campagna: ogni cella di quel giudice bruciava 3 tentativi per
    item e finiva in 'error', una per una, mentre tutti gli altri giudici
    andavano a buon fine (caso reale: 'ollama/<modello>' invece di '<modello>').
    """
    version_row = {
        "judge_model": spec.get("judge_model", ""),
        "provider_kind": spec.get("provider_kind"),
        "provider_id": spec.get("provider_id"),
    }
    try:
        client = get_llm_client_for_version(conn, version_row, settings)
    except Exception as exc:
        # Configurazione inutilizzabile (modello vuoto/malformato, provider
        # openai_compatible cancellato...): fatale per definizione.
        return False, str(exc), True
    try:
        client.generate("ping", temperature=0.0, timeout=_PROBE_TIMEOUT_SEC)
        return True, "", False
    except Exception as exc:
        msg = str(exc)
        fatal = any(hint in msg.lower() for hint in _FATAL_PROBE_HINTS)
        return False, msg, fatal


_PROBE_TIMEOUT_SEC = 60


def preflight(
    conn: sqlite3.Connection, project_id: int, run_ids: list[int], judge_specs: list[dict],
    settings: dict[str, str] | None = None, probe: bool = True,
) -> dict:
    """
    Non modifica nulla: calcola cosa la campagna FAREBBE, con bloccanti (che
    impediscono l'avvio) e avvisi (che non lo impediscono). Include la
    matrice delle affinità derivate — è il punto in cui correggere
    un'euristica sbagliata con un override PRIMA che conti per davvero.

    Con `probe=True` ogni giudice viene anche interrogato per davvero (vedi
    _probe_judge): costa qualche secondo a giudice, ma è l'unica verifica che
    intercetta un (provider, modello) non funzionante PRIMA che la campagna
    parta, invece di scoprirlo cella per cella a valutazione avviata.
    """
    blockers: list[str] = []
    warnings: list[str] = []
    runs: list[dict] = []

    for run_id in run_ids:
        row = conn.execute(
            "SELECT id, name, rag_model, project_id FROM runs WHERE id = ?", (run_id,)
        ).fetchone()
        if row is None or row["project_id"] != project_id:
            blockers.append(f"Run {run_id} non trovata in questo progetto")
            continue
        n_eligible = conn.execute(
            "SELECT COUNT(*) FROM run_results WHERE run_id = ? AND is_selected = 1 AND status = 'success'",
            (run_id,),
        ).fetchone()[0]
        if n_eligible == 0:
            blockers.append(f"Run '{row['name']}' non ha item selezionati e riusciti")
        runs.append({"run_id": run_id, "name": row["name"], "rag_model": row["rag_model"], "n_eligible": n_eligible})

        baseline = conn.execute(
            "SELECT id FROM evaluation_versions WHERE run_id = ? AND is_baseline = 1", (run_id,)
        ).fetchone()
        if baseline:
            n_sentinel = conn.execute(
                """SELECT COUNT(*) FROM evaluations
                   WHERE evaluation_version_id = ?
                     AND (answer_correctness < 0 OR context_relevance < 0
                          OR faithfulness < 0 OR answer_relevance < 0)""",
                (baseline["id"],),
            ).fetchone()[0]
            if n_sentinel:
                warnings.append(f"Run '{row['name']}': {n_sentinel} valutazioni con sentinella -1 nella baseline (escluse a coppie)")

    if not judge_specs:
        blockers.append("Nessun giudice specificato")

    if probe and settings is None:
        settings = {r["key"]: r["value"] for r in conn.execute("SELECT key, value FROM settings").fetchall()}

    seen = set()
    judge_probes: list[dict] = []
    for spec in judge_specs:
        if not (spec.get("judge_model") or "").strip():
            blockers.append("Un giudice non ha un modello specificato")
            continue
        key = (spec.get("provider_kind"), spec.get("judge_model"))
        if key in seen:
            blockers.append(f"Giudice duplicato: {spec.get('judge_model')}")
        seen.add(key)

        if not probe:
            continue
        ok, error, fatal = _probe_judge(conn, spec, settings or {})
        judge_probes.append({
            "judge_model": spec["judge_model"], "provider_kind": spec.get("provider_kind"),
            "provider_id": spec.get("provider_id"), "ok": ok, "error": error, "fatal": fatal,
        })
        if ok:
            continue
        label = f"Giudice '{spec['judge_model']}' ({spec.get('provider_kind')})"
        if fatal:
            blockers.append(f"{label} non risponde: {error}")
        else:
            warnings.append(
                f"{label}: nessuna risposta entro {_PROBE_TIMEOUT_SEC}s ({error}). "
                "Può essere solo un caricamento lento del modello — se invece è irraggiungibile, "
                "tutte le sue celle finiranno in errore."
            )

    aliases = model_identity._load_aliases(conn)
    rag_models = sorted({r["rag_model"] for r in runs if r["rag_model"]})
    affinity_matrix = []
    for spec in judge_specs:
        judge_model = spec.get("judge_model", "")
        cells = [
            {"rag_model": rag_model, "affinity": model_identity.affinity(judge_model, rag_model, conn, aliases)}
            for rag_model in rag_models
        ]
        affinity_matrix.append({"judge_model": judge_model, "cells": cells})

    n_self = sum(1 for r in affinity_matrix for c in r["cells"] if c["affinity"] == "self")
    n_family = sum(1 for r in affinity_matrix for c in r["cells"] if c["affinity"] == "family")
    # L'assenza di 'self' è normale in un preflight parziale (es. un pilota con
    # un solo giudice esterno, deliberatamente diverso da ogni generatore):
    # non ha senso avvisare se NESSUNA coppia è nemmeno 'family', perché lì
    # l'eterogeneità è voluta e attesa, non un sintomo di euristica sbagliata.
    # Il segnale sospetto è la combinazione opposta: l'euristica DIMOSTRA di
    # saper riconoscere parentele (n_family>0) eppure non trova mai lo stesso
    # modello — è lì che vale la pena controllare i nomi o un override.
    if n_self == 0 and n_family > 0:
        warnings.append(
            "Nessuna cella 'self' rilevata, pur essendoci coppie 'family': se un giudice doveva "
            "coincidere con un generatore, verifica i nomi dei modelli o aggiungi un override "
            "in Impostazioni → Identità modelli."
        )

    return {
        "blockers": blockers,
        "warnings": warnings,
        "runs": runs,
        "rag_models": rag_models,
        "affinity_matrix": affinity_matrix,
        "judge_probes": judge_probes,
        "n_cells_first_repetition": len(judge_specs) * len(runs),
        "can_start": not blockers,
    }


# ── Creazione campagna (congelamento del substrato) ────────────────────────

def create_campaign(
    conn: sqlite3.Connection, project_id: int, name: str,
    run_ids: list[int], judge_specs: list[dict], repetitions: int = 1,
) -> int:
    """
    Congela il substrato e genera le celle giudice x run x ripetizione con
    l'affinità già calcolata e persistita: da qui in poi run_campaign()
    valuta SEMPRE questi identici item, qualunque cosa accada dopo alla
    selezione delle righe.
    """
    params = {"run_ids": run_ids, "judge_specs": judge_specs, "repetitions": repetitions}
    cur = conn.execute(
        """INSERT INTO judge_campaigns (project_id, name, status, params, frozen_at)
           VALUES (?, ?, 'draft', ?, strftime('%Y-%m-%dT%H:%M:%SZ','now'))""",
        (project_id, name, json.dumps(params, ensure_ascii=False)),
    )
    campaign_id = cur.lastrowid

    rag_model_by_run: dict[int, str] = {}
    for run_id in run_ids:
        row = conn.execute("SELECT rag_model FROM runs WHERE id = ?", (run_id,)).fetchone()
        rag_model_by_run[run_id] = row["rag_model"] if row else ""

        item_rows = conn.execute(
            "SELECT id FROM run_results WHERE run_id = ? AND is_selected = 1 AND status = 'success'",
            (run_id,),
        ).fetchall()
        conn.executemany(
            "INSERT OR IGNORE INTO judge_campaign_items (campaign_id, run_id, result_id) VALUES (?, ?, ?)",
            [(campaign_id, run_id, r["id"]) for r in item_rows],
        )

    aliases = model_identity._load_aliases(conn)
    for run_id in run_ids:
        rag_model = rag_model_by_run[run_id]
        for spec in judge_specs:
            aff = model_identity.affinity(spec["judge_model"], rag_model, conn, aliases)
            for rep in range(1, max(1, repetitions) + 1):
                conn.execute(
                    """INSERT OR IGNORE INTO judge_campaign_cells
                       (campaign_id, run_id, judge_model, provider_kind, provider_id, repetition, affinity, status)
                       VALUES (?, ?, ?, ?, ?, ?, ?, 'pending')""",
                    (campaign_id, run_id, spec["judge_model"], spec["provider_kind"],
                     spec.get("provider_id"), rep, aff),
                )

    return campaign_id


# ── Esecuzione ───────────────────────────────────────────────────────────

def run_campaign(campaign_id: int, settings: dict[str, str], stop_event=None) -> dict:
    """
    Processa le celle 'pending' in ordine — priorità manuale
    (set_run_priority()) poi creazione — UNA ALLA VOLTA — mai in parallelo:
    con giudici locali via Ollama la concorrenza non farebbe che accodarsi
    comunque sullo stesso motore di inferenza, e per i giudici cloud
    eviterebbe di saturare due volte più in fretta lo stesso rate limit.
    Con priorità invariata l'ordine di default è quello di creazione delle
    celle (create_campaign: per ogni run, tutti i suoi giudici) — la
    campagna esaurisce una run su tutti i giudici prima di passare alla
    successiva.

    Riprendibile per costruzione: una cella che si ferma a metà (cancel,
    errore, rate limit) mantiene il suo evaluation_version_id, e riprenderla
    riusa la STESSA versione — evaluate_run salta gli item già valutati sotto
    quella versione, quindi nessun lavoro già fatto va perso o duplicato.

    Un giudice senza budget NON blocca più l'intera campagna (agosto 2026):
    has_capacity_now() lo verifica PRIMA di impegnare una cella, e se manca
    margine le sue celle vengono escluse dalla selezione per il resto di
    questo giro (skipped_judges) — si prosegue con gli altri giudici. Solo
    se a fine giro restano celle pendenti bloccate esclusivamente da questo,
    la campagna va in pausa con un pause_reason che le elenca, invece di
    fermarsi alla prima cella rate-limited incontrata.
    """
    with get_db() as conn:
        campaign = conn.execute("SELECT * FROM judge_campaigns WHERE id = ?", (campaign_id,)).fetchone()
        if campaign is None:
            raise ValueError(f"judge_campaign {campaign_id} not found")
        project_id = campaign["project_id"]
        # Una cella rimasta 'running' non è per forza in corso: se il processo
        # è morto a metà (Ctrl-C, crash, riavvio) il thread daemon non ha mai
        # eseguito l'aggiornamento finale, e il loop qui sotto seleziona solo
        # 'pending' — quella cella verrebbe saltata in silenzio e la campagna
        # risulterebbe completa senza esserlo. Riportarla a 'pending' è
        # sicuro: evaluate_run() salta comunque gli item già valutati sotto la
        # stessa evaluation_version_id, quindi nessun lavoro va perso.
        n_orphaned = conn.execute(
            "UPDATE judge_campaign_cells SET status = 'pending' WHERE campaign_id = ? AND status = 'running'",
            (campaign_id,),
        ).rowcount
        if n_orphaned:
            logger.warning(
                "Campagna %d: %d celle 'running' orfane (processo terminato a metà) riportate a 'pending'.",
                campaign_id, n_orphaned,
            )
        conn.execute(
            "UPDATE judge_campaigns SET status = 'running', pause_reason = NULL WHERE id = ?",
            (campaign_id,),
        )

    stats = {"cells_done": 0, "cells_error": 0, "cancelled": False, "rate_limited": False}
    # (judge_model, provider_kind) senza budget in QUESTO giro: le loro celle
    # restanti vengono escluse dalla SELECT, non ritentate una per una — senza
    # questo, ogni cella dello stesso giudice sbatterebbe di nuovo contro lo
    # stesso muro prima di essere saltata a sua volta.
    skipped_judges: dict[tuple[str, str], str] = {}

    while True:
        if stop_event and stop_event.is_set():
            stats["cancelled"] = True
            break

        with get_db() as conn:
            exclude_sql = ""
            exclude_params: list = []
            for jm, pk in skipped_judges:
                exclude_sql += " AND NOT (judge_model = ? AND provider_kind = ?)"
                exclude_params.extend([jm, pk])
            cell = conn.execute(
                f"""SELECT * FROM judge_campaign_cells
                   WHERE campaign_id = ? AND status = 'pending' AND enabled = 1 AND judge_enabled = 1{exclude_sql}
                   ORDER BY priority ASC, id ASC LIMIT 1""",
                [campaign_id, *exclude_params],
            ).fetchone()
        if cell is None:
            break
        cell = dict(cell)

        # Client e verifica di CAPACITÀ prima di impegnare una versione: una
        # cella con giudice senza budget disponibile va saltata SENZA creare
        # un artefatto (evaluation_version) né aspettare il timeout bloccante
        # di generate_with_limits (fino a LLM_MAX_WAIT_SEC) — has_capacity_now
        # è una verifica istantanea, non un tentativo. `cell` ha già
        # judge_model/provider_kind/provider_id: get_llm_client_for_version
        # non ha bisogno della riga di una evaluation_version per questo.
        with get_db() as conn:
            client_error = None
            client = None
            try:
                client = get_llm_client_for_version(conn, cell, settings)
            except Exception as exc:
                client_error = str(exc)

        if client_error is not None:
            # Config del giudice inutilizzabile (provider cancellato, modello
            # non valido...): non transitorio, non ha senso ripartire da solo
            # — resta 'error' finché l'utente non corregge la configurazione
            # e non lo riaccoda esplicitamente (pulsante «Riprova» in UI).
            with get_db() as conn:
                existing_version_id = cell.get("evaluation_version_id")
                if existing_version_id is not None:
                    version_id = existing_version_id
                else:
                    label = f"Campagna #{campaign_id} — {cell['judge_model']}"
                    if cell["repetition"] > 1:
                        label += f" (rip. {cell['repetition']})"
                    version_id = create_version(
                        conn, cell["run_id"], label=label, judge_model=cell["judge_model"],
                        provider_kind=cell["provider_kind"], provider_id=cell["provider_id"],
                        judge_temperature=float(settings.get("eval_temperature", "0.2")),
                        prompt_hash=_EVAL_PROMPT_HASH,
                    )
                # Conteggio vero: se questa cella aveva già item valutati da
                # una passata precedente (config del provider rotta DOPO un
                # parziale successo), non vanno persi dal riepilogo.
                counts = _version_counts(conn, version_id)
                conn.execute(
                    "UPDATE judge_campaign_cells SET status = 'error', evaluation_version_id = ?, error = ?, n_done = ?, n_failed = ? WHERE id = ?",
                    (version_id, client_error, counts["n_scored"], counts["n_failed"], cell["id"]),
                )
                update_version_stats(conn, version_id, status="error", n_evaluated=counts["n_scored"], n_failed_judgements=counts["n_failed"])
            stats["cells_error"] += 1
            logger.error("Cella campagna %d/run %d giudice %s: %s", campaign_id, cell["run_id"], cell["judge_model"], client_error)
            continue

        if not has_capacity_now(client):
            skipped_judges[(cell["judge_model"], cell["provider_kind"])] = (
                f"Giudice '{cell['judge_model']}' senza budget disponibile ora"
            )
            stats["rate_limited"] = True
            logger.info(
                "Campagna %d: giudice %s (%s) senza budget disponibile ora, salto le sue celle per questo giro.",
                campaign_id, cell["judge_model"], cell["provider_kind"],
            )
            continue

        with get_db() as conn:
            item_rows = conn.execute(
                "SELECT result_id FROM judge_campaign_items WHERE campaign_id = ? AND run_id = ?",
                (campaign_id, cell["run_id"]),
            ).fetchall()
            result_ids = [r["result_id"] for r in item_rows]

            # Riprendere una cella già iniziata riusa la SUA evaluation_version:
            # è quello che rende reale la ripresa (§ docstring sopra). Solo una
            # cella mai toccata prima ne crea una nuova.
            existing_version_id = cell.get("evaluation_version_id")
            if existing_version_id is not None:
                version_id = existing_version_id
            else:
                label = f"Campagna #{campaign_id} — {cell['judge_model']}"
                if cell["repetition"] > 1:
                    label += f" (rip. {cell['repetition']})"
                version_id = create_version(
                    conn, cell["run_id"], label=label, judge_model=cell["judge_model"],
                    provider_kind=cell["provider_kind"], provider_id=cell["provider_id"],
                    judge_temperature=float(settings.get("eval_temperature", "0.2")),
                    prompt_hash=_EVAL_PROMPT_HASH,
                )
            conn.execute(
                "UPDATE judge_campaign_cells SET status = 'running', evaluation_version_id = ?, error = NULL WHERE id = ?",
                (version_id, cell["id"]),
            )

        # Job "cosmetico" a livello di run: registrarlo in async_jobs fa
        # comparire l'animazione di elaborazione nella vista Run — stesso
        # meccanismo di un Evaluate manuale, riusato invece di duplicato.
        # È solo best-effort: se una valutazione manuale sta già girando su
        # questa run (job_key=None), la cella procede comunque — la
        # correttezza della campagna non dipende da questa riga, solo il
        # feedback visivo nella vista Run.
        job_key = create_job_if_none_active(
            "evaluation", project_id, cell["run_id"], total=len(result_ids),
            params={
                "source": "judge_campaign", "campaign_id": campaign_id,
                "cell_id": cell["id"], "evaluator_model": cell["judge_model"],
            },
        )

        def _progress(done, total, query):
            if job_key:
                update_job_progress(job_key, done, total, query[:100] if query else "")
            return not (stop_event and stop_event.is_set())

        try:
            cell_stats = evaluate_run(
                cell["run_id"], version_id, settings,
                progress_callback=_progress, stop_event=stop_event, result_ids=result_ids,
            )
        except RateLimitTimeout as exc:
            # Budget saturo per QUESTO giudice, scoperto durante la chiamata
            # vera e propria (has_capacity_now sopra è una verifica istantanea:
            # può sempre esserci una corsa fra il controllo e il consumo
            # reale). La cella resta 'pending' e riprenderà dallo stesso
            # punto; il giudice viene escluso dal resto di QUESTO giro
            # (skipped_judges), non l'intera campagna — altre celle di altri
            # giudici proseguono normalmente.
            with get_db() as conn:
                conn.execute("UPDATE judge_campaign_cells SET status = 'pending' WHERE id = ?", (cell["id"],))
            if job_key:
                set_job_error(job_key, str(exc))
            skipped_judges[(cell["judge_model"], cell["provider_kind"])] = str(exc)
            stats["rate_limited"] = True
            logger.warning(
                "Campagna %d: giudice %s senza budget (%s) — celle rimanenti saltate per questo giro.",
                campaign_id, cell["judge_model"], exc,
            )
            continue
        except Exception as exc:
            # Errore genuino e persistente su questa cella (dopo i tentativi
            # già previsti da evaluate_run/_evaluate_single): isolato alla
            # cella, le altre proseguono. Gli item eventualmente già valutati
            # PRIMA del fallimento restano acquisiti sotto la stessa versione,
            # quindi un «Riprova» riparte da lì, non da zero.
            with get_db() as conn:
                counts = _version_counts(conn, version_id)
                conn.execute(
                    "UPDATE judge_campaign_cells SET status = 'error', error = ?, n_done = ?, n_failed = ? WHERE id = ?",
                    (str(exc), counts["n_scored"], counts["n_failed"], cell["id"]),
                )
                update_version_stats(conn, version_id, status="error", n_evaluated=counts["n_scored"], n_failed_judgements=counts["n_failed"])
            if job_key:
                set_job_error(job_key, str(exc))
            stats["cells_error"] += 1
            logger.error("Cella campagna %d/run %d giudice %s fallita: %s", campaign_id, cell["run_id"], cell["judge_model"], exc)
            continue

        cancelled = cell_stats.get("cancelled", False)
        cell_status = "pending" if cancelled else "done"  # cella interrotta: resta pending, riprenderà dalla stessa versione
        with get_db() as conn:
            # Conteggio vero (vedi _version_counts): cell_stats riflette solo
            # quanto ha fatto QUESTA chiamata a evaluate_run, non il totale
            # cumulato della cella attraverso eventuali riprese precedenti.
            counts = _version_counts(conn, version_id)
            update_version_stats(
                conn, version_id,
                status=_version_status_from_stats(cell_stats, cancelled),
                n_evaluated=counts["n_scored"],
                n_skipped=cell_stats.get("skipped", 0),
                n_failed_judgements=counts["n_failed"],
                n_second_opinions=cell_stats.get("second_opinions", 0),
            )
            conn.execute(
                """UPDATE judge_campaign_cells SET status = ?, n_done = ?, n_failed = ?,
                   completed_at = CASE WHEN ? = 'done' THEN strftime('%Y-%m-%dT%H:%M:%SZ','now') ELSE completed_at END
                   WHERE id = ?""",
                (cell_status, counts["n_scored"], counts["n_failed"], cell_status, cell["id"]),
            )
        if job_key:
            if cancelled:
                set_job_cancelled(job_key)
            else:
                set_job_done(job_key, {"run_id": cell["run_id"], "evaluation_version_id": version_id, **cell_stats})
        if cell_status == "done":
            stats["cells_done"] += 1
        if cancelled:
            stats["cancelled"] = True
            break

    with get_db() as conn:
        remaining = conn.execute(
            "SELECT COUNT(*) FROM judge_campaign_cells WHERE campaign_id = ? AND status IN ('pending', 'running')",
            (campaign_id,),
        ).fetchone()[0]
        # Celle pendenti perché la loro run è disattivata (set_run_enabled):
        # non sono "bloccate" da rate limit, sono escluse a mano — la
        # campagna resta 'paused' finché non si riattiva la run o non le si
        # ignora deliberatamente, ma il motivo va distinto da un rate limit
        # reale, altrimenti un «Riprendi» sembrerebbe dover risolvere
        # qualcosa che invece è una scelta esplicita dell'utente.
        n_disabled_pending = conn.execute(
            "SELECT COUNT(*) FROM judge_campaign_cells WHERE campaign_id = ? AND status = 'pending' AND enabled = 0",
            (campaign_id,),
        ).fetchone()[0]
        # Stesso trattamento, dimensione GIUDICE invece che RUN
        # (set_judge_enabled): una cella può comparire in entrambi i conteggi
        # se sia la sua run sia il suo giudice sono disattivati — ridondante
        # ma innocuo per un messaggio informativo, non una partizione esatta.
        n_judge_disabled_pending = conn.execute(
            "SELECT COUNT(*) FROM judge_campaign_cells WHERE campaign_id = ? AND status = 'pending' AND judge_enabled = 0",
            (campaign_id,),
        ).fetchone()[0]
        fully_done = not stats["cancelled"] and not stats["rate_limited"] and remaining == 0
        if fully_done:
            conn.execute(
                "UPDATE judge_campaigns SET status = 'done', completed_at = strftime('%Y-%m-%dT%H:%M:%SZ','now') WHERE id = ?",
                (campaign_id,),
            )
        else:
            # pause_reason elenca i giudici saltati per rate limit in questo
            # giro (skipped_judges), non solo l'ultimo incontrato: con più
            # giudici saturi contemporaneamente l'utente deve vederli tutti
            # per capire cosa aspettarsi da un «Riprendi» immediato. Un
            # cancel manuale (stats["cancelled"]) non ha un pause_reason da
            # scrivere qui: quello del giro precedente resta, lo start
            # successivo lo azzera comunque in apertura.
            if not stats["cancelled"]:
                reasons = []
                if skipped_judges:
                    reasons.append("Rate limit su " + "; ".join(
                        f"{jm} ({pk}): {msg}" for (jm, pk), msg in skipped_judges.items()
                    ))
                if n_disabled_pending:
                    reasons.append(f"{n_disabled_pending} celle in coda su run disattivate manualmente")
                if n_judge_disabled_pending:
                    reasons.append(f"{n_judge_disabled_pending} celle in coda su giudici disattivati manualmente")
                if reasons:
                    conn.execute(
                        "UPDATE judge_campaigns SET pause_reason = ? WHERE id = ?",
                        ("; ".join(reasons), campaign_id),
                    )
            conn.execute("UPDATE judge_campaigns SET status = 'paused' WHERE id = ?", (campaign_id,))
    return stats


# ── Lettura ─────────────────────────────────────────────────────────────

def list_campaigns(conn: sqlite3.Connection, project_id: int) -> list[dict]:
    rows = conn.execute(
        """SELECT id, name, status, created_at, completed_at FROM judge_campaigns
           WHERE project_id = ? ORDER BY created_at DESC""",
        (project_id,),
    ).fetchall()
    return [dict(r) for r in rows]


def get_campaign(conn: sqlite3.Connection, campaign_id: int) -> dict | None:
    row = conn.execute("SELECT * FROM judge_campaigns WHERE id = ?", (campaign_id,)).fetchone()
    if row is None:
        return None
    campaign = dict(row)
    campaign["params"] = json.loads(campaign["params"]) if campaign["params"] else {}

    cells = conn.execute(
        """SELECT c.*, r.name AS run_name, r.rag_model
           FROM judge_campaign_cells c JOIN runs r ON r.id = c.run_id
           WHERE c.campaign_id = ? ORDER BY c.id""",
        (campaign_id,),
    ).fetchall()
    cells = [dict(c) for c in cells]

    running = next((c for c in cells if c["status"] == "running"), None)
    if running and running.get("evaluation_version_id"):
        n_items = conn.execute(
            "SELECT COUNT(*) FROM judge_campaign_items WHERE campaign_id = ? AND run_id = ?",
            (campaign_id, running["run_id"]),
        ).fetchone()[0]
        n_scored = conn.execute(
            "SELECT COUNT(*) FROM evaluations WHERE evaluation_version_id = ?",
            (running["evaluation_version_id"],),
        ).fetchone()[0]
        running["n_items"] = n_items
        running["n_scored_live"] = n_scored

    campaign["cells"] = cells
    campaign["progress"] = {
        "n_cells_total": len(cells),
        "n_cells_done": sum(1 for c in cells if c["status"] == "done"),
        "n_cells_error": sum(1 for c in cells if c["status"] == "error"),
        "n_cells_pending": sum(1 for c in cells if c["status"] in ("pending", "running")),
        "running_cell_id": running["id"] if running else None,
    }
    return campaign


# ── CRUD sulla campagna ─────────────────────────────────────────────────────

def rename_campaign(conn: sqlite3.Connection, campaign_id: int, name: str) -> bool:
    """Cambia il nome, e nient'altro: il disegno (substrato, celle, giudici) è
    congelato per costruzione e non ha una forma modificabile a posteriori."""
    name = (name or "").strip()
    if not name:
        raise ValueError("Il nome non può essere vuoto")
    cur = conn.execute(
        "UPDATE judge_campaigns SET name = ? WHERE id = ?", (name[:200], campaign_id)
    )
    return cur.rowcount > 0


def deletion_preview(conn: sqlite3.Connection, campaign_id: int) -> dict:
    """
    Cosa comporta eliminare la campagna, PRIMA di eliminarla.

    Le `evaluation_versions` prodotte dalle celle non sono figlie della
    campagna: sono valutazioni delle run, e la FK è `ON DELETE SET NULL`.
    Eliminando la campagna sopravvivono, ma senza più nessuna cella che le
    attribuisca a un disegno sperimentale — cioè diventano esattamente quel
    tipo di versione che contamina gli export project-wide (vedi
    judge_agreement.list_campaign_judges). Da qui le due strade, entrambe
    esplicite: tenerle come valutazioni sciolte, o cancellarle con la campagna.
    """
    campaign = conn.execute(
        "SELECT * FROM judge_campaigns WHERE id = ?", (campaign_id,)
    ).fetchone()
    if campaign is None:
        raise ValueError("Campagna non trovata")

    cells = conn.execute(
        "SELECT status, evaluation_version_id AS vid FROM judge_campaign_cells WHERE campaign_id = ?",
        (campaign_id,),
    ).fetchall()
    version_ids = [c["vid"] for c in cells if c["vid"] is not None]

    n_evaluations = 0
    baseline_versions = []
    if version_ids:
        placeholders = ",".join("?" for _ in version_ids)
        n_evaluations = conn.execute(
            f"SELECT COUNT(*) FROM evaluations WHERE evaluation_version_id IN ({placeholders})",
            version_ids,
        ).fetchone()[0]
        baseline_versions = [
            r["id"] for r in conn.execute(
                f"SELECT id FROM evaluation_versions WHERE id IN ({placeholders}) AND is_baseline = 1",
                version_ids,
            )
        ]

    blockers = []
    if campaign["status"] == "running":
        blockers.append("La campagna è in esecuzione: interrompila prima di eliminarla.")
    if any(c["status"] == "running" for c in cells):
        blockers.append("Una cella è ancora in esecuzione: attendi o interrompi la campagna.")

    return {
        "campaign_id": campaign_id,
        "name": campaign["name"],
        "status": campaign["status"],
        "n_cells": len(cells),
        "n_items": conn.execute(
            "SELECT COUNT(*) FROM judge_campaign_items WHERE campaign_id = ?", (campaign_id,)
        ).fetchone()[0],
        "n_versions": len(version_ids),
        "n_evaluations": n_evaluations,
        # Una baseline è l'ancora dell'export legacy (exporter.export_run_json):
        # cancellarla cambierebbe l'output di una API pubblica, quindi non si fa
        # nemmeno con purge_evaluations.
        "baseline_versions": baseline_versions,
        "blockers": blockers,
    }


def delete_campaign(
    conn: sqlite3.Connection, campaign_id: int, purge_evaluations: bool = False
) -> dict:
    """
    Elimina la campagna. Celle e substrato spariscono per CASCADE.

    `purge_evaluations=True` cancella anche le `evaluation_versions` create
    dalle celle (e con esse, per CASCADE, i punteggi): è irreversibile e va
    scelto esplicitamente. Le versioni marcate `is_baseline` sono comunque
    risparmiate — sono ciò che legge l'export legacy, che deve restare
    byte-per-byte identico ai dati storici.
    """
    preview = deletion_preview(conn, campaign_id)
    if preview["blockers"]:
        raise ValueError("; ".join(preview["blockers"]))

    n_versions_deleted = 0
    if purge_evaluations:
        version_ids = [
            r["evaluation_version_id"] for r in conn.execute(
                """SELECT evaluation_version_id FROM judge_campaign_cells
                   WHERE campaign_id = ? AND evaluation_version_id IS NOT NULL""",
                (campaign_id,),
            )
        ]
        if version_ids:
            placeholders = ",".join("?" for _ in version_ids)
            n_versions_deleted = conn.execute(
                f"DELETE FROM evaluation_versions WHERE id IN ({placeholders}) AND is_baseline = 0",
                version_ids,
            ).rowcount

    conn.execute("DELETE FROM judge_campaigns WHERE id = ?", (campaign_id,))
    logger.info(
        "Campagna %d eliminata: %d celle, %d versioni cancellate (%d valutazioni coinvolte)",
        campaign_id, preview["n_cells"], n_versions_deleted, preview["n_evaluations"],
    )
    return {
        "deleted": True,
        "campaign_id": campaign_id,
        "n_cells": preview["n_cells"],
        "n_versions_deleted": n_versions_deleted,
        "n_versions_kept": preview["n_versions"] - n_versions_deleted,
    }


# ── Priorità di esecuzione manuale ──────────────────────────────────────────
# Un giudice senza budget non blocca più l'intera campagna (run_campaign salta
# le sue celle per il giro corrente), ma resta comunque utile poter dire
# esplicitamente "questa run prima delle altre" — es. per far concludere
# subito le run che servono al capitolo, lasciando per ultime quelle che si sa
# già saturare un giudice cloud lento a raffreddarsi.

def get_run_priorities(conn: sqlite3.Connection, campaign_id: int) -> list[dict]:
    """
    Priorità e inclusione correnti per ogni run della campagna — una riga per
    RUN, non per cella: sono condivise da tutte le celle della stessa run
    (set_run_priority()/set_run_enabled() qui sotto). Valori di priorità più
    bassi eseguono prima; `enabled=0` esclude la run dall'esecuzione finché
    non si riattiva.

    `enabled` è MIN(c.enabled): se anche una sola cella della run risultasse
    abilitata mentre le altre non lo sono — capita solo se nuove celle sono
    state aggiunte alla run DOPO una disattivazione (nuovo giudice, nuova
    ripetizione: nascono sempre abilitate) — la run compare come disattivata,
    la lettura più prudente quando lo stato non è uniforme.
    """
    rows = conn.execute(
        """SELECT c.run_id, r.name AS run_name, r.rag_model, MIN(c.priority) AS priority,
                  MIN(c.enabled) AS enabled, COUNT(*) AS n_cells,
                  SUM(CASE WHEN c.status = 'pending' THEN 1 ELSE 0 END) AS n_pending
           FROM judge_campaign_cells c JOIN runs r ON r.id = c.run_id
           WHERE c.campaign_id = ?
           GROUP BY c.run_id
           ORDER BY priority ASC, c.run_id ASC""",
        (campaign_id,),
    ).fetchall()
    return [dict(r) for r in rows]


def set_run_priority(conn: sqlite3.Connection, campaign_id: int, run_id: int, priority: int) -> int:
    """
    Imposta la priorità di esecuzione di TUTTE le celle di una run nella
    campagna (mai per singola cella/giudice): run_campaign() seleziona la
    prossima cella con `ORDER BY priority ASC, id ASC`, quindi un valore più
    basso qui fa eseguire quella run — su tutti i suoi giudici — prima delle
    altre. Non altera l'ordine relativo fra i giudici della STESSA run
    (resta quello di creazione).

    Applicabile in ogni momento, campagna in esecuzione compresa: cambia solo
    quale cella la PROSSIMA selezione sceglierà, non tocca celle già
    'running' o 'done' — un riordino a campagna avviata prende effetto dalla
    cella successiva, senza bisogno di fermarsi.
    """
    cur = conn.execute(
        "UPDATE judge_campaign_cells SET priority = ? WHERE campaign_id = ? AND run_id = ?",
        (priority, campaign_id, run_id),
    )
    return cur.rowcount


def set_run_enabled(conn: sqlite3.Connection, campaign_id: int, run_id: int, enabled: bool) -> int:
    """
    Include/esclude TUTTE le celle di una run (ogni suo giudice) dall'
    esecuzione — mai per singola cella, stesso trattamento di
    set_run_priority(). Una run disattivata non viene MAI selezionata da
    run_campaign() (`AND enabled = 1` nella SELECT), qualunque sia il suo
    `status`, finché non si riattiva.

    Dimensione RUN, complementare a set_judge_enabled() (dimensione
    GIUDICE): "questa run non provarla per ora" — se invece è un singolo
    giudice ad aver finito il budget e va escluso su TUTTE le run, quella è
    la funzione giusta, non questa (disattivare la run qui escluderebbe
    anche gli altri giudici su di essa, non solo quello saturo).

    Tutte le eventualità gestite per costruzione, non con codice dedicato:
    - **campagna in esecuzione**: prende effetto dalla PROSSIMA selezione,
      la SELECT di run_campaign() rilegge `enabled` a ogni giro;
    - **cella già 'running'**: non viene interrotta — non esiste un canale
      per farlo se non lo stop_event dell'intera campagna (Interrompi) — ma
      nessuna cella NUOVA di quella run verrà più avviata;
    - **celle già 'done'/'error'**: non toccate, restano quello che sono;
    - **riattivazione**: rimette la run in gioco dalla prossima selezione,
      le celle 'pending' non hanno perso nulla nel frattempo;
    - **nuove celle aggiunte dopo la disattivazione** (nuovo giudice via
      add_judges_to_campaign, nuova ripetizione via align_campaign_to_
      repetition): nascono `enabled=1` di default — vedi get_run_priorities
      per come questo si riflette in lettura.
    """
    cur = conn.execute(
        "UPDATE judge_campaign_cells SET enabled = ? WHERE campaign_id = ? AND run_id = ?",
        (1 if enabled else 0, campaign_id, run_id),
    )
    return cur.rowcount


def set_judge_enabled(
    conn: sqlite3.Connection, campaign_id: int, judge_model: str, provider_kind: str, enabled: bool,
) -> int:
    """
    Include/esclude TUTTE le celle di un giudice (su ogni run) dall'
    esecuzione — dimensione GIUDICE, complementare a set_run_enabled()
    (dimensione RUN): "questo giudice ha finito il budget, escludilo
    ovunque subito", prima ancora che il ciclo lo incontri — un intervento
    manuale e immediato, distinto dallo skip automatico per rate limit
    (has_capacity_now in run_campaign, che scatta solo quando il ciclo
    arriva davvero a una sua cella).

    Stesse eventualità di set_run_enabled(), stesso meccanismo (colonna
    booleana, riletta a ogni SELECT di run_campaign — `AND judge_enabled =
    1`): non interrompe una cella già 'running', non tocca celle
    'done'/'error', prende effetto dalla selezione successiva anche a
    campagna in esecuzione, una cella nuova (nuova run aggiunta, nuova
    ripetizione) nasce `judge_enabled=1` di default.
    """
    cur = conn.execute(
        "UPDATE judge_campaign_cells SET judge_enabled = ? WHERE campaign_id = ? AND judge_model = ? AND provider_kind = ?",
        (1 if enabled else 0, campaign_id, judge_model, provider_kind),
    )
    return cur.rowcount


# ── Diagnostica ripetizioni (L2) ────────────────────────────────────────────

def repetition_diagnostics(conn: sqlite3.Connection, campaign_id: int) -> list[dict]:
    """
    Per ogni (giudice, run) della campagna: quante ripetizioni 'done'
    esistono. Con meno di 2, la stabilità test-retest (L2) non è stimabile
    (§4.9.2) — segnalato, non colmato in automatico: l'utente decide se e
    quando avviare la ripetizione mancante con queue_repetitions().
    """
    rows = conn.execute(
        """SELECT c.judge_model, c.provider_kind, c.provider_id, c.run_id, r.name AS run_name,
                  r.rag_model, COUNT(*) AS n_done_repetitions
           FROM judge_campaign_cells c JOIN runs r ON r.id = c.run_id
           WHERE c.campaign_id = ? AND c.status = 'done'
           GROUP BY c.judge_model, c.provider_kind, c.run_id
           ORDER BY c.judge_model, r.name""",
        (campaign_id,),
    ).fetchall()
    out = []
    for row in rows:
        d = dict(row)
        d["l2_estimable"] = d["n_done_repetitions"] >= 2
        out.append(d)
    return out


def queue_repetitions(
    conn: sqlite3.Connection, campaign_id: int, judge_model: str, provider_kind: str,
    provider_id: int | None = None, run_ids: list[int] | None = None,
) -> int:
    """Accoda una ripetizione aggiuntiva per (giudice, run) sullo STESSO substrato congelato. Ritorna quante celle sono state create."""
    existing_runs = conn.execute(
        """SELECT DISTINCT run_id FROM judge_campaign_cells
           WHERE campaign_id = ? AND judge_model = ? AND provider_kind = ?""",
        (campaign_id, judge_model, provider_kind),
    ).fetchall()
    target_runs = [r["run_id"] for r in existing_runs if run_ids is None or r["run_id"] in run_ids]

    created = 0
    for run_id in target_runs:
        max_rep = conn.execute(
            """SELECT MAX(repetition) AS m FROM judge_campaign_cells
               WHERE campaign_id = ? AND run_id = ? AND judge_model = ? AND provider_kind = ?""",
            (campaign_id, run_id, judge_model, provider_kind),
        ).fetchone()["m"] or 0
        aff_row = conn.execute(
            """SELECT affinity FROM judge_campaign_cells
               WHERE campaign_id = ? AND run_id = ? AND judge_model = ? AND provider_kind = ? LIMIT 1""",
            (campaign_id, run_id, judge_model, provider_kind),
        ).fetchone()
        conn.execute(
            """INSERT INTO judge_campaign_cells
               (campaign_id, run_id, judge_model, provider_kind, provider_id, repetition, affinity, status)
               VALUES (?, ?, ?, ?, ?, ?, ?, 'pending')""",
            (campaign_id, run_id, judge_model, provider_kind, provider_id, max_rep + 1,
             aff_row["affinity"] if aff_row else "hetero"),
        )
        created += 1
    if created:
        # 'paused', non 'draft': è lo stato da cui il pulsante «Riprendi» è
        # disponibile in UI, ed è quello che run_campaign() scrive già da sé a
        # fine blocco — usare 'draft' qui lasciava la campagna in uno stato
        # che la UI non sapeva riprendere senza un giro su «Avvia».
        conn.execute(
            "UPDATE judge_campaigns SET status = 'paused', completed_at = NULL WHERE id = ? AND status IN ('done', 'error')",
            (campaign_id,),
        )
    return created


# ── Allineamento della matrice: ripetizioni e nuovi giudici ────────────────

def _campaign_pairs(conn: sqlite3.Connection, campaign_id: int) -> list[dict]:
    """
    Insieme delle coppie (giudice, run) presenti nella campagna a QUALUNQUE
    ripetizione — include un giudice aggiunto dopo la creazione, che a quel
    momento aveva 0 ripetizioni. È il "roster" su cui ragionano sia
    repetition_plan() sia judges_preflight().
    """
    rows = conn.execute(
        """SELECT judge_model, provider_kind, provider_id, run_id, MIN(affinity) AS affinity
           FROM judge_campaign_cells WHERE campaign_id = ?
           GROUP BY judge_model, provider_kind, provider_id, run_id""",
        (campaign_id,),
    ).fetchall()
    return [dict(r) for r in rows]


def _highest_complete_repetition(conn: sqlite3.Connection, campaign_id: int, pairs: list[dict] | None = None) -> int:
    """
    Ripetizione più alta in cui OGNI coppia (giudice, run) del roster ha una
    cella 'done'. 0 se nemmeno la prima ripetizione è completa (o se il
    roster è vuoto). Usata sia per decidere il bersaglio di default di
    repetition_plan() sia per il numero di ripetizioni di default di un
    giudice aggiunto in judges_preflight().
    """
    if pairs is None:
        pairs = _campaign_pairs(conn, campaign_id)
    n_pairs = len(pairs)
    if n_pairs == 0:
        return 0
    max_rep = conn.execute(
        "SELECT MAX(repetition) AS m FROM judge_campaign_cells WHERE campaign_id = ?", (campaign_id,)
    ).fetchone()["m"] or 0
    highest = 0
    for rep in range(1, max_rep + 1):
        n_done = conn.execute(
            "SELECT COUNT(*) FROM judge_campaign_cells WHERE campaign_id = ? AND repetition = ? AND status = 'done'",
            (campaign_id, rep),
        ).fetchone()[0]
        if n_done >= n_pairs:
            highest = rep
        else:
            break
    return highest


def _judge_seconds_per_item(conn: sqlite3.Connection, campaign_id: int, judge_model: str, provider_kind: str) -> float | None:
    """
    Mediana dei delta fra `evaluations.evaluated_at` consecutivi, su tutte le
    versioni di questo giudice nella campagna — non la differenza fra
    `completed_at` e `created_at` di una cella, che include le pause (notturne,
    rate-limit) e produce stime assurde (celle da giorni). Delta oltre i 600s
    sono scartati come pause, non come tempo di calcolo. None se non ci sono
    ancora abbastanza dati (giudice mai eseguito in questa campagna).
    """
    version_ids = [
        r["evaluation_version_id"] for r in conn.execute(
            """SELECT DISTINCT evaluation_version_id FROM judge_campaign_cells
               WHERE campaign_id = ? AND judge_model = ? AND provider_kind = ?
                 AND evaluation_version_id IS NOT NULL""",
            (campaign_id, judge_model, provider_kind),
        ).fetchall()
    ]
    if not version_ids:
        return None
    deltas: list[float] = []
    for vid in version_ids:
        timestamps = [
            r["evaluated_at"] for r in conn.execute(
                "SELECT evaluated_at FROM evaluations WHERE evaluation_version_id = ? ORDER BY evaluated_at",
                (vid,),
            ).fetchall()
        ]
        for a, b in zip(timestamps, timestamps[1:]):
            try:
                t0 = datetime.fromisoformat(a.replace("Z", "+00:00"))
                t1 = datetime.fromisoformat(b.replace("Z", "+00:00"))
                dt = (t1 - t0).total_seconds()
            except (TypeError, ValueError):
                continue
            if 0 < dt < 600:
                deltas.append(dt)
    if not deltas:
        return None
    deltas.sort()
    n = len(deltas)
    mid = n // 2
    return deltas[mid] if n % 2 else (deltas[mid - 1] + deltas[mid]) / 2


def repetition_plan(conn: sqlite3.Connection, campaign_id: int, target: int | None = None) -> dict:
    """
    Calcola cosa align_campaign_to_repetition() FAREBBE, senza scrivere nulla
    — stesso pattern di substrate_preview()/extend_substrate(): preview ed
    esecuzione condividono questa funzione, così non possono divergere.

    `target` di default = ripetizione_massima + 1 se OGNI coppia (giudice,
    run) è 'done' a quella ripetizione, altrimenti resta alla ripetizione
    massima esistente — modalità di RECUPERO: colma prima i buchi (celle
    mancanti, tipicamente di un giudice aggiunto dopo o rimasto indietro)
    invece di aprire un livello nuovo. È lo stesso primitivo sia per «avvia
    la ripetizione 2 di tutti» sia per «allinea il giudice appena aggiunto».
    """
    campaign = conn.execute("SELECT * FROM judge_campaigns WHERE id = ?", (campaign_id,)).fetchone()
    if campaign is None:
        raise ValueError(f"judge_campaign {campaign_id} not found")

    blockers: list[str] = []
    warnings: list[str] = []

    # Stessa guardia di substrate_preview(): allineare la matrice mentre una
    # cella è in corso cambierebbe l'insieme delle celle sotto i piedi
    # dell'esecuzione in corso.
    if campaign["status"] == "running":
        blockers.append("La campagna è in esecuzione: fermala (Interrompi) prima di allineare le ripetizioni.")
    n_running_cells = conn.execute(
        "SELECT COUNT(*) FROM judge_campaign_cells WHERE campaign_id = ? AND status = 'running'",
        (campaign_id,),
    ).fetchone()[0]
    if n_running_cells:
        blockers.append(f"{n_running_cells} celle risultano ancora 'running': attendi o interrompi la campagna.")

    pairs = _campaign_pairs(conn, campaign_id)
    if not pairs:
        blockers.append("La campagna non ha ancora celle: crea prima almeno un giudice.")
        return {
            "campaign_id": campaign_id, "campaign_status": campaign["status"],
            "max_existing_repetition": 0, "target_repetition": target or 1, "is_recovery": False,
            "judges": [], "cells_to_create": [], "n_cells_to_create": 0,
            "n_recovery_cells": 0, "n_new_level_cells": 0, "estimated_hours_total": None,
            "blockers": blockers, "warnings": warnings, "can_align": False,
        }

    max_existing_rep = conn.execute(
        "SELECT MAX(repetition) AS m FROM judge_campaign_cells WHERE campaign_id = ?", (campaign_id,)
    ).fetchone()["m"] or 0
    highest_complete = _highest_complete_repetition(conn, campaign_id, pairs)
    is_matrix_complete = max_existing_rep > 0 and highest_complete >= max_existing_rep

    if target is None:
        target = (max_existing_rep + 1) if is_matrix_complete else max(1, max_existing_rep)
    target = max(1, target)
    is_recovery = target <= max_existing_rep

    cells_to_create: list[dict] = []
    for pair in pairs:
        for rep in range(1, target + 1):
            exists = conn.execute(
                """SELECT 1 FROM judge_campaign_cells
                   WHERE campaign_id = ? AND run_id = ? AND judge_model = ? AND provider_kind = ? AND repetition = ?""",
                (campaign_id, pair["run_id"], pair["judge_model"], pair["provider_kind"], rep),
            ).fetchone()
            if not exists:
                cells_to_create.append({**pair, "repetition": rep})

    n_recovery_cells = sum(1 for c in cells_to_create if is_recovery or c["repetition"] < target)
    n_new_level_cells = len(cells_to_create) - n_recovery_cells

    # Matrice ripetizioni per giudice — quella che la UI mostra (B4): una riga
    # più corta di un giudice aggiunto dopo, o rimasto indietro, si vede a
    # colpo d'occhio invece di passare inosservata fino al capitolo scritto.
    n_items_by_run = {
        r["run_id"]: r["n"] for r in conn.execute(
            "SELECT run_id, COUNT(*) AS n FROM judge_campaign_items WHERE campaign_id = ? GROUP BY run_id",
            (campaign_id,),
        )
    }
    judges_seen = sorted({(p["judge_model"], p["provider_kind"], p["provider_id"]) for p in pairs})
    judges_out = []
    total_estimated_seconds = 0.0
    any_estimate_missing = False
    for judge_model, provider_kind, provider_id in judges_seen:
        judge_pairs = [p for p in pairs if p["judge_model"] == judge_model and p["provider_kind"] == provider_kind]
        n_runs = len(judge_pairs)
        reps_out = []
        for rep in range(1, target + 1):
            n_done = conn.execute(
                """SELECT COUNT(*) FROM judge_campaign_cells
                   WHERE campaign_id = ? AND judge_model = ? AND provider_kind = ? AND repetition = ? AND status = 'done'""",
                (campaign_id, judge_model, provider_kind, rep),
            ).fetchone()[0]
            reps_out.append({"repetition": rep, "n_done": n_done, "n_total": n_runs})
        judge_missing_items = sum(
            n_items_by_run.get(c["run_id"], 0) for c in cells_to_create
            if c["judge_model"] == judge_model and c["provider_kind"] == provider_kind
        )
        spi = _judge_seconds_per_item(conn, campaign_id, judge_model, provider_kind)
        estimated_hours = (spi * judge_missing_items / 3600) if spi is not None else None
        if judge_missing_items > 0:
            if spi is None:
                any_estimate_missing = True
            else:
                total_estimated_seconds += spi * judge_missing_items
        judges_out.append({
            "judge_model": judge_model, "provider_kind": provider_kind, "provider_id": provider_id,
            "repetitions": reps_out, "n_missing_items": judge_missing_items, "estimated_hours": estimated_hours,
        })

    if not blockers and not cells_to_create:
        warnings.append(f"Nessuna cella da creare: la matrice è già allineata alla ripetizione {target}.")
    if any_estimate_missing:
        warnings.append(
            "Stima di costo non disponibile per almeno un giudice: nessuna valutazione precedente in questa "
            "campagna da cui ricavare il tempo per item."
        )

    return {
        "campaign_id": campaign_id, "campaign_status": campaign["status"],
        "max_existing_repetition": max_existing_rep, "target_repetition": target, "is_recovery": is_recovery,
        "judges": judges_out, "cells_to_create": cells_to_create,
        "n_cells_to_create": len(cells_to_create), "n_recovery_cells": n_recovery_cells,
        "n_new_level_cells": n_new_level_cells,
        "estimated_hours_total": None if any_estimate_missing else total_estimated_seconds / 3600,
        "blockers": blockers, "warnings": warnings,
        "can_align": not blockers and len(cells_to_create) > 0,
    }


def align_campaign_to_repetition(conn: sqlite3.Connection, campaign_id: int, target: int | None = None) -> dict:
    """
    Applica repetition_plan(): crea le celle 'pending' mancanti per portare
    OGNI coppia (giudice, run) della campagna alla ripetizione bersaglio.

    Un solo primitivo copre sia «avvia la ripetizione 2 di tutti» (matrice
    completa: target = max+1, tutte le celle sono a repetition=target) sia
    «allinea un giudice aggiunto dopo, rimasto a 0/1 ripetizioni mentre gli
    altri ne hanno 2» (matrice incompleta: target = ripetizione massima
    esistente, le celle create colmano solo i buchi) — la differenza è
    interamente nel bersaglio calcolato da repetition_plan(), non nella
    scrittura.

    NON avvia l'esecuzione (come extend_substrate()): le celle vengono create
    in un istante, poi si usano «Avvia/Riprendi» e «Interrompi» già esistenti,
    quante volte si vuole — è così che una ripetizione da ~20h si spezza in
    più blocchi senza rischio, dato che la ripresa è già granulare per item
    (evaluate_run salta ciò che è già valutato sotto la stessa versione).
    """
    plan = repetition_plan(conn, campaign_id, target=target)
    if plan["blockers"]:
        raise ValueError("; ".join(plan["blockers"]))
    if not plan["cells_to_create"]:
        return {**plan, "applied": False}

    for cell in plan["cells_to_create"]:
        conn.execute(
            """INSERT OR IGNORE INTO judge_campaign_cells
               (campaign_id, run_id, judge_model, provider_kind, provider_id, repetition, affinity, status)
               VALUES (?, ?, ?, ?, ?, ?, ?, 'pending')""",
            (campaign_id, cell["run_id"], cell["judge_model"], cell["provider_kind"],
             cell.get("provider_id"), cell["repetition"], cell.get("affinity") or "hetero"),
        )

    row = conn.execute("SELECT params FROM judge_campaigns WHERE id = ?", (campaign_id,)).fetchone()
    try:
        params = json.loads(row["params"]) if row["params"] else {}
    except ValueError:
        params = {}
    if not isinstance(params, dict):
        params = {"_legacy_params": params}
    # Traccia d'audit nel dato, non nella memoria di chi ha premuto il
    # pulsante — serve alla sezione "Disegno e substrato" del cap. 8, stesso
    # ruolo di `substrate_extensions` per l'estensione del substrato.
    params.setdefault("repetitions_queued", []).append({
        "at": conn.execute("SELECT strftime('%Y-%m-%dT%H:%M:%SZ','now')").fetchone()[0],
        "target_repetition": plan["target_repetition"],
        "n_cells_created": plan["n_cells_to_create"],
        "n_recovery_cells": plan["n_recovery_cells"],
        "n_new_level_cells": plan["n_new_level_cells"],
    })
    conn.execute(
        "UPDATE judge_campaigns SET params = ? WHERE id = ?",
        (json.dumps(params, ensure_ascii=False), campaign_id),
    )
    conn.execute(
        "UPDATE judge_campaigns SET status = 'paused', completed_at = NULL WHERE id = ? AND status IN ('done', 'error')",
        (campaign_id,),
    )
    logger.info(
        "Campagna %d: allineata alla ripetizione %d — %d celle create (%d di recupero, %d di nuovo livello)",
        campaign_id, plan["target_repetition"], plan["n_cells_to_create"],
        plan["n_recovery_cells"], plan["n_new_level_cells"],
    )
    return {**plan, "applied": True}


# ── Aggiunta di un giudice a campagna già congelata ────────────────────────

def judges_preflight(
    conn: sqlite3.Connection, campaign_id: int, judge_specs: list[dict],
    settings: dict[str, str] | None = None, probe: bool = True, repetitions: int | None = None,
) -> dict:
    """
    Non scrive nulla: sonda i giudici candidati con una generate() reale
    (stesso controllo di preflight() per una campagna nuova — vedi
    _probe_judge, motivato dal caso reale 'ollama/<modello>' che ha bruciato
    7 celle prima di essere notato) e calcola l'affinità che avrebbero su
    OGNI run già congelata. Il substrato non viene toccato: un giudice
    aggiunto valuta per costruzione gli stessi item degli altri, perché le
    celle leggono `judge_campaign_items`, non lo ridefiniscono.

    `repetitions` di default = la ripetizione massima GIÀ COMPLETA degli
    altri giudici (_highest_complete_repetition), così il nuovo giudice entra
    allineato invece di partire indietro rispetto al resto della matrice.
    """
    campaign = conn.execute("SELECT * FROM judge_campaigns WHERE id = ?", (campaign_id,)).fetchone()
    if campaign is None:
        raise ValueError(f"judge_campaign {campaign_id} not found")

    blockers: list[str] = []
    warnings: list[str] = []

    if campaign["status"] == "running":
        blockers.append("La campagna è in esecuzione: fermala (Interrompi) prima di aggiungere un giudice.")
    n_running_cells = conn.execute(
        "SELECT COUNT(*) FROM judge_campaign_cells WHERE campaign_id = ? AND status = 'running'",
        (campaign_id,),
    ).fetchone()[0]
    if n_running_cells:
        blockers.append(f"{n_running_cells} celle risultano ancora 'running': attendi o interrompi la campagna.")

    campaign_runs = [
        dict(r) for r in conn.execute(
            """SELECT DISTINCT c.run_id, r.name AS run_name, r.rag_model
               FROM judge_campaign_cells c JOIN runs r ON r.id = c.run_id
               WHERE c.campaign_id = ? ORDER BY c.run_id""",
            (campaign_id,),
        )
    ]
    if not campaign_runs:
        blockers.append("La campagna non ha ancora run congelate.")

    if repetitions is None:
        repetitions = max(1, _highest_complete_repetition(conn, campaign_id))
    repetitions = max(1, repetitions)

    if not judge_specs:
        blockers.append("Nessun giudice specificato")

    if probe and settings is None:
        settings = {r["key"]: r["value"] for r in conn.execute("SELECT key, value FROM settings").fetchall()}

    existing = {
        (r["judge_model"], r["provider_kind"]) for r in conn.execute(
            "SELECT DISTINCT judge_model, provider_kind FROM judge_campaign_cells WHERE campaign_id = ?",
            (campaign_id,),
        )
    }
    aliases = model_identity._load_aliases(conn)

    judges_out: list[dict] = []
    seen_in_request = set()
    for spec in judge_specs:
        judge_model = (spec.get("judge_model") or "").strip()
        provider_kind = spec.get("provider_kind")
        if not judge_model:
            blockers.append("Un giudice non ha un modello specificato")
            continue
        key = (judge_model, provider_kind)
        if key in existing:
            blockers.append(f"Il giudice '{judge_model}' ({provider_kind}) è già presente in questa campagna")
            continue
        if key in seen_in_request:
            blockers.append(f"Giudice duplicato nella richiesta: '{judge_model}' ({provider_kind})")
            continue
        seen_in_request.add(key)

        ok, error, fatal = True, "", False
        if probe and campaign_runs:
            ok, error, fatal = _probe_judge(conn, spec, settings or {})

        affinity_cells = [
            {"run_id": run["run_id"], "run_name": run["run_name"], "rag_model": run["rag_model"],
             "affinity": model_identity.affinity(judge_model, run["rag_model"], conn, aliases)}
            for run in campaign_runs
        ]
        n_hetero = sum(1 for c in affinity_cells if c["affinity"] == "hetero")
        entry = {
            "judge_model": judge_model, "provider_kind": provider_kind, "provider_id": spec.get("provider_id"),
            "probe_ok": ok, "probe_error": error, "affinity_cells": affinity_cells,
            # Riga priva di diagonale per costruzione (§4.10.5): il valutatore
            # esterno non condivide base_id/famiglia con NESSUN generatore
            # della campagna.
            "is_external": bool(affinity_cells) and n_hetero == len(affinity_cells),
            "n_cells": len(campaign_runs) * repetitions,
        }
        judges_out.append(entry)
        if not ok:
            label = f"Giudice '{judge_model}' ({provider_kind})"
            if fatal:
                blockers.append(f"{label} non risponde: {error}")
            else:
                warnings.append(
                    f"{label}: nessuna risposta entro {_PROBE_TIMEOUT_SEC}s ({error}). "
                    "Può essere solo un caricamento lento del modello — se invece è irraggiungibile, "
                    "tutte le sue celle finiranno in errore."
                )

    return {
        "campaign_id": campaign_id, "repetitions": repetitions,
        "runs": campaign_runs, "judges": judges_out,
        "blockers": blockers, "warnings": warnings,
        "can_add": not blockers and bool(judges_out),
    }


def add_judges_to_campaign(
    conn: sqlite3.Connection, campaign_id: int, judge_specs: list[dict],
    settings: dict[str, str] | None = None, repetitions: int | None = None, probe: bool = True,
) -> dict:
    """
    Applica judges_preflight(): crea le celle 'pending' dei giudici candidati
    sul substrato GIÀ congelato (nessuna riga di `judge_campaign_items` viene
    toccata). Registrato in `judge_campaigns.params` sotto `judges_added`: un
    giudice aggiunto a campagna avviata è una deviazione dal disegno
    iniziale e va dichiarata (cap. 8 §1), non solo desumibile dai timestamp.
    """
    plan = judges_preflight(conn, campaign_id, judge_specs, settings=settings, probe=probe, repetitions=repetitions)
    if plan["blockers"]:
        raise ValueError("; ".join(plan["blockers"]))
    if not plan["judges"]:
        return {**plan, "applied": False, "n_cells_created": 0}

    n_cells_created = 0
    added_summary = []
    for judge in plan["judges"]:
        affinity_by_run = {c["run_id"]: c["affinity"] for c in judge["affinity_cells"]}
        for run in plan["runs"]:
            run_id = run["run_id"]
            aff = affinity_by_run.get(run_id, "hetero")
            for rep in range(1, plan["repetitions"] + 1):
                conn.execute(
                    """INSERT OR IGNORE INTO judge_campaign_cells
                       (campaign_id, run_id, judge_model, provider_kind, provider_id, repetition, affinity, status)
                       VALUES (?, ?, ?, ?, ?, ?, ?, 'pending')""",
                    (campaign_id, run_id, judge["judge_model"], judge["provider_kind"],
                     judge.get("provider_id"), rep, aff),
                )
                n_cells_created += 1
        added_summary.append({
            "judge_model": judge["judge_model"], "provider_kind": judge["provider_kind"],
            "n_cells": judge["n_cells"], "is_external": judge["is_external"],
        })

    row = conn.execute("SELECT params FROM judge_campaigns WHERE id = ?", (campaign_id,)).fetchone()
    try:
        params = json.loads(row["params"]) if row["params"] else {}
    except ValueError:
        params = {}
    if not isinstance(params, dict):
        params = {"_legacy_params": params}
    params.setdefault("judges_added", []).append({
        "at": conn.execute("SELECT strftime('%Y-%m-%dT%H:%M:%SZ','now')").fetchone()[0],
        "judges": added_summary, "repetitions": plan["repetitions"],
    })
    existing_specs = params.get("judge_specs")
    if isinstance(existing_specs, list):
        for judge in plan["judges"]:
            existing_specs.append({
                "judge_model": judge["judge_model"], "provider_kind": judge["provider_kind"],
                "provider_id": judge.get("provider_id"),
            })
    conn.execute(
        "UPDATE judge_campaigns SET params = ? WHERE id = ?",
        (json.dumps(params, ensure_ascii=False), campaign_id),
    )
    conn.execute(
        "UPDATE judge_campaigns SET status = 'paused', completed_at = NULL WHERE id = ? AND status IN ('done', 'error')",
        (campaign_id,),
    )
    logger.info(
        "Campagna %d: aggiunti %d giudici (%s), %d celle create",
        campaign_id, len(plan["judges"]), [j["judge_model"] for j in plan["judges"]], n_cells_created,
    )
    return {**plan, "applied": True, "n_cells_created": n_cells_created}


# ── Estensione del substrato congelato ──────────────────────────────────────

def _substrate_rows(conn: sqlite3.Connection, campaign_id: int, run_id: int) -> dict:
    """
    Confronto fra la fotografia congelata di una run e ciò che oggi sarebbe
    eleggibile. Solo lettura: `to_add` sono gli item eleggibili ORA e non
    ancora congelati, `stale` quelli congelati che oggi non lo sarebbero più
    (deselezionati, o non più 'success').

    `stale` esiste per essere RIPORTATO, mai rimosso: toglierli restringerebbe
    a posteriori un substrato su cui esistono già valutazioni, cioè
    esattamente ciò che il congelamento serve a impedire.
    """
    frozen = {
        r["result_id"] for r in conn.execute(
            "SELECT result_id FROM judge_campaign_items WHERE campaign_id = ? AND run_id = ?",
            (campaign_id, run_id),
        )
    }
    eligible = {
        r["id"] for r in conn.execute(
            "SELECT id FROM run_results WHERE run_id = ? AND is_selected = 1 AND status = 'success'",
            (run_id,),
        )
    }
    return {"frozen": frozen, "eligible": eligible,
            "to_add": sorted(eligible - frozen), "stale": sorted(frozen - eligible)}


def substrate_preview(
    conn: sqlite3.Connection, campaign_id: int, run_ids: list[int] | None = None,
) -> dict:
    """
    Calcola cosa farebbe extend_substrate() senza scrivere nulla: quanti item
    verrebbero aggiunti per run, quante celle verrebbero rimesse in coda (su
    TUTTE le ripetizioni) e cosa lo impedisce.

    Il preview e l'esecuzione condividono questa funzione, così non possono
    divergere: extend_substrate() la richiama e si rifiuta di procedere se
    trova bloccanti.
    """
    campaign = conn.execute("SELECT * FROM judge_campaigns WHERE id = ?", (campaign_id,)).fetchone()
    if campaign is None:
        raise ValueError(f"judge_campaign {campaign_id} not found")

    campaign_runs = [
        r["run_id"] for r in conn.execute(
            "SELECT DISTINCT run_id FROM judge_campaign_cells WHERE campaign_id = ? ORDER BY run_id",
            (campaign_id,),
        )
    ]
    blockers: list[str] = []
    warnings: list[str] = []

    # Estendere il substrato mentre la campagna gira significherebbe cambiare
    # l'insieme degli item sotto i piedi di una cella già in esecuzione: la
    # cella in corso userebbe la lista vecchia, quelle successive la nuova, e
    # il reticolo risulterebbe sbilanciato in modo non tracciabile.
    if campaign["status"] == "running":
        blockers.append("La campagna è in esecuzione: fermala (Interrompi) prima di estendere il substrato.")
    n_running_cells = conn.execute(
        "SELECT COUNT(*) FROM judge_campaign_cells WHERE campaign_id = ? AND status = 'running'",
        (campaign_id,),
    ).fetchone()[0]
    if n_running_cells:
        blockers.append(f"{n_running_cells} celle risultano ancora 'running': attendi o interrompi la campagna.")

    targets = campaign_runs if run_ids is None else list(dict.fromkeys(run_ids))
    for run_id in targets:
        if run_id not in campaign_runs:
            blockers.append(f"La run {run_id} non fa parte di questa campagna")
    targets = [r for r in targets if r in campaign_runs]

    runs_out: list[dict] = []
    n_add_total = 0
    n_cells_total = 0
    for run_id in targets:
        row = conn.execute("SELECT name, rag_model FROM runs WHERE id = ?", (run_id,)).fetchone()
        diff = _substrate_rows(conn, campaign_id, run_id)
        n_to_add = len(diff["to_add"])

        # Ogni ripetizione è una misura a sé e deve insistere sullo STESSO
        # substrato: un item aggiunto va somministrato anche alle ripetizioni
        # già concluse, altrimenti L2 confronterebbe insiemi diversi.
        rep_rows = conn.execute(
            """SELECT repetition, status, COUNT(*) AS n
               FROM judge_campaign_cells WHERE campaign_id = ? AND run_id = ?
               GROUP BY repetition, status ORDER BY repetition""",
            (campaign_id, run_id),
        ).fetchall()
        repetitions: dict[int, dict] = {}
        for rr in rep_rows:
            slot = repetitions.setdefault(rr["repetition"], {"repetition": rr["repetition"], "n_cells": 0, "n_to_requeue": 0})
            slot["n_cells"] += rr["n"]
            if rr["status"] in ("done", "error"):
                slot["n_to_requeue"] += rr["n"]
        n_requeue = sum(s["n_to_requeue"] for s in repetitions.values()) if n_to_add else 0

        if diff["stale"]:
            warnings.append(
                f"Run '{row['name'] if row else run_id}': {len(diff['stale'])} item congelati oggi non sarebbero "
                "più eleggibili (deselezionati o non più 'success'). Restano nel substrato: rimuoverli "
                "invaliderebbe le valutazioni già acquisite."
            )
        n_error = conn.execute(
            "SELECT COUNT(*) FROM judge_campaign_cells WHERE campaign_id = ? AND run_id = ? AND status = 'error'",
            (campaign_id, run_id),
        ).fetchone()[0]
        if n_to_add and n_error:
            warnings.append(
                f"Run '{row['name'] if row else run_id}': {n_error} celle in errore verranno rimesse in coda "
                "insieme alle altre — se la causa dell'errore persiste torneranno in errore."
            )

        runs_out.append({
            "run_id": run_id, "run_name": row["name"] if row else str(run_id),
            "rag_model": row["rag_model"] if row else "",
            "n_frozen": len(diff["frozen"]), "n_eligible_now": len(diff["eligible"]),
            "n_to_add": n_to_add, "n_stale": len(diff["stale"]),
            "n_cells_to_requeue": n_requeue,
            "repetitions": sorted(repetitions.values(), key=lambda s: s["repetition"]),
        })
        n_add_total += n_to_add
        n_cells_total += n_requeue

    # Il bilanciamento è per colonna (tutti i giudici sugli stessi item di una
    # run), quindi conteggi diversi fra run non sono un errore; ma se il motivo
    # dell'estensione è proprio pareggiarli, vale la pena dirlo.
    if n_add_total:
        sizes = {}
        for run_id in campaign_runs:
            n_after = conn.execute(
                "SELECT COUNT(*) FROM judge_campaign_items WHERE campaign_id = ? AND run_id = ?",
                (campaign_id, run_id),
            ).fetchone()[0]
            added = next((r["n_to_add"] for r in runs_out if r["run_id"] == run_id), 0)
            sizes[run_id] = n_after + added
        if len(set(sizes.values())) > 1:
            warnings.append(
                "Dopo l'estensione le run avranno ancora numerosità diverse ("
                + ", ".join(f"run {k}: {v}" for k, v in sizes.items())
                + "): dichiarala accanto alle statistiche che le confrontano."
            )

    if not blockers and n_add_total == 0:
        warnings.append("Nessun item da aggiungere: il substrato è già allineato alla selezione corrente.")

    return {
        "campaign_id": campaign_id, "campaign_status": campaign["status"],
        "runs": runs_out, "n_to_add_total": n_add_total, "n_cells_to_requeue": n_cells_total,
        "blockers": blockers, "warnings": warnings,
        "can_extend": not blockers and n_add_total > 0,
    }


def extend_substrate(
    conn: sqlite3.Connection, campaign_id: int, run_ids: list[int] | None = None,
) -> dict:
    """
    Aggiunge al substrato congelato gli item oggi eleggibili e non ancora
    presenti, e rimette in coda le celle interessate — su TUTTE le ripetizioni.

    È additivo per costruzione: nessun item viene mai tolto e nessuna
    valutazione già acquisita viene persa. Le celle rimesse in coda
    mantengono la loro `evaluation_version_id`, quindi evaluate_run() elabora
    SOLO gli item ancora privi di valutazione sotto quella versione: il costo
    è quello dei soli item nuovi.

    L'operazione viene registrata in `judge_campaigns.params` (chiave
    `substrate_extensions`): un substrato modificato dopo l'avvio va
    dichiarato in sede di rendicontazione, e la traccia deve stare nel dato,
    non nella memoria di chi ha premuto il pulsante.
    """
    preview = substrate_preview(conn, campaign_id, run_ids)
    if preview["blockers"]:
        raise ValueError("; ".join(preview["blockers"]))
    if preview["n_to_add_total"] == 0:
        return {**preview, "applied": False, "n_added": 0, "n_cells_requeued": 0}

    n_added = 0
    n_cells_requeued = 0
    touched: list[dict] = []
    for run in preview["runs"]:
        run_id = run["run_id"]
        diff = _substrate_rows(conn, campaign_id, run_id)
        if not diff["to_add"]:
            continue
        conn.executemany(
            "INSERT OR IGNORE INTO judge_campaign_items (campaign_id, run_id, result_id) VALUES (?, ?, ?)",
            [(campaign_id, run_id, rid) for rid in diff["to_add"]],
        )
        n_added += len(diff["to_add"])

        # Nessun filtro sulla ripetizione: una cella conclusa di QUALSIASI
        # ripetizione ha valutato il vecchio insieme e va riaperta sul nuovo.
        cells = conn.execute(
            """SELECT id, evaluation_version_id FROM judge_campaign_cells
               WHERE campaign_id = ? AND run_id = ? AND status IN ('done', 'error')""",
            (campaign_id, run_id),
        ).fetchall()
        for cell in cells:
            conn.execute(
                """UPDATE judge_campaign_cells
                   SET status = 'pending', error = NULL, completed_at = NULL WHERE id = ?""",
                (cell["id"],),
            )
        n_cells_requeued += len(cells)

        # Ogni cella ora pendente di questa run — comprese quelle che lo erano
        # già — deve avere una versione che si legge come pendente: una
        # 'done'/'error'/'cancelled' su un substrato che non è più quello
        # farebbe leggere come conclusa una misura che non lo è.
        conn.execute(
            """UPDATE evaluation_versions SET status = 'pending', completed_at = NULL
               WHERE id IN (SELECT evaluation_version_id FROM judge_campaign_cells
                            WHERE campaign_id = ? AND run_id = ? AND status = 'pending'
                              AND evaluation_version_id IS NOT NULL)""",
            (campaign_id, run_id),
        )
        touched.append({"run_id": run_id, "n_added": len(diff["to_add"]), "n_cells_requeued": len(cells)})

    row = conn.execute("SELECT params, status FROM judge_campaigns WHERE id = ?", (campaign_id,)).fetchone()
    try:
        params = json.loads(row["params"]) if row["params"] else {}
    except ValueError:
        params = {}
    if not isinstance(params, dict):
        params = {"_legacy_params": params}
    params.setdefault("substrate_extensions", []).append({
        "at": conn.execute("SELECT strftime('%Y-%m-%dT%H:%M:%SZ','now')").fetchone()[0],
        "runs": touched, "n_added": n_added, "n_cells_requeued": n_cells_requeued,
    })
    conn.execute(
        "UPDATE judge_campaigns SET params = ? WHERE id = ?",
        (json.dumps(params, ensure_ascii=False), campaign_id),
    )
    # Una campagna 'done' con celle di nuovo pendenti non è più conclusa:
    # 'paused' è lo stato da cui il pulsante «Riprendi» è disponibile.
    conn.execute(
        """UPDATE judge_campaigns SET status = 'paused', completed_at = NULL
           WHERE id = ? AND status IN ('done', 'error')""",
        (campaign_id,),
    )

    logger.info(
        "Campagna %d: substrato esteso di %d item, %d celle rimesse in coda (%s)",
        campaign_id, n_added, n_cells_requeued, touched,
    )
    return {**preview, "applied": True, "n_added": n_added,
            "n_cells_requeued": n_cells_requeued, "touched_runs": touched}


def requeue_cell(conn: sqlite3.Connection, campaign_id: int, cell_id: int) -> bool:
    """
    Rimette in 'pending' una cella 'error', per un retry esplicito
    dall'utente (es. dopo aver corretto la configurazione del provider).
    Non tocca evaluation_version_id: se la cella aveva già alcuni item
    valutati prima di fallire, run_campaign() li ritrova e riparte da lì,
    non da zero — stessa logica della ripresa dopo un'interruzione.
    """
    cur = conn.execute(
        """UPDATE judge_campaign_cells SET status = 'pending', error = NULL
           WHERE id = ? AND campaign_id = ? AND status = 'error'""",
        (cell_id, campaign_id),
    )
    return cur.rowcount > 0


# ── Ripulitura delle celle fallite (φ = 100%) ──────────────────────────────

def purge_cell_evaluations(conn: sqlite3.Connection, campaign_id: int, cell_id: int) -> dict:
    """
    Cancella dalla versione di una cella le sole righe con TUTTI e quattro i
    punteggi a -1 (⊥, "nessun giudizio" — mai un giudizio legittimo, §4.8) e
    riporta la cella a 'pending' per la rivalutazione.

    Serve dopo il fix del client sui giudici 'thinking' (_coalesce_reasoning
    in llm_client.py): senza cancellare queste righe, evaluate_run() le
    tratterebbe come "già valutate" sotto quella versione e le salterebbe,
    riproducendo lo stesso fallimento invece di correggerlo — è il caso reale
    di qwen3.5:4b-q4_K_M e qwen3.5:0.8b-q8_0, 100/100 item a -1 su ogni run.

    Non tocca alcun punteggio valido, nemmeno gli 0 legittimi: un 0 ha almeno
    un campo diverso da -1 (o è stato assegnato dal giudice come giudizio
    vero e proprio), quindi non soddisfa il WHERE.
    """
    cell = conn.execute(
        "SELECT * FROM judge_campaign_cells WHERE id = ? AND campaign_id = ?",
        (cell_id, campaign_id),
    ).fetchone()
    if cell is None:
        raise ValueError("Cella non trovata in questa campagna")
    version_id = cell["evaluation_version_id"]
    if version_id is None:
        return {"cell_id": cell_id, "n_purged": 0, "applied": False}

    n_purged = conn.execute(
        """DELETE FROM evaluations
           WHERE evaluation_version_id = ?
             AND answer_correctness = -1 AND context_relevance = -1
             AND faithfulness = -1 AND answer_relevance = -1""",
        (version_id,),
    ).rowcount

    if n_purged == 0:
        return {"cell_id": cell_id, "n_purged": 0, "applied": False}

    # Conteggio VERO dopo la cancellazione (vedi _version_counts), non 0
    # cablato: se restassero righe valide sotto la stessa versione (caso non
    # osservato ma non escluso in astratto), il riepilogo continua a
    # rifletterle invece di azzerarle per errore.
    counts = _version_counts(conn, version_id)
    conn.execute(
        """UPDATE judge_campaign_cells
           SET status = 'pending', error = NULL, n_done = ?, n_failed = ?, completed_at = NULL
           WHERE id = ?""",
        (counts["n_scored"], counts["n_failed"], cell_id),
    )
    conn.execute(
        "UPDATE evaluation_versions SET status = 'pending', completed_at = NULL WHERE id = ?",
        (version_id,),
    )
    # Stesso trattamento di extend_substrate()/align_campaign_to_repetition():
    # una campagna 'done'/'error' con una cella di nuovo pendente non è più
    # conclusa.
    conn.execute(
        "UPDATE judge_campaigns SET status = 'paused', completed_at = NULL WHERE id = ? AND status IN ('done', 'error')",
        (campaign_id,),
    )
    logger.info(
        "Campagna %d, cella %d (giudice %s): %d valutazioni -1 cancellate, cella riportata a pending",
        campaign_id, cell_id, cell["judge_model"], n_purged,
    )
    return {"cell_id": cell_id, "n_purged": n_purged, "applied": True}
