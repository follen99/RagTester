#!/usr/bin/env python3
"""
Ripara i giudici salvati con il nome del provider usato come prefisso del
modello (es. "ollama/tripolskypetr/gemma4-uncensored-aggressive:latest"): è la
convenzione di LiteLLM/OpenRouter, ma Ollama e Google rispondono 404 "model not
found", quindi ogni cella di quel giudice finisce in 'error' mentre lo stesso
modello, col nome corretto, funziona dalla valutazione manuale.

Cosa fa:
  - trova le `evaluation_versions` e le `judge_campaign_cells` il cui
    judge_model inizia con "<provider_kind>/";
  - toglie il prefisso e, se un provider del registro dichiara quel modello,
    ne aggancia il provider_id (era NULL: il giudice veniva dal provider di
    default di Impostazioni);
  - rimette in 'pending' le celle andate in 'error', così una ripresa della
    campagna le rifà — SOLO se non hanno valutazioni già acquisite, che
    resterebbero attribuite a un'identità-giudice diversa.

Uso:
    python scripts/fix_judge_model_prefix.py            # dry-run, non scrive
    python scripts/fix_judge_model_prefix.py --apply
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.database import get_db  # noqa: E402

_KINDS = ("ollama", "google", "openai_compatible")


def _strip_prefix(model: str, kind: str) -> str | None:
    if kind and model.lower().startswith(f"{kind.lower()}/"):
        return model[len(kind) + 1:]
    return None


def _provider_for(conn, kind: str, model: str) -> int | None:
    for row in conn.execute("SELECT id, kind, models FROM llm_providers WHERE kind = ?", (kind,)):
        try:
            models = json.loads(row["models"] or "[]")
        except ValueError:
            models = []
        if model in models:
            return row["id"]
    return None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true", help="scrive le modifiche (default: dry-run)")
    args = ap.parse_args()

    changes = 0
    with get_db() as conn:
        versions = [
            dict(r) for r in conn.execute("SELECT * FROM evaluation_versions")
            if _strip_prefix(r["judge_model"] or "", r["provider_kind"] or "")
        ]
        if not versions:
            print("Nessuna evaluation_version con prefisso provider nel nome del modello.")

        for v in versions:
            clean = _strip_prefix(v["judge_model"], v["provider_kind"])
            provider_id = v["provider_id"] or _provider_for(conn, v["provider_kind"], clean)
            n_eval = conn.execute(
                "SELECT COUNT(*) FROM evaluations WHERE evaluation_version_id = ?", (v["id"],)
            ).fetchone()[0]
            label = (v["label"] or "").replace(v["judge_model"], clean)
            print(
                f"version {v['id']} (run {v['run_id']}): '{v['judge_model']}' -> '{clean}' "
                f"provider_id {v['provider_id']} -> {provider_id} — {n_eval} valutazioni"
            )
            if args.apply:
                conn.execute(
                    "UPDATE evaluation_versions SET judge_model = ?, provider_id = ?, label = ? WHERE id = ?",
                    (clean, provider_id, label, v["id"]),
                )
            changes += 1

        cells = [
            dict(r) for r in conn.execute("SELECT * FROM judge_campaign_cells")
            if _strip_prefix(r["judge_model"] or "", r["provider_kind"] or "")
        ]
        for c in cells:
            clean = _strip_prefix(c["judge_model"], c["provider_kind"])
            provider_id = c["provider_id"] or _provider_for(conn, c["provider_kind"], clean)
            n_eval = conn.execute(
                "SELECT COUNT(*) FROM evaluations WHERE evaluation_version_id = ?",
                (c["evaluation_version_id"],),
            ).fetchone()[0] if c["evaluation_version_id"] else 0
            # Una cella con valutazioni già acquisite non va rimessa in coda:
            # riprenderebbe da lì, ed è esattamente ciò che si vuole.
            requeue = c["status"] == "error" and n_eval == 0
            print(
                f"cell {c['id']} (campagna {c['campaign_id']}, run {c['run_id']}): "
                f"'{c['judge_model']}' -> '{clean}' provider_id {c['provider_id']} -> {provider_id}"
                + (" + requeue -> pending" if requeue else f" (status {c['status']}, {n_eval} valutazioni)")
            )
            if args.apply:
                conn.execute(
                    "UPDATE judge_campaign_cells SET judge_model = ?, provider_id = ? WHERE id = ?",
                    (clean, provider_id, c["id"]),
                )
                if requeue:
                    conn.execute(
                        "UPDATE judge_campaign_cells SET status = 'pending', error = NULL WHERE id = ?",
                        (c["id"],),
                    )
                    conn.execute(
                        "UPDATE judge_campaigns SET status = 'paused' WHERE id = ? AND status = 'done'",
                        (c["campaign_id"],),
                    )
            changes += 1

    print(f"\n{changes} righe {'aggiornate' if args.apply else 'da aggiornare (dry-run: nulla è stato scritto)'}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
