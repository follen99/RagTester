"""
Verifica minima di services/model_identity.py e services/judge_stats.py con
numeri scritti a mano (nessun DB, nessuna chiamata LLM) — vedi
doc/context/metodologia_giudici.md e Cap. 4 Parte II della tesi per il
significato di ciascuna misura.

Uso: python scripts/verify_judge_stats.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from app.services import model_identity, judge_stats  # noqa: E402


def check(label, cond):
    status = "OK" if cond else "FAIL"
    print(f"[{status}] {label}")
    if not cond:
        raise SystemExit(1)


# ── model_identity ──────────────────────────────────────────────────────

llama1b = model_identity.normalize("llama3.2:1b")
llama3b = model_identity.normalize("llama3.2:3b")
qwen4b = model_identity.normalize("qwen3.5:4b-q4_K_M")
gemma_cloud = model_identity.normalize("gemma-4-31b-it")
gemma_unc = model_identity.normalize("tripolskypetr/gemma4-uncensored-aggressive:latest")

check("llama3.2:1b -> family llama3.2", llama1b["family"] == "llama3.2")
check("llama3.2:1b -> size 1.0", llama1b["size_b"] == 1.0)
check("llama3.2:1b e :3b hanno base_id diversi", llama1b["base_id"] != llama3b["base_id"])
check("qwen3.5:4b-q4_K_M -> quant Q4_K_M", qwen4b["quant"] == "Q4_K_M")
check("gemma-4-31b-it e gemma4-uncensored condividono la famiglia", gemma_cloud["family"] == gemma_unc["family"] == "gemma4")
check("gemma-4-31b-it e gemma4-uncensored NON sono lo stesso base_id", gemma_cloud["base_id"] != gemma_unc["base_id"])
check("gemma4-uncensored ha variant='uncensored'", gemma_unc["variant"] == "uncensored")

# affinity() senza conn/alias (solo override assenti simulati con dict vuoto via normalize diretto)
same = llama1b["base_id"] == model_identity.normalize("llama3.2:1b")["base_id"]
check("stesso nome -> stesso base_id (self)", same)

# ── additive_model / self_enhancement ──────────────────────────────────
# Reticolo 2x2 hetero + 2 celle self, con offset noto piantato sulla diagonale.
cells = [
    {"judge_model": "A", "run_id": 1, "rag_model": "A", "affinity": "hetero", "mean_score": 80.0},
    {"judge_model": "A", "run_id": 2, "rag_model": "B", "affinity": "hetero", "mean_score": 70.0},
    {"judge_model": "B", "run_id": 1, "rag_model": "A", "affinity": "hetero", "mean_score": 85.0},
    {"judge_model": "B", "run_id": 2, "rag_model": "B", "affinity": "hetero", "mean_score": 75.0},
    # diagonale: A giudica se stesso (run 1, generatore "A") con un bonus di +7
    {"judge_model": "A", "run_id": 1, "rag_model": "A", "affinity": "self", "mean_score": 87.0},
]
model = judge_stats.additive_model(cells)
check("additive_model: mu calcolato", model["mu"] is not None)
check("additive_model: alpha per A e B", set(model["alpha"]) == {"A", "B"})

self_enh = judge_stats.self_enhancement(cells, model)
check(f"delta_self ~ +7 (ottenuto {self_enh['delta_self']})", abs(self_enh["delta_self"] - 7.0) < 0.01)
check("residual matrix ha tutte le celle", len(self_enh["residuals"]) == len(cells))

# ── corrected_ranking / kendall ─────────────────────────────────────────
ranking = judge_stats.corrected_ranking(cells, model)
check("ranking grezzo e corretto concordano su questo esempio simmetrico", ranking["kendall_tau"] == 1.0)

# ── krippendorff alpha: accordo perfetto -> 1.0 ─────────────────────────
perfect = [[80.0, 80.0, 80.0], [60.0, 60.0], [40.0, 40.0, 40.0, 40.0]]
alpha_perfect = judge_stats.krippendorff_alpha_interval(perfect)
check(f"alpha=1.0 con accordo perfetto (ottenuto {alpha_perfect['alpha']})", alpha_perfect["alpha"] == 1.0)

# Disaccordo totale su scala nota: 2 giudici, valori alternati 0/100 sempre discordi
discordant = [[0.0, 100.0], [100.0, 0.0], [0.0, 100.0], [100.0, 0.0]]
alpha_bad = judge_stats.krippendorff_alpha_interval(discordant)
check(f"alpha molto basso (o negativo) con disaccordo sistematico (ottenuto {alpha_bad['alpha']})", alpha_bad["alpha"] < 0.3)

# unità non pairable (m<2) ignorate senza crash
alpha_missing = judge_stats.krippendorff_alpha_interval([[50.0], [60.0, 65.0], []])
check("unità con <2 valori non fanno crashare alpha", alpha_missing["n_units"] == 1)

# ── eta_ratio ────────────────────────────────────────────────────────────
check("eta=1 quando il disaccordo inter == il rumore intra", judge_stats.eta_ratio(10.0, 10.0, 10.0) == 1.0)
check("eta None se manca il pavimento di rumore", judge_stats.eta_ratio(10.0, None, None) is None)

# ── tost_equivalence ──────────────────────────────────────────────────────
eq = judge_stats.tost_equivalence(-2.0, 2.0, epsilon=3.0)
check("TOST: IC dentro il margine -> equivalente", eq["equivalent"] is True)
not_eq = judge_stats.tost_equivalence(-5.0, 2.0, epsilon=3.0)
check("TOST: IC fuori dal margine -> non equivalente", not_eq["equivalent"] is False)

print("\nTutti i controlli superati.")
