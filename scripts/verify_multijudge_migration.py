#!/usr/bin/env python3
"""
Criterio di accettazione della migrazione multi-giudice (Fase 3, §7.4).

Ricalcola l'Avg Quality per le 14 run della campagna di tesi (progetti 7 e 5,
Corpus 1 e Corpus 2) ed esce con codice non-zero se anche un solo valore si
discosta dai valori attesi codificati qui sotto (misurati sul DB il
2026-07-28, prima di qualsiasi modifica allo schema).

Va eseguito PRIMA della migrazione (deve passare: fotografa lo stato buono) e
DOPO (deve passare identico). Se il DB non ha ancora la colonna
`evaluation_version_id`, la query legge lo schema legacy; se ce l'ha, filtra
sulla evaluation_versions marcata is_baseline=1 della run — è quella riga che
deve riprodurre esattamente i numeri storici.

Uso:
    python scripts/verify_multijudge_migration.py [--db path/to/rag_tester.db]
"""
from __future__ import annotations

import argparse
import sqlite3
import sys
from pathlib import Path

DEFAULT_DB = Path(__file__).parent.parent / "data" / "rag_tester.db"

# run_id -> avg_quality atteso (media delle 4 metriche, sentinella -1 esclusa).
# Fonte: ricalcolo diretto sul DB il 2026-07-28, prima della migrazione.
EXPECTED = {
    # Corpus 1 — progetto 7 "follen99 oracle"
    95: 96.60,   # gemma-4-31b-it
    47: 92.65,   # qwen3.5:4b-q4_K_M
    51: 86.31,   # phi3.5:3.8b
    48: 81.68,   # llama3.2:3b
    98: 81.09,   # gemma4-uncensored-aggressive
    53: 76.05,   # qwen3.5:0.8b-q8_0
    50: 64.01,   # llama3.2:1b
    # Corpus 2 — progetto 5 "localhost-oracle"
    36: 96.84,   # gemma-4-31b-it
    35: 95.09,   # qwen3.5:4b-q4_K_M
    41: 91.25,   # phi3.5:3.8b
    33: 87.18,   # gemma4-uncensored-aggressive
    40: 86.89,   # llama3.2:3b
    34: 78.25,   # qwen3.5:0.8b-q8_0
    38: 60.31,   # llama3.2:1b
}

TOLERANCE = 0.02


def _has_column(conn: sqlite3.Connection, table: str, column: str) -> bool:
    cols = {row["name"] for row in conn.execute(f"PRAGMA table_info({table})").fetchall()}
    return column in cols


def compute_avg_quality(conn: sqlite3.Connection, run_id: int) -> float | None:
    has_versions = _has_column(conn, "evaluations", "evaluation_version_id")

    if has_versions:
        query = """
            SELECT
                AVG(CASE WHEN e.answer_correctness >= 0 THEN e.answer_correctness END) c,
                AVG(CASE WHEN e.context_relevance  >= 0 THEN e.context_relevance  END) cr,
                AVG(CASE WHEN e.faithfulness       >= 0 THEN e.faithfulness       END) f,
                AVG(CASE WHEN e.answer_relevance   >= 0 THEN e.answer_relevance   END) ar
            FROM runs r
            JOIN run_results rr ON rr.run_id = r.id
            JOIN evaluations e ON e.result_id = rr.id
            JOIN evaluation_versions ev ON ev.id = e.evaluation_version_id
            WHERE r.id = ? AND ev.run_id = r.id AND ev.is_baseline = 1
        """
    else:
        query = """
            SELECT
                AVG(CASE WHEN e.answer_correctness >= 0 THEN e.answer_correctness END) c,
                AVG(CASE WHEN e.context_relevance  >= 0 THEN e.context_relevance  END) cr,
                AVG(CASE WHEN e.faithfulness       >= 0 THEN e.faithfulness       END) f,
                AVG(CASE WHEN e.answer_relevance   >= 0 THEN e.answer_relevance   END) ar
            FROM runs r
            JOIN run_results rr ON rr.run_id = r.id
            JOIN evaluations e ON e.result_id = rr.id
            WHERE r.id = ?
        """

    row = conn.execute(query, (run_id,)).fetchone()
    if row is None or row["c"] is None:
        return None

    vals = [v for v in (row["c"], row["cr"], row["f"], row["ar"]) if v is not None]
    if not vals:
        return None
    return sum(vals) / len(vals)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=DEFAULT_DB)
    args = parser.parse_args()

    if not args.db.exists():
        print(f"ERRORE: DB non trovato: {args.db}", file=sys.stderr)
        return 2

    conn = sqlite3.connect(args.db)
    conn.row_factory = sqlite3.Row

    failures = []
    for run_id, expected in sorted(EXPECTED.items()):
        actual = compute_avg_quality(conn, run_id)
        if actual is None:
            failures.append(f"run {run_id}: nessuna valutazione baseline trovata (atteso {expected})")
            continue
        delta = abs(actual - expected)
        status = "OK" if delta <= TOLERANCE else "MISMATCH"
        print(f"run {run_id:>3}: atteso={expected:.2f} attuale={actual:.2f} delta={delta:.3f} [{status}]")
        if delta > TOLERANCE:
            failures.append(f"run {run_id}: atteso {expected:.2f}, attuale {actual:.2f} (delta {delta:.3f} > {TOLERANCE})")

    conn.close()

    print()
    if failures:
        print(f"FALLITO: {len(failures)} run fuori tolleranza:", file=sys.stderr)
        for f in failures:
            print(f"  - {f}", file=sys.stderr)
        return 1

    print(f"OK: tutte le {len(EXPECTED)} run entro tolleranza (±{TOLERANCE}).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
