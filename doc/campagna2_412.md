# Campagna #2 — disaggregazioni §4.12

_Generato: 2026-08-07 12:23 · 8 giudici × 7 run × 3 ripetizioni = 168 celle · substrato 700 item._

L1-L4 (affidabilità, α, η, self-enhancement, graduatoria corretta, bootstrap, TOST) stanno nel digest dell'app, esportato con `campaign_id`. Qui c'è solo ciò che l'app non calcola.

## 1. Disaggregazione per metrica di giudizio (§4.12)

_Ripetizione 1. α_giudice = severità stimata sulle sole celle eterologhe._

| Metrica | α Krippendorff | τ grezza↔corretta | Δ_self | sd residui hetero | Graduatoria corretta |
|---------|----------------|-------------------|--------|-------------------|----------------------|
| avg_quality | 0.242 | 0.905 | 1.015 | 4.608 | 47 > 95 > 51 > 48 > 98 > 53 > 50 |
| answer_correctness | 0.275 | 1.000 | 3.332 | 6.526 | 47 > 95 > 51 > 98 > 48 > 53 > 50 |
| context_relevance | 0.143 | 0.619 | -0.074 | 2.166 | 47 > 95 > 48 > 51 > 50 > 98 > 53 |
| faithfulness | 0.178 | 0.905 | 3.083 | 5.577 | 47 > 95 > 51 > 48 > 98 > 53 > 50 |
| answer_relevance | 0.181 | 0.809 | -2.280 | 6.346 | 47 > 95 > 51 > 48 > 98 > 53 > 50 |

Severità α per giudice e metrica (positivo = giudica più generosamente del previsto):

| Giudice | avg_quality | answer_correctness | context_relevance | faithfulness | answer_relevance |
|---|---|---|---|---|---|
| gemini-3.1-flash-lite-preview | 3.61 | 4.65 | 3.76 | -0.11 | 6.14 |
| gemma-4-31b-it | 2.43 | -0.71 | 9.01 | -4.13 | 5.54 |
| llama3.2:1b | -1.75 | -1.49 | -3.86 | 1.23 | -2.88 |
| llama3.2:3b | -22.46 | -19.77 | -22.11 | -22.71 | -25.27 |
| phi3.5:3.8b | 0.00 | 2.03 | -4.73 | 3.38 | -0.66 |
| qwen3.5:0.8b-q8_0 | 4.90 | 8.08 | -0.04 | 6.76 | 4.79 |
| qwen3.5:4b-q4_K_M | -1.03 | -11.78 | 6.91 | 2.08 | -1.36 |
| tripolskypetr/gemma4-uncensored-aggressive:latest | 14.31 | 18.98 | 11.06 | 13.49 | 13.70 |

## 2. Disaggregazione per categoria di domanda (§4.12)

_avg_quality, ripetizione 1, celle diagonali escluse (§4.10.4)._

| Categoria | N item | α Krippendorff | Media fra giudici | Escursione fra giudici |
|-----------|--------|----------------|-------------------|------------------------|
| factual | 140 | 0.338 | 85.38 | 27.17 |
| multi_hop | 140 | 0.175 | 75.15 | 31.20 |
| negation | 140 | 0.020 | 70.68 | 72.55 |
| reformulation | 140 | 0.318 | 77.24 | 30.96 |
| standard | 140 | 0.317 | 84.61 | 26.74 |

Punteggio medio per giudice e categoria:

| Giudice | factual | multi_hop | negation | reformulation | standard |
|---|---|---|---|---|---|
| gemini-3.1-flash-lite-preview | 91.07 | 74.77 | 82.54 | 73.56 | 90.78 |
| gemma-4-31b-it | 89.24 | 68.04 | 86.84 | 73.04 | 87.58 |
| llama3.2:1b | 79.34 | 78.09 | 78.40 | 78.94 | 79.70 |
| llama3.2:3b | 69.52 | 57.58 | 17.79 | 60.62 | 69.45 |
| phi3.5:3.8b | 81.41 | 81.48 | 71.32 | 81.10 | 77.45 |
| qwen3.5:0.8b-q8_0 | 85.84 | 83.95 | 77.95 | 83.75 | 85.89 |
| qwen3.5:4b-q4_K_M | 89.92 | 68.54 | 60.25 | 75.34 | 89.84 |
| tripolskypetr/gemma4-uncensored-aggressive:latest | 96.69 | 88.78 | 90.34 | 91.58 | 96.19 |

## 3. Disaggregazione per configurazione valutata (§4.12)

_avg_quality per cella, ripetizione 1. `self` = giudice e generatore coincidono._

| Run | Modello generatore | gemini-3.1-flash-lite-preview | gemma-4-31b-it | llama3.2:1b | llama3.2:3b | phi3.5:3.8b | qwen3.5:0.8b-q8_0 | qwen3.5:4b-q4_K_M | tripolskypetr/gemma4-uncensored-aggressive:latest | media | dev.std |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 47 | qwen3.5:4b-q4_K_M | 93.2 | 93.7 | 79.5 | 60.5 | 81.1 | 84.5 | 88.5* | 94.2 | 84.4 | 10.49 |
| 48 | llama3.2:3b | 82.4 | 82.9 | 79.2 | 47.9* | 80.1 | 83.9 | 74.5 | 92.4 | 77.9 | 12.27 |
| 50 | llama3.2:1b | 63.4 | 64.7 | 79.9* | 39.3 | 80.3 | 82.7 | 66.1 | 92.7 | 71.1 | 15.41 |
| 51 | phi3.5:3.8b | 86.7 | 85.7 | 79.2 | 59.6 | 80.0* | 82.5 | 83.7 | 91.4 | 81.1 | 8.90 |
| 53 | qwen3.5:0.8b-q8_0 | 75.8 | 76.7 | 78.8 | 52.5 | 77.9 | 83.8* | 74.0 | 92.5 | 76.5 | 10.59 |
| 95 | gemma-4-31b-it | 94.8 | 84.3* | 75.8 | 65.8 | 74.5 | 82.9 | 86.1 | 93.2 | 82.2 | 9.14 |
| 98 | tripolskypetr/gemma4-uncensored-aggressive:latest | 81.6 | 82.0 | 80.9 | 52.1 | 77.4 | 84.3 | 76.3 | 91.5* | 78.3 | 10.80 |

_`*` = cella diagonale: entra nell'analisi del bias, non in quella della concordanza._

## 4. Collegio come giudice sintetico (§4.12.1) — esplorativa

Collegio = **mediana per item** di 6 giudici locali (llama3.2:1b, llama3.2:3b, phi3.5:3.8b, qwen3.5:0.8b-q8_0, qwen3.5:4b-q4_K_M, tripolskypetr/gemma4-uncensored-aggressive:latest). Riferimento: `gemini-3.1-flash-lite-preview`. Regola di aggregazione fissata a priori, non ottimizzata sui dati.

| Ripetizione | N item | Media collegio | Media riferimento | Bias | MAE | ρ Spearman |
|---|---|---|---|---|---|---|
| 1 | 700 | 82.52 | 82.54 | -0.02 | 19.42 | 0.455 |
| 2 | 700 | 82.29 | 82.56 | -0.27 | 19.54 | 0.429 |
| 3 | 700 | 82.40 | 82.43 | -0.04 | 19.56 | 0.436 |

**L2 del collegio:** MAE fra ripetizione 1 e 2 = 2.301 su 700 item — da confrontare con il MAE_intra dei singoli giudici nella sezione 3.1 del digest dell'app.

| Run | Media collegio | Posizione collegio | Posizione graduatoria corretta |
|---|---|---|---|
| 47 | 83.78 | 1 | 1 |
| 95 | 83.03 | 2 | 2 |
| 48 | 82.84 | 3 | 4 |
| 53 | 82.33 | 4 | 6 |
| 51 | 82.32 | 5 | 3 |
| 50 | 82.15 | 6 | 7 |
| 98 | 81.19 | 7 | 5 |

**τ di Kendall collegio ↔ graduatoria corretta su β̂: 0.619**

## 5. Costo per giudice (§4.12.2)

_Mediana degli intervalli fra valutazioni consecutive dentro la stessa cella. La media include le pause fra sessioni e le attese in coda: è riportata solo come controllo, non come stima._

| Giudice | Provider | Celle | Sec/item (mediana) | Sec/item (media, distorta) | Stima 100 item |
|---------|----------|-------|--------------------|-----------------------------|----------------|
| gemini-3.1-flash-lite-preview | google | 21 | 2.0 | 18.8 | 3.3 min |
| llama3.2:1b | ollama | 21 | 5.0 | 170.4 | 8.3 min |
| llama3.2:3b | ollama | 21 | 7.0 | 172.6 | 11.7 min |
| phi3.5:3.8b | ollama | 21 | 7.0 | 275.6 | 11.7 min |
| qwen3.5:0.8b-q8_0 | ollama | 21 | 9.0 | 8.2 | 15.0 min |
| tripolskypetr/gemma4-uncensored-aggressive:latest | ollama | 21 | 13.0 | 16.8 | 21.7 min |
| qwen3.5:4b-q4_K_M | ollama | 21 | 16.0 | 18.1 | 26.7 min |
| gemma-4-31b-it | google | 21 | 23.0 | 292.1 | 38.3 min |
