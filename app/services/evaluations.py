"""
Fase 3 — gestione delle versioni di valutazione (evaluation_versions).

Una run può avere N valutazioni indipendenti e coesistenti, una per giudice
(vedi ~/Documents/uni-repos/tesi-magistrale/doc/context/sperimentazione.md §7.2).
Questo modulo è l'unico punto che risolve "quale versione leggere/scrivere" —
routes/runs.py, exporter.py e compare.py lo usano invece di duplicare la
logica di default (baseline, altrimenti la più vecchia).
"""
from __future__ import annotations

import sqlite3


def resolve_version_id(
    conn: sqlite3.Connection, run_id: int, requested: int | None = None
) -> int | None:
    """
    Risolve quale evaluation_versions usare per una run.

    Ordine: `requested` se appartiene davvero a questa run; altrimenti la
    versione baseline (is_baseline=1); altrimenti la più vecchia esistente;
    altrimenti None (la run non ha ancora nessuna valutazione).

    Un `requested` stantio (es. una versione cancellata) non solleva errore:
    ricade silenziosamente sul default, perché un id non più valido non deve
    rompere una GET, solo tornare al comportamento senza selezione esplicita.
    """
    if requested is not None:
        row = conn.execute(
            "SELECT id FROM evaluation_versions WHERE id = ? AND run_id = ?",
            (requested, run_id),
        ).fetchone()
        if row:
            return row["id"]

    row = conn.execute(
        "SELECT id FROM evaluation_versions WHERE run_id = ? AND is_baseline = 1",
        (run_id,),
    ).fetchone()
    if row:
        return row["id"]

    row = conn.execute(
        "SELECT id FROM evaluation_versions WHERE run_id = ? "
        "ORDER BY created_at ASC, id ASC LIMIT 1",
        (run_id,),
    ).fetchone()
    return row["id"] if row else None


def list_versions(conn: sqlite3.Connection, run_id: int) -> list[dict]:
    """Tutte le evaluation_versions di una run, con copertura e conteggio falliti."""
    rows = conn.execute(
        """SELECT ev.*,
                  COUNT(e.id) AS n_scored,
                  SUM(CASE WHEN e.answer_correctness < 0 OR e.context_relevance < 0
                            OR e.faithfulness < 0 OR e.answer_relevance < 0
                       THEN 1 ELSE 0 END) AS n_scored_failed
           FROM evaluation_versions ev
           LEFT JOIN evaluations e ON e.evaluation_version_id = ev.id
           WHERE ev.run_id = ?
           GROUP BY ev.id
           ORDER BY ev.created_at ASC, ev.id ASC""",
        (run_id,),
    ).fetchall()
    return [dict(r) for r in rows]


def get_version(conn: sqlite3.Connection, version_id: int) -> dict | None:
    row = conn.execute(
        "SELECT * FROM evaluation_versions WHERE id = ?", (version_id,)
    ).fetchone()
    return dict(row) if row else None


def create_version(
    conn: sqlite3.Connection,
    run_id: int,
    label: str,
    judge_model: str,
    provider_kind: str,
    judge_temperature: float = 0.2,
    provider_id: int | None = None,
    prompt_hash: str | None = None,
) -> int:
    """
    Crea una nuova evaluation_versions in stato 'pending'. Non viene mai
    marcata `is_baseline` qui: la baseline è riservata ai dati storici già
    pubblicati nella tesi (assegnata una sola volta dalla migrazione) — una
    run nuova senza baseline usa comunque il fallback "più vecchia" di
    `resolve_version_id`, quindi non serve marcarla esplicitamente.
    """
    cur = conn.execute(
        """INSERT INTO evaluation_versions
           (run_id, label, provider_id, provider_kind, judge_model,
            judge_temperature, prompt_hash, status, is_baseline)
           VALUES (?, ?, ?, ?, ?, ?, ?, 'pending', 0)""",
        (run_id, label, provider_id, provider_kind, judge_model, judge_temperature, prompt_hash),
    )
    return cur.lastrowid


def update_version_stats(
    conn: sqlite3.Connection,
    version_id: int,
    *,
    status: str,
    n_evaluated: int = 0,
    n_skipped: int = 0,
    n_failed_judgements: int = 0,
    n_second_opinions: int = 0,
) -> None:
    """Consuntivo del job persistito sulla riga: sopravvive al riavvio del processo."""
    conn.execute(
        """UPDATE evaluation_versions
           SET status = ?, n_evaluated = ?, n_skipped = ?,
               n_failed_judgements = ?, n_second_opinions = ?,
               completed_at = strftime('%Y-%m-%dT%H:%M:%SZ','now')
           WHERE id = ?""",
        (status, n_evaluated, n_skipped, n_failed_judgements, n_second_opinions, version_id),
    )


def delete_version(
    conn: sqlite3.Connection, run_id: int, version_id: int
) -> tuple[bool, str | None]:
    """
    Cancella una evaluation_versions. Mai la baseline (§7.4: nessuna valutazione
    esistente va cancellata) — ritorna False con motivo "baseline_protected".
    """
    row = conn.execute(
        "SELECT is_baseline FROM evaluation_versions WHERE id = ? AND run_id = ?",
        (version_id, run_id),
    ).fetchone()
    if not row:
        return False, "not_found"
    if row["is_baseline"]:
        return False, "baseline_protected"
    conn.execute("DELETE FROM evaluation_versions WHERE id = ?", (version_id,))
    return True, None
