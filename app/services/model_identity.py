"""
Identità dei modelli: normalizza un nome grezzo (rag_model o judge_model,
es. "tripolskypetr/gemma4-uncensored-aggressive:latest") in famiglia, taglia,
quantizzazione e variante, e ne deriva l'affinità fra un giudice e il
generatore che ha prodotto la risposta (Cap. 4 §4.10 della tesi: self/family/
hetero è il solo punto di verità da cui dipendono TUTTE le esclusioni
automatiche — accordo, modello additivo, self-enhancement).

L'euristica è volutamente semplice e copre i lignaggi noti del set
sperimentale (Llama, Qwen, Phi, Gemma, Gemini, Mistral); dove sbaglia, un
override esplicito in `model_aliases` la sostituisce senza toccare il codice
— vedi resolve_identity().
"""
from __future__ import annotations

import re
import sqlite3

# Pattern cercati su uno "slug" (solo [a-z0-9], separatori rimossi) per essere
# indifferenti a come il nome usa punti/trattini/due punti. Ordinati dal più
# specifico al più generico: "qwen35" deve vincere su "qwen", altrimenti due
# generazioni diverse della stessa famiglia collasserebbero insieme.
_FAMILY_PATTERNS: list[tuple[str, str]] = [
    ("llama32", "llama3.2"),
    ("llama31", "llama3.1"),
    ("llama3", "llama3"),
    ("llama2", "llama2"),
    ("llama", "llama"),
    ("qwen35", "qwen3.5"),
    ("qwen25", "qwen2.5"),
    ("qwen3", "qwen3"),
    ("qwen2", "qwen2"),
    ("qwen", "qwen"),
    ("phi35", "phi3.5"),
    ("phi3", "phi3"),
    ("phi", "phi"),
    ("gemma4", "gemma4"),
    ("gemma3", "gemma3"),
    ("gemma2", "gemma2"),
    ("gemma", "gemma"),
    ("gemini", "gemini"),
    ("mistral", "mistral"),
    ("mixtral", "mixtral"),
]

# Digit sequence immediatamente seguita da 'b' (miliardi di parametri), non
# preceduta da cifra/punto (per non agganciare la coda di un altro numero) e
# non seguita da altre lettere (per non confondersi con "3.1-flash" o simili).
_SIZE_RE = re.compile(r"(?<![\w.])(\d+(?:\.\d+)?)\s*b(?![a-z])")
# 'q' + cifre di bit + eventuale suffisso underscore-separato (k_m, 0, k...).
_QUANT_RE = re.compile(r"\bq(\d{1,2})(?:_([a-z0-9_]+))?\b")
_VARIANT_KEYWORDS = ("uncensored", "abliterated", "unfiltered")


def _slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", s.lower())


def normalize(raw_name: str) -> dict:
    """
    Deriva {raw, family, base_id, size_b, quant, variant} dal solo nome,
    senza consultare il DB (per gli override vedi resolve_identity()).

    `base_id` è famiglia+taglia+variante — MAI la quantizzazione: due run
    dello stesso checkpoint a quantizzazioni diverse restano "lo stesso
    modello" ai fini dell'affinità self/family (Cap. 4 §4.10).
    """
    raw = (raw_name or "").strip()
    if not raw:
        return {"raw": raw, "family": "unknown", "base_id": "unknown", "size_b": None, "quant": None, "variant": None}

    # Prefissi di provider/organizzazione (es. "models/", "tripolskypetr/")
    # non contribuiscono all'identità del modello.
    leaf = raw.rsplit("/", 1)[-1]
    lowered = leaf.lower()
    slug = _slug(lowered)

    family = next((label for pattern, label in _FAMILY_PATTERNS if pattern in slug), None)
    if family is None:
        # Famiglia sconosciuta: usa il nome prima di ':' come family/base_id
        # grezzi, così il modello resta comunque distinguibile invece di
        # collassare in un'unica etichetta "unknown" per tutti.
        stem = lowered.split(":", 1)[0]
        family = _slug(stem) or "unknown"

    size_match = _SIZE_RE.search(lowered)
    size_b = float(size_match.group(1)) if size_match else None

    quant_match = _QUANT_RE.search(lowered)
    quant = None
    if quant_match:
        bits, suffix = quant_match.groups()
        quant = f"Q{bits}" + (f"_{suffix.rstrip('_').upper()}" if suffix else "")

    variant = next((kw for kw in _VARIANT_KEYWORDS if kw in lowered), None)

    size_label = f"{size_b:g}b" if size_b is not None else "na"
    base_id = f"{family}-{size_label}" + (f"-{variant}" if variant else "")

    return {"raw": raw, "family": family, "base_id": base_id, "size_b": size_b, "quant": quant, "variant": variant}


def _load_aliases(conn: sqlite3.Connection) -> dict[str, dict]:
    rows = conn.execute("SELECT * FROM model_aliases").fetchall()
    return {r["raw_name"]: dict(r) for r in rows}


def resolve_identity(conn: sqlite3.Connection, raw_name: str, aliases: dict[str, dict] | None = None) -> dict:
    """
    Come normalize(), ma applica prima un eventuale override manuale
    registrato in `model_aliases`. `aliases` può essere pre-caricato dal
    chiamante (es. per una matrice intera) per evitare N query separate.
    """
    if aliases is None:
        aliases = _load_aliases(conn)
    override = aliases.get((raw_name or "").strip())
    identity = normalize(raw_name)
    if override:
        identity = {
            **identity,
            "family": override["family"],
            "base_id": override["base_id"],
            "variant": override.get("variant"),
        }
    return identity


def set_alias(
    conn: sqlite3.Connection, raw_name: str, family: str, base_id: str,
    variant: str | None = None, notes: str | None = None,
) -> None:
    conn.execute(
        """INSERT INTO model_aliases (raw_name, family, base_id, variant, notes, updated_at)
           VALUES (?, ?, ?, ?, ?, strftime('%Y-%m-%dT%H:%M:%SZ','now'))
           ON CONFLICT(raw_name) DO UPDATE SET
             family = excluded.family, base_id = excluded.base_id,
             variant = excluded.variant, notes = excluded.notes,
             updated_at = excluded.updated_at""",
        (raw_name.strip(), family, base_id, variant, notes),
    )


def delete_alias(conn: sqlite3.Connection, raw_name: str) -> None:
    conn.execute("DELETE FROM model_aliases WHERE raw_name = ?", (raw_name.strip(),))


def affinity(judge_raw: str, generator_raw: str, conn: sqlite3.Connection, aliases: dict[str, dict] | None = None) -> str:
    """
    'self'   — il giudice è (a meno di quantizzazione) lo stesso modello che
               ha generato la risposta: stesso base_id.
    'family' — stesso lignaggio, base_id diverso (es. llama3.2:1b che giudica
               llama3.2:3b, o gemma-4-31b-it che giudica gemma4-uncensored).
    'hetero' — nessuna parentela nota: la condizione di riferimento.
    """
    if aliases is None:
        aliases = _load_aliases(conn)
    j = resolve_identity(conn, judge_raw, aliases)
    g = resolve_identity(conn, generator_raw, aliases)
    if j["base_id"] == g["base_id"]:
        return "self"
    if j["family"] == g["family"]:
        return "family"
    return "hetero"
