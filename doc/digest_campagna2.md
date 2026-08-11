# RAG-Tester — Digest confronto fra giudici

_Generato: 2026-08-07 10:16 UTC · campagna #2 · 8 giudici · metriche 0-100 (qualità)._

## 1. Affidabilità operativa per giudice

| Giudice | Provider | Run | Copertura | Falliti | Secondi giudizi | Tentativi medi |
|---------|----------|-----|-----------|---------|------------------|----------------|
| gemini-3.1-flash-lite-preview | google | 21 | 100.0% (2100/2100) | 0 | 13 | 1.01 |
| gemma-4-31b-it | google | 21 | 99.8% (2096/2100) | 0 | 3 | 1.06 |
| llama3.2:1b | ollama | 21 | 100.0% (2100/2100) | 0 | 20 | 1.01 |
| llama3.2:3b | ollama | 21 | 100.0% (2100/2100) | 0 | 516 | 1.25 |
| phi3.5:3.8b | ollama | 21 | 100.0% (2100/2100) | 0 | 90 | 1.05 |
| qwen3.5:0.8b-q8_0 | ollama | 21 | 100.0% (2100/2100) | 0 | 54 | 1.03 |
| qwen3.5:4b-q4_K_M | ollama | 21 | 100.0% (2100/2100) | 0 | 35 | 1.02 |
| tripolskypetr/gemma4-uncensored-aggressive:latest | ollama | 21 | 100.0% (2100/2100) | 0 | 0 | 1.00 |

## 1-bis. Stabilità test-retest (stesso giudice, stessi item)

| Giudice | Run con rip. | Dev.std media per item (Avg Quality) | Dev.std Avg Quality aggregata | Max |
|---------|--------------|--------------------------------------|-------------------------------|-----|
| gemini-3.1-flash-lite-preview | 7 | 0.47 | 0.171 | 0.292 |
| gemma-4-31b-it | 7 | 1.51 | 0.280 | 0.626 |
| llama3.2:1b | 7 | 2.31 | 0.474 | 0.862 |
| llama3.2:3b | 7 | 5.50 | 0.822 | 2.084 |
| phi3.5:3.8b | 7 | 0.41 | 0.195 | 0.407 |
| qwen3.5:0.8b-q8_0 | 7 | 2.26 | 0.366 | 0.746 |
| qwen3.5:4b-q4_K_M | 7 | 2.74 | 0.636 | 1.244 |
| tripolskypetr/gemma4-uncensored-aggressive:latest | 7 | 0.43 | 0.131 | 0.217 |

### gemini-3.1-flash-lite-preview — dettaglio per run

| Run | Modello RAG | Rip. | Avg Quality per ripetizione | Dev.std | Escursione |
|-----|-------------|------|------------------------------|---------|------------|
| qwen3.5:4b-q4_K_M | qwen3.5:4b-q4_K_M | 3 | 93.225 · 93.112 · 93.2 | 0.048 | 0.113 |
| llama3.2:3b | llama3.2:3b | 3 | 82.362 · 81.75 · 81.737 | 0.292 | 0.625 |
| llama3.2:1b | llama3.2:1b | 3 | 63.362 · 63.388 · 63.275 | 0.048 | 0.113 |
| phi3.5:3.8b | phi3.5:3.8b | 3 | 86.662 · 86.963 · 86.425 | 0.220 | 0.538 |
| qwen3.5:0.8b-q8_0 | qwen3.5:0.8b-q8_0 | 3 | 75.763 · 76.225 · 75.987 | 0.189 | 0.462 |
| gemma-4-31b-it | gemma-4-31b-it | 3 | 94.825 · 94.775 · 94.35 | 0.213 | 0.475 |
| ollama/tripolskypetr/gemma4-uncensored-aggressive:latest | tripolskypetr/gemma4-uncensored-aggressive:latest | 3 | 81.6 · 81.737 · 82.05 | 0.188 | 0.450 |

### gemma-4-31b-it — dettaglio per run

| Run | Modello RAG | Rip. | Avg Quality per ripetizione | Dev.std | Escursione |
|-----|-------------|------|------------------------------|---------|------------|
| qwen3.5:4b-q4_K_M | qwen3.5:4b-q4_K_M | 3 | 93.737 · 94.013 · 93.625 | 0.163 | 0.388 |
| llama3.2:3b | llama3.2:3b | 3 | 82.875 · 82.938 · 82.725 | 0.089 | 0.213 |
| llama3.2:1b | llama3.2:1b | 3 | 64.675 · 63.888 · 64.475 | 0.334 | 0.787 |
| phi3.5:3.8b | phi3.5:3.8b | 3 | 85.727 · 84.8 · 85.45 | 0.389 | 0.927 |
| qwen3.5:0.8b-q8_0 | qwen3.5:0.8b-q8_0 | 3 | 76.65 · 77.188 · 76.875 | 0.221 | 0.538 |
| gemma-4-31b-it | gemma-4-31b-it | 3 | 84.3 · 84.675 · 83.2 | 0.626 | 1.475 |
| ollama/tripolskypetr/gemma4-uncensored-aggressive:latest | tripolskypetr/gemma4-uncensored-aggressive:latest | 3 | 81.97 · 82.25 · 81.95 | 0.137 | 0.300 |

### llama3.2:1b — dettaglio per run

| Run | Modello RAG | Rip. | Avg Quality per ripetizione | Dev.std | Escursione |
|-----|-------------|------|------------------------------|---------|------------|
| qwen3.5:4b-q4_K_M | qwen3.5:4b-q4_K_M | 3 | 79.54 · 78.225 · 79.175 | 0.554 | 1.315 |
| llama3.2:3b | llama3.2:3b | 3 | 79.177 · 79.662 · 79.328 | 0.203 | 0.485 |
| llama3.2:1b | llama3.2:1b | 3 | 79.948 · 79.035 · 79.632 | 0.379 | 0.913 |
| phi3.5:3.8b | phi3.5:3.8b | 3 | 79.21 · 79.412 · 80.028 | 0.348 | 0.818 |
| qwen3.5:0.8b-q8_0 | qwen3.5:0.8b-q8_0 | 3 | 78.76 · 79.373 · 79.123 | 0.252 | 0.613 |
| gemma-4-31b-it | gemma-4-31b-it | 3 | 75.78 · 75.985 · 74.062 | 0.862 | 1.923 |
| ollama/tripolskypetr/gemma4-uncensored-aggressive:latest | tripolskypetr/gemma4-uncensored-aggressive:latest | 3 | 80.895 · 79.605 · 79.205 | 0.721 | 1.690 |

### llama3.2:3b — dettaglio per run

| Run | Modello RAG | Rip. | Avg Quality per ripetizione | Dev.std | Escursione |
|-----|-------------|------|------------------------------|---------|------------|
| qwen3.5:4b-q4_K_M | qwen3.5:4b-q4_K_M | 3 | 60.55 · 58.862 · 58.763 | 0.820 | 1.787 |
| llama3.2:3b | llama3.2:3b | 3 | 47.947 · 52.862 · 49.21 | 2.084 | 4.915 |
| llama3.2:1b | llama3.2:1b | 3 | 39.325 · 39.1 · 37.212 | 0.948 | 2.113 |
| phi3.5:3.8b | phi3.5:3.8b | 3 | 59.587 · 57.86 · 57.735 | 0.845 | 1.852 |
| qwen3.5:0.8b-q8_0 | qwen3.5:0.8b-q8_0 | 3 | 52.55 · 52.075 · 52.225 | 0.198 | 0.475 |
| gemma-4-31b-it | gemma-4-31b-it | 3 | 65.843 · 65.715 · 65.653 | 0.079 | 0.190 |
| ollama/tripolskypetr/gemma4-uncensored-aggressive:latest | tripolskypetr/gemma4-uncensored-aggressive:latest | 3 | 52.1 · 53.888 · 52.4 | 0.782 | 1.788 |

### phi3.5:3.8b — dettaglio per run

| Run | Modello RAG | Rip. | Avg Quality per ripetizione | Dev.std | Escursione |
|-----|-------------|------|------------------------------|---------|------------|
| qwen3.5:4b-q4_K_M | qwen3.5:4b-q4_K_M | 3 | 81.062 · 80.325 · 81.275 | 0.407 | 0.950 |
| llama3.2:3b | llama3.2:3b | 3 | 80.075 · 79.85 · 79.713 | 0.149 | 0.362 |
| llama3.2:1b | llama3.2:1b | 3 | 80.325 · 80.537 · 80.325 | 0.100 | 0.212 |
| phi3.5:3.8b | phi3.5:3.8b | 3 | 80.05 · 79.85 · 79.963 | 0.082 | 0.200 |
| qwen3.5:0.8b-q8_0 | qwen3.5:0.8b-q8_0 | 3 | 77.938 · 78.438 · 77.612 | 0.340 | 0.826 |
| gemma-4-31b-it | gemma-4-31b-it | 3 | 74.513 · 74.5 · 74.45 | 0.027 | 0.063 |
| ollama/tripolskypetr/gemma4-uncensored-aggressive:latest | tripolskypetr/gemma4-uncensored-aggressive:latest | 3 | 77.4 · 78.025 · 77.625 | 0.258 | 0.625 |

### qwen3.5:0.8b-q8_0 — dettaglio per run

| Run | Modello RAG | Rip. | Avg Quality per ripetizione | Dev.std | Escursione |
|-----|-------------|------|------------------------------|---------|------------|
| qwen3.5:4b-q4_K_M | qwen3.5:4b-q4_K_M | 3 | 84.513 · 84.7 · 84.963 | 0.185 | 0.450 |
| llama3.2:3b | llama3.2:3b | 3 | 83.888 · 82.912 · 82.95 | 0.451 | 0.976 |
| llama3.2:1b | llama3.2:1b | 3 | 82.737 · 83.213 · 83.85 | 0.456 | 1.113 |
| phi3.5:3.8b | phi3.5:3.8b | 3 | 82.475 · 82.213 · 82.362 | 0.107 | 0.262 |
| qwen3.5:0.8b-q8_0 | qwen3.5:0.8b-q8_0 | 3 | 83.838 · 83.713 · 83.237 | 0.259 | 0.601 |
| gemma-4-31b-it | gemma-4-31b-it | 3 | 82.912 · 83.088 · 83.75 | 0.361 | 0.838 |
| ollama/tripolskypetr/gemma4-uncensored-aggressive:latest | tripolskypetr/gemma4-uncensored-aggressive:latest | 3 | 84.325 · 83.487 · 82.5 | 0.746 | 1.825 |

### qwen3.5:4b-q4_K_M — dettaglio per run

| Run | Modello RAG | Rip. | Avg Quality per ripetizione | Dev.std | Escursione |
|-----|-------------|------|------------------------------|---------|------------|
| qwen3.5:4b-q4_K_M | qwen3.5:4b-q4_K_M | 3 | 88.463 · 88.2 · 88.412 | 0.114 | 0.263 |
| llama3.2:3b | llama3.2:3b | 3 | 74.537 · 74.625 · 75.287 | 0.335 | 0.750 |
| llama3.2:1b | llama3.2:1b | 3 | 66.075 · 64.35 · 65.925 | 0.780 | 1.725 |
| phi3.5:3.8b | phi3.5:3.8b | 3 | 83.7 · 83.737 · 82.588 | 0.533 | 1.149 |
| qwen3.5:0.8b-q8_0 | qwen3.5:0.8b-q8_0 | 3 | 74.013 · 71.612 · 74.438 | 1.244 | 2.826 |
| gemma-4-31b-it | gemma-4-31b-it | 3 | 86.075 · 86.662 · 85.1 | 0.644 | 1.562 |
| ollama/tripolskypetr/gemma4-uncensored-aggressive:latest | tripolskypetr/gemma4-uncensored-aggressive:latest | 3 | 76.275 · 75.412 · 77.375 | 0.803 | 1.963 |

### tripolskypetr/gemma4-uncensored-aggressive:latest — dettaglio per run

| Run | Modello RAG | Rip. | Avg Quality per ripetizione | Dev.std | Escursione |
|-----|-------------|------|------------------------------|---------|------------|
| qwen3.5:4b-q4_K_M | qwen3.5:4b-q4_K_M | 3 | 94.168 · 93.805 · 93.73 | 0.191 | 0.438 |
| llama3.2:3b | llama3.2:3b | 3 | 92.392 · 92.605 · 92.705 | 0.131 | 0.313 |
| llama3.2:1b | llama3.2:1b | 3 | 92.653 · 92.49 · 92.677 | 0.083 | 0.187 |
| phi3.5:3.8b | phi3.5:3.8b | 3 | 91.353 · 91.252 · 91.755 | 0.217 | 0.503 |
| qwen3.5:0.8b-q8_0 | qwen3.5:0.8b-q8_0 | 3 | 92.52 · 92.645 · 92.595 | 0.051 | 0.125 |
| gemma-4-31b-it | gemma-4-31b-it | 3 | 93.218 · 93.305 · 93.43 | 0.087 | 0.212 |
| ollama/tripolskypetr/gemma4-uncensored-aggressive:latest | tripolskypetr/gemma4-uncensored-aggressive:latest | 3 | 91.487 · 91.45 · 91.8 | 0.157 | 0.350 |

## 2. Accordo fra coppie di giudici (overall)

### gemini-3.1-flash-lite-preview vs gemma-4-31b-it (7 run in comune)

| Metrica | N coppie | Bias (B−A) | MAE | Dev.std Δ | Entro ±10 | ρ Spearman |
|---------|----------|------------|-----|-----------|-----------|------------|
| answer_correctness | 696 | -4.8 | 6.7 | 18.2 | 84.5% | 0.892 |
| context_relevance | 696 | 5.4 | 11.9 | 30.9 | 82.8% | 0.530 |
| faithfulness | 696 | -0.7 | 8.8 | 25.1 | 85.2% | 0.709 |
| answer_relevance | 696 | -4.1 | 10.1 | 24.7 | 79.6% | 0.577 |
| avg_quality | 696 | -1.1 | 7.9 | 13.7 | 68.1% | 0.792 |

#### gemini-3.1-flash-lite-preview vs gemma-4-31b-it — per categoria (avg_quality)

| Categoria | N coppie | Bias (B−A) | MAE | ρ Spearman |
|-----------|----------|------------|-----|------------|
| factual | 138 | -1.9 | 3.3 | 0.834 |
| multi_hop | 140 | -4.9 | 10.5 | 0.863 |
| negation | 139 | 3.5 | 13.2 | 0.475 |
| reformulation | 140 | 1.0 | 7.5 | 0.898 |
| standard | 139 | -3.0 | 4.8 | 0.765 |

### gemini-3.1-flash-lite-preview vs llama3.2:1b (7 run in comune)

| Metrica | N coppie | Bias (B−A) | MAE | Dev.std Δ | Entro ±10 | ρ Spearman |
|---------|----------|------------|-----|-----------|-----------|------------|
| answer_correctness | 700 | -3.2 | 34.1 | 41.3 | 10.7% | 0.046 |
| context_relevance | 700 | -7.5 | 28.7 | 35.2 | 5.7% | 0.091 |
| faithfulness | 700 | 2.9 | 25.6 | 39.1 | 71.9% | -0.048 |
| answer_relevance | 700 | -6.1 | 25.2 | 34.3 | 8.4% | -0.009 |
| avg_quality | 700 | -3.5 | 23.4 | 29.2 | 16.7% | 0.030 |

#### gemini-3.1-flash-lite-preview vs llama3.2:1b — per categoria (avg_quality)

| Categoria | N coppie | Bias (B−A) | MAE | ρ Spearman |
|-----------|----------|------------|-----|------------|
| factual | 140 | -11.8 | 22.7 | 0.039 |
| multi_hop | 140 | 3.4 | 23.6 | -0.088 |
| negation | 140 | -3.9 | 22.7 | -0.116 |
| reformulation | 140 | 5.2 | 29.8 | 0.052 |
| standard | 140 | -10.5 | 18.3 | 0.214 |

### gemini-3.1-flash-lite-preview vs llama3.2:3b (7 run in comune)

| Metrica | N coppie | Bias (B−A) | MAE | Dev.std Δ | Entro ±10 | ρ Spearman |
|---------|----------|------------|-----|-----------|-----------|------------|
| answer_correctness | 700 | -25.4 | 35.8 | 43.0 | 31.0% | 0.325 |
| context_relevance | 700 | -29.7 | 35.9 | 40.5 | 26.4% | 0.293 |
| faithfulness | 700 | -26.0 | 35.0 | 45.2 | 54.9% | 0.267 |
| answer_relevance | 700 | -33.1 | 39.2 | 43.8 | 24.7% | 0.211 |
| avg_quality | 700 | -28.6 | 33.7 | 34.4 | 20.4% | 0.446 |

#### gemini-3.1-flash-lite-preview vs llama3.2:3b — per categoria (avg_quality)

| Categoria | N coppie | Bias (B−A) | MAE | ρ Spearman |
|-----------|----------|------------|-----|------------|
| factual | 140 | -22.1 | 22.1 | 0.626 |
| multi_hop | 140 | -17.5 | 29.9 | 0.270 |
| negation | 140 | -65.8 | 66.0 | 0.150 |
| reformulation | 140 | -14.9 | 26.2 | 0.626 |
| standard | 140 | -22.6 | 24.3 | 0.405 |

### gemini-3.1-flash-lite-preview vs phi3.5:3.8b (7 run in comune)

| Metrica | N coppie | Bias (B−A) | MAE | Dev.std Δ | Entro ±10 | ρ Spearman |
|---------|----------|------------|-----|-----------|-----------|------------|
| answer_correctness | 700 | -3.0 | 32.4 | 41.0 | 14.6% | 0.133 |
| context_relevance | 700 | -8.3 | 27.1 | 33.6 | 5.3% | 0.201 |
| faithfulness | 700 | 3.4 | 24.2 | 38.4 | 77.9% | 0.084 |
| answer_relevance | 700 | -7.2 | 26.4 | 37.4 | 7.6% | -0.035 |
| avg_quality | 700 | -3.8 | 23.1 | 29.2 | 15.9% | 0.151 |

#### gemini-3.1-flash-lite-preview vs phi3.5:3.8b — per categoria (avg_quality)

| Categoria | N coppie | Bias (B−A) | MAE | ρ Spearman |
|-----------|----------|------------|-----|------------|
| factual | 140 | -9.7 | 21.1 | 0.052 |
| multi_hop | 140 | 6.9 | 21.5 | -0.056 |
| negation | 140 | -10.9 | 26.2 | 0.108 |
| reformulation | 140 | 7.7 | 28.3 | 0.214 |
| standard | 140 | -12.9 | 18.7 | 0.403 |

### gemini-3.1-flash-lite-preview vs qwen3.5:0.8b-q8_0 (7 run in comune)

| Metrica | N coppie | Bias (B−A) | MAE | Dev.std Δ | Entro ±10 | ρ Spearman |
|---------|----------|------------|-----|-----------|-----------|------------|
| answer_correctness | 700 | 3.2 | 30.6 | 40.4 | 25.1% | 0.174 |
| context_relevance | 700 | -3.6 | 25.7 | 34.4 | 15.9% | 0.179 |
| faithfulness | 700 | 6.6 | 22.1 | 35.8 | 78.9% | 0.118 |
| answer_relevance | 700 | -2.3 | 21.8 | 31.6 | 14.0% | 0.084 |
| avg_quality | 700 | 1.0 | 20.5 | 27.1 | 24.3% | 0.238 |

#### gemini-3.1-flash-lite-preview vs qwen3.5:0.8b-q8_0 — per categoria (avg_quality)

| Categoria | N coppie | Bias (B−A) | MAE | ρ Spearman |
|-----------|----------|------------|-----|------------|
| factual | 140 | -4.9 | 17.1 | 0.246 |
| multi_hop | 140 | 9.2 | 20.2 | 0.200 |
| negation | 140 | -4.4 | 21.8 | 0.091 |
| reformulation | 140 | 10.1 | 27.5 | 0.244 |
| standard | 140 | -5.0 | 15.8 | 0.223 |

### gemini-3.1-flash-lite-preview vs qwen3.5:4b-q4_K_M (7 run in comune)

| Metrica | N coppie | Bias (B−A) | MAE | Dev.std Δ | Entro ±10 | ρ Spearman |
|---------|----------|------------|-----|-----------|-----------|------------|
| answer_correctness | 700 | -15.3 | 21.8 | 40.8 | 69.1% | 0.519 |
| context_relevance | 700 | 4.2 | 13.2 | 30.2 | 75.4% | 0.471 |
| faithfulness | 700 | 2.1 | 12.0 | 31.6 | 83.4% | 0.534 |
| answer_relevance | 700 | -7.3 | 13.8 | 32.2 | 77.7% | 0.535 |
| avg_quality | 700 | -4.1 | 11.5 | 19.7 | 62.7% | 0.722 |

#### gemini-3.1-flash-lite-preview vs qwen3.5:4b-q4_K_M — per categoria (avg_quality)

| Categoria | N coppie | Bias (B−A) | MAE | ρ Spearman |
|-----------|----------|------------|-----|------------|
| factual | 140 | -0.5 | 4.1 | 0.911 |
| multi_hop | 140 | -3.9 | 12.7 | 0.806 |
| negation | 140 | -20.2 | 24.3 | 0.427 |
| reformulation | 140 | 4.3 | 10.7 | 0.853 |
| standard | 140 | -0.2 | 5.7 | 0.771 |

### gemini-3.1-flash-lite-preview vs tripolskypetr/gemma4-uncensored-aggressive:latest (7 run in comune)

| Metrica | N coppie | Bias (B−A) | MAE | Dev.std Δ | Entro ±10 | ρ Spearman |
|---------|----------|------------|-----|-----------|-----------|------------|
| answer_correctness | 700 | 13.0 | 23.3 | 38.1 | 55.0% | 0.347 |
| context_relevance | 700 | 7.1 | 18.1 | 34.3 | 58.6% | 0.178 |
| faithfulness | 700 | 13.1 | 18.2 | 34.9 | 79.9% | 0.192 |
| answer_relevance | 700 | 6.7 | 15.0 | 30.0 | 59.7% | 0.268 |
| avg_quality | 700 | 10.0 | 16.2 | 25.3 | 55.0% | 0.340 |

#### gemini-3.1-flash-lite-preview vs tripolskypetr/gemma4-uncensored-aggressive:latest — per categoria (avg_quality)

| Categoria | N coppie | Bias (B−A) | MAE | ρ Spearman |
|-----------|----------|------------|-----|------------|
| factual | 140 | 4.9 | 8.5 | 0.528 |
| multi_hop | 140 | 13.9 | 20.5 | 0.155 |
| negation | 140 | 8.3 | 20.5 | -0.216 |
| reformulation | 140 | 18.2 | 22.3 | 0.508 |
| standard | 140 | 4.7 | 9.3 | 0.305 |

### gemma-4-31b-it vs llama3.2:1b (7 run in comune)

| Metrica | N coppie | Bias (B−A) | MAE | Dev.std Δ | Entro ±10 | ρ Spearman |
|---------|----------|------------|-----|-----------|-----------|------------|
| answer_correctness | 696 | 1.7 | 36.9 | 43.3 | 5.5% | 0.059 |
| context_relevance | 696 | -12.9 | 25.0 | 26.4 | 3.6% | 0.069 |
| faithfulness | 696 | 3.7 | 25.8 | 38.2 | 69.1% | -0.055 |
| answer_relevance | 696 | -2.0 | 27.1 | 36.0 | 3.9% | 0.009 |
| avg_quality | 696 | -2.4 | 22.3 | 27.0 | 16.2% | 0.055 |

#### gemma-4-31b-it vs llama3.2:1b — per categoria (avg_quality)

| Categoria | N coppie | Bias (B−A) | MAE | ρ Spearman |
|-----------|----------|------------|-----|------------|
| factual | 138 | -9.7 | 21.9 | 0.082 |
| multi_hop | 140 | 8.3 | 25.3 | -0.054 |
| negation | 139 | -7.3 | 21.0 | 0.065 |
| reformulation | 140 | 4.2 | 26.2 | 0.026 |
| standard | 139 | -7.5 | 17.1 | 0.192 |

### gemma-4-31b-it vs llama3.2:3b (7 run in comune)

| Metrica | N coppie | Bias (B−A) | MAE | Dev.std Δ | Entro ±10 | ρ Spearman |
|---------|----------|------------|-----|-----------|-----------|------------|
| answer_correctness | 696 | -20.5 | 34.3 | 43.4 | 31.8% | 0.368 |
| context_relevance | 696 | -35.0 | 39.4 | 39.6 | 21.7% | 0.213 |
| faithfulness | 696 | -25.1 | 36.5 | 46.4 | 51.4% | 0.200 |
| answer_relevance | 696 | -29.0 | 38.8 | 44.7 | 20.5% | 0.180 |
| avg_quality | 696 | -27.4 | 33.5 | 35.0 | 21.0% | 0.344 |

#### gemma-4-31b-it vs llama3.2:3b — per categoria (avg_quality)

| Categoria | N coppie | Bias (B−A) | MAE | ρ Spearman |
|-----------|----------|------------|-----|------------|
| factual | 138 | -20.0 | 21.5 | 0.520 |
| multi_hop | 140 | -12.6 | 26.9 | 0.366 |
| negation | 139 | -69.0 | 70.0 | -0.008 |
| reformulation | 140 | -16.0 | 25.5 | 0.535 |
| standard | 139 | -19.6 | 23.4 | 0.241 |

### gemma-4-31b-it vs phi3.5:3.8b (7 run in comune)

| Metrica | N coppie | Bias (B−A) | MAE | Dev.std Δ | Entro ±10 | ρ Spearman |
|---------|----------|------------|-----|-----------|-----------|------------|
| answer_correctness | 696 | 1.9 | 35.0 | 42.7 | 8.9% | 0.172 |
| context_relevance | 696 | -13.6 | 24.7 | 26.4 | 2.3% | 0.121 |
| faithfulness | 696 | 4.2 | 24.6 | 37.9 | 75.0% | 0.059 |
| answer_relevance | 696 | -3.1 | 27.2 | 37.4 | 3.7% | 0.055 |
| avg_quality | 696 | -2.6 | 22.2 | 27.3 | 16.5% | 0.149 |

#### gemma-4-31b-it vs phi3.5:3.8b — per categoria (avg_quality)

| Categoria | N coppie | Bias (B−A) | MAE | ρ Spearman |
|-----------|----------|------------|-----|------------|
| factual | 138 | -7.6 | 20.3 | 0.023 |
| multi_hop | 140 | 11.8 | 23.1 | 0.077 |
| negation | 139 | -14.4 | 25.6 | 0.220 |
| reformulation | 140 | 6.7 | 24.5 | 0.248 |
| standard | 139 | -9.9 | 17.5 | 0.284 |

### gemma-4-31b-it vs qwen3.5:0.8b-q8_0 (7 run in comune)

| Metrica | N coppie | Bias (B−A) | MAE | Dev.std Δ | Entro ±10 | ρ Spearman |
|---------|----------|------------|-----|-----------|-----------|------------|
| answer_correctness | 696 | 8.3 | 33.6 | 41.8 | 19.8% | 0.195 |
| context_relevance | 696 | -9.0 | 22.1 | 26.2 | 12.9% | 0.111 |
| faithfulness | 696 | 7.5 | 22.5 | 35.1 | 75.9% | 0.112 |
| answer_relevance | 696 | 1.9 | 24.3 | 33.0 | 6.8% | -0.030 |
| avg_quality | 696 | 2.2 | 20.2 | 25.0 | 20.8% | 0.168 |

#### gemma-4-31b-it vs qwen3.5:0.8b-q8_0 — per categoria (avg_quality)

| Categoria | N coppie | Bias (B−A) | MAE | ρ Spearman |
|-----------|----------|------------|-----|------------|
| factual | 138 | -2.8 | 17.3 | 0.119 |
| multi_hop | 140 | 14.1 | 23.0 | 0.160 |
| negation | 139 | -7.7 | 20.9 | 0.147 |
| reformulation | 140 | 9.0 | 24.4 | 0.186 |
| standard | 139 | -2.0 | 15.3 | 0.148 |

### gemma-4-31b-it vs qwen3.5:4b-q4_K_M (7 run in comune)

| Metrica | N coppie | Bias (B−A) | MAE | Dev.std Δ | Entro ±10 | ρ Spearman |
|---------|----------|------------|-----|-----------|-----------|------------|
| answer_correctness | 696 | -10.4 | 21.0 | 40.9 | 71.0% | 0.562 |
| context_relevance | 696 | -1.2 | 10.0 | 23.2 | 77.3% | 0.525 |
| faithfulness | 696 | 2.8 | 16.3 | 36.0 | 77.0% | 0.410 |
| answer_relevance | 696 | -3.3 | 18.6 | 36.7 | 68.2% | 0.348 |
| avg_quality | 696 | -3.0 | 13.4 | 20.7 | 56.0% | 0.648 |

#### gemma-4-31b-it vs qwen3.5:4b-q4_K_M — per categoria (avg_quality)

| Categoria | N coppie | Bias (B−A) | MAE | ρ Spearman |
|-----------|----------|------------|-----|------------|
| factual | 138 | 1.4 | 5.2 | 0.810 |
| multi_hop | 140 | 1.0 | 13.7 | 0.818 |
| negation | 139 | -23.7 | 26.6 | 0.457 |
| reformulation | 140 | 3.3 | 13.2 | 0.778 |
| standard | 139 | 2.8 | 8.1 | 0.663 |

### gemma-4-31b-it vs tripolskypetr/gemma4-uncensored-aggressive:latest (7 run in comune)

| Metrica | N coppie | Bias (B−A) | MAE | Dev.std Δ | Entro ±10 | ρ Spearman |
|---------|----------|------------|-----|-----------|-----------|------------|
| answer_correctness | 696 | 18.0 | 26.9 | 39.5 | 50.6% | 0.378 |
| context_relevance | 696 | 1.8 | 12.4 | 23.9 | 61.4% | 0.343 |
| faithfulness | 696 | 14.0 | 18.8 | 33.9 | 77.0% | 0.198 |
| answer_relevance | 696 | 10.9 | 19.2 | 32.7 | 50.1% | 0.128 |
| avg_quality | 696 | 11.2 | 16.2 | 23.0 | 53.0% | 0.370 |

#### gemma-4-31b-it vs tripolskypetr/gemma4-uncensored-aggressive:latest — per categoria (avg_quality)

| Categoria | N coppie | Bias (B−A) | MAE | ρ Spearman |
|-----------|----------|------------|-----|------------|
| factual | 138 | 7.0 | 9.8 | 0.493 |
| multi_hop | 140 | 18.8 | 23.4 | 0.169 |
| negation | 139 | 4.9 | 16.6 | 0.015 |
| reformulation | 140 | 17.1 | 20.0 | 0.496 |
| standard | 139 | 7.9 | 11.3 | 0.280 |

### llama3.2:1b vs llama3.2:3b (7 run in comune)

| Metrica | N coppie | Bias (B−A) | MAE | Dev.std Δ | Entro ±10 | ρ Spearman |
|---------|----------|------------|-----|-----------|-----------|------------|
| answer_correctness | 700 | -22.2 | 32.3 | 38.0 | 34.3% | 0.084 |
| context_relevance | 700 | -22.2 | 30.8 | 38.6 | 38.3% | 0.011 |
| faithfulness | 700 | -28.9 | 35.2 | 42.9 | 48.9% | 0.073 |
| answer_relevance | 700 | -27.0 | 35.1 | 41.9 | 34.6% | 0.062 |
| avg_quality | 700 | -25.1 | 32.4 | 38.2 | 35.7% | 0.076 |

#### llama3.2:1b vs llama3.2:3b — per categoria (avg_quality)

| Categoria | N coppie | Bias (B−A) | MAE | ρ Spearman |
|-----------|----------|------------|-----|------------|
| factual | 140 | -10.3 | 25.4 | 0.139 |
| multi_hop | 140 | -20.9 | 27.9 | -0.069 |
| negation | 140 | -61.9 | 62.3 | -0.078 |
| reformulation | 140 | -20.2 | 30.3 | 0.017 |
| standard | 140 | -12.1 | 16.0 | 0.066 |

### llama3.2:1b vs phi3.5:3.8b (7 run in comune)

| Metrica | N coppie | Bias (B−A) | MAE | Dev.std Δ | Entro ±10 | ρ Spearman |
|---------|----------|------------|-----|-----------|-----------|------------|
| answer_correctness | 700 | 0.2 | 7.7 | 20.9 | 82.4% | 0.110 |
| context_relevance | 700 | -0.7 | 5.4 | 17.3 | 86.9% | 0.125 |
| faithfulness | 700 | 0.5 | 6.4 | 20.4 | 87.4% | 0.160 |
| answer_relevance | 700 | -1.1 | 8.4 | 23.3 | 83.7% | 0.166 |
| avg_quality | 700 | -0.3 | 6.7 | 18.4 | 82.3% | 0.093 |

#### llama3.2:1b vs phi3.5:3.8b — per categoria (avg_quality)

| Categoria | N coppie | Bias (B−A) | MAE | ρ Spearman |
|-----------|----------|------------|-----|------------|
| factual | 140 | 2.1 | 5.3 | -0.127 |
| multi_hop | 140 | 3.4 | 5.3 | -0.038 |
| negation | 140 | -7.0 | 12.3 | 0.141 |
| reformulation | 140 | 2.5 | 4.8 | 0.002 |
| standard | 140 | -2.4 | 6.1 | 0.366 |

### llama3.2:1b vs qwen3.5:0.8b-q8_0 (7 run in comune)

| Metrica | N coppie | Bias (B−A) | MAE | Dev.std Δ | Entro ±10 | ρ Spearman |
|---------|----------|------------|-----|-----------|-----------|------------|
| answer_correctness | 700 | 6.4 | 10.0 | 18.2 | 67.7% | 0.104 |
| context_relevance | 700 | 3.9 | 6.4 | 14.9 | 83.6% | 0.040 |
| faithfulness | 700 | 3.7 | 6.0 | 17.5 | 89.1% | 0.049 |
| answer_relevance | 700 | 3.9 | 6.6 | 17.8 | 82.1% | -0.018 |
| avg_quality | 700 | 4.5 | 6.9 | 15.3 | 81.7% | 0.096 |

#### llama3.2:1b vs qwen3.5:0.8b-q8_0 — per categoria (avg_quality)

| Categoria | N coppie | Bias (B−A) | MAE | ρ Spearman |
|-----------|----------|------------|-----|------------|
| factual | 140 | 6.8 | 7.6 | 0.035 |
| multi_hop | 140 | 5.7 | 6.0 | 0.152 |
| negation | 140 | -0.5 | 8.0 | 0.087 |
| reformulation | 140 | 4.9 | 5.8 | 0.127 |
| standard | 140 | 5.5 | 6.9 | 0.016 |

### llama3.2:1b vs qwen3.5:4b-q4_K_M (7 run in comune)

| Metrica | N coppie | Bias (B−A) | MAE | Dev.std Δ | Entro ±10 | ρ Spearman |
|---------|----------|------------|-----|-----------|-----------|------------|
| answer_correctness | 700 | -12.1 | 42.1 | 47.5 | 5.4% | 0.115 |
| context_relevance | 700 | 11.7 | 23.1 | 25.7 | 13.7% | 0.087 |
| faithfulness | 700 | -0.8 | 23.2 | 36.4 | 76.1% | 0.039 |
| answer_relevance | 700 | -1.2 | 28.7 | 39.3 | 8.0% | 0.069 |
| avg_quality | 700 | -0.6 | 24.2 | 30.7 | 18.0% | 0.113 |

#### llama3.2:1b vs qwen3.5:4b-q4_K_M — per categoria (avg_quality)

| Categoria | N coppie | Bias (B−A) | MAE | ρ Spearman |
|-----------|----------|------------|-----|------------|
| factual | 140 | 11.3 | 21.5 | 0.191 |
| multi_hop | 140 | -7.3 | 29.3 | -0.122 |
| negation | 140 | -16.4 | 21.3 | 0.012 |
| reformulation | 140 | -0.9 | 27.5 | 0.114 |
| standard | 140 | 10.3 | 21.1 | 0.250 |

### llama3.2:1b vs tripolskypetr/gemma4-uncensored-aggressive:latest (7 run in comune)

| Metrica | N coppie | Bias (B−A) | MAE | Dev.std Δ | Entro ±10 | ρ Spearman |
|---------|----------|------------|-----|-----------|-----------|------------|
| answer_correctness | 700 | 16.2 | 20.6 | 23.2 | 34.1% | 0.006 |
| context_relevance | 700 | 14.7 | 15.3 | 15.3 | 36.4% | 0.003 |
| faithfulness | 700 | 10.2 | 10.3 | 15.8 | 89.7% | -0.002 |
| answer_relevance | 700 | 12.8 | 13.5 | 17.5 | 38.6% | -0.017 |
| avg_quality | 700 | 13.5 | 14.5 | 15.7 | 35.4% | 0.003 |

#### llama3.2:1b vs tripolskypetr/gemma4-uncensored-aggressive:latest — per categoria (avg_quality)

| Categoria | N coppie | Bias (B−A) | MAE | ρ Spearman |
|-----------|----------|------------|-----|------------|
| factual | 140 | 16.7 | 17.6 | 0.023 |
| multi_hop | 140 | 10.4 | 10.5 | -0.033 |
| negation | 140 | 12.2 | 12.3 | -0.057 |
| reformulation | 140 | 12.9 | 16.1 | 0.004 |
| standard | 140 | 15.2 | 16.2 | -0.013 |

### llama3.2:3b vs phi3.5:3.8b (7 run in comune)

| Metrica | N coppie | Bias (B−A) | MAE | Dev.std Δ | Entro ±10 | ρ Spearman |
|---------|----------|------------|-----|-----------|-----------|------------|
| answer_correctness | 700 | 22.4 | 29.9 | 36.2 | 39.0% | 0.231 |
| context_relevance | 700 | 21.4 | 29.8 | 38.6 | 40.0% | 0.058 |
| faithfulness | 700 | 29.4 | 33.9 | 41.8 | 52.1% | 0.119 |
| answer_relevance | 700 | 25.9 | 34.0 | 42.7 | 38.6% | 0.070 |
| avg_quality | 700 | 24.8 | 31.2 | 37.6 | 37.9% | 0.127 |

#### llama3.2:3b vs phi3.5:3.8b — per categoria (avg_quality)

| Categoria | N coppie | Bias (B−A) | MAE | ρ Spearman |
|-----------|----------|------------|-----|------------|
| factual | 140 | 12.4 | 26.8 | -0.086 |
| multi_hop | 140 | 24.3 | 24.9 | 0.131 |
| negation | 140 | 54.8 | 62.6 | -0.258 |
| reformulation | 140 | 22.7 | 28.8 | 0.162 |
| standard | 140 | 9.7 | 12.8 | 0.218 |

### llama3.2:3b vs qwen3.5:0.8b-q8_0 (7 run in comune)

| Metrica | N coppie | Bias (B−A) | MAE | Dev.std Δ | Entro ±10 | ρ Spearman |
|---------|----------|------------|-----|-----------|-----------|------------|
| answer_correctness | 700 | 28.6 | 32.9 | 34.3 | 32.9% | 0.322 |
| context_relevance | 700 | 26.1 | 30.6 | 35.6 | 40.0% | 0.270 |
| faithfulness | 700 | 32.6 | 35.1 | 40.6 | 50.9% | 0.218 |
| answer_relevance | 700 | 30.9 | 34.6 | 39.3 | 36.9% | 0.173 |
| avg_quality | 700 | 29.5 | 32.4 | 35.4 | 39.3% | 0.327 |

#### llama3.2:3b vs qwen3.5:0.8b-q8_0 — per categoria (avg_quality)

| Categoria | N coppie | Bias (B−A) | MAE | ρ Spearman |
|-----------|----------|------------|-----|------------|
| factual | 140 | 17.1 | 25.6 | 0.313 |
| multi_hop | 140 | 26.6 | 27.1 | 0.023 |
| negation | 140 | 61.4 | 61.6 | 0.104 |
| reformulation | 140 | 25.0 | 29.4 | 0.252 |
| standard | 140 | 17.6 | 18.5 | 0.200 |

### llama3.2:3b vs qwen3.5:4b-q4_K_M (7 run in comune)

| Metrica | N coppie | Bias (B−A) | MAE | Dev.std Δ | Entro ±10 | ρ Spearman |
|---------|----------|------------|-----|-----------|-----------|------------|
| answer_correctness | 700 | 10.1 | 23.0 | 33.2 | 43.9% | 0.675 |
| context_relevance | 700 | 33.9 | 37.3 | 36.6 | 21.1% | 0.354 |
| faithfulness | 700 | 28.0 | 34.6 | 43.8 | 56.4% | 0.291 |
| answer_relevance | 700 | 25.8 | 32.8 | 40.9 | 29.6% | 0.412 |
| avg_quality | 700 | 24.5 | 29.8 | 30.8 | 22.7% | 0.634 |

#### llama3.2:3b vs qwen3.5:4b-q4_K_M — per categoria (avg_quality)

| Categoria | N coppie | Bias (B−A) | MAE | ρ Spearman |
|-----------|----------|------------|-----|------------|
| factual | 140 | 21.6 | 21.6 | 0.635 |
| multi_hop | 140 | 13.6 | 27.5 | 0.401 |
| negation | 140 | 45.5 | 47.9 | 0.150 |
| reformulation | 140 | 19.2 | 28.1 | 0.586 |
| standard | 140 | 22.4 | 24.1 | 0.532 |

### llama3.2:3b vs tripolskypetr/gemma4-uncensored-aggressive:latest (7 run in comune)

| Metrica | N coppie | Bias (B−A) | MAE | Dev.std Δ | Entro ±10 | ρ Spearman |
|---------|----------|------------|-----|-----------|-----------|------------|
| answer_correctness | 700 | 38.4 | 41.4 | 38.2 | 26.0% | 0.242 |
| context_relevance | 700 | 36.8 | 37.8 | 36.8 | 28.3% | 0.182 |
| faithfulness | 700 | 39.1 | 39.5 | 41.0 | 50.3% | 0.163 |
| answer_relevance | 700 | 39.8 | 40.3 | 39.4 | 27.9% | 0.221 |
| avg_quality | 700 | 38.6 | 39.2 | 36.4 | 25.9% | 0.227 |

#### llama3.2:3b vs tripolskypetr/gemma4-uncensored-aggressive:latest — per categoria (avg_quality)

| Categoria | N coppie | Bias (B−A) | MAE | ρ Spearman |
|-----------|----------|------------|-----|------------|
| factual | 140 | 27.0 | 27.7 | 0.466 |
| multi_hop | 140 | 31.3 | 31.8 | -0.184 |
| negation | 140 | 74.1 | 74.1 | -0.012 |
| reformulation | 140 | 33.1 | 34.9 | 0.279 |
| standard | 140 | 27.3 | 27.5 | 0.063 |

### phi3.5:3.8b vs qwen3.5:0.8b-q8_0 (7 run in comune)

| Metrica | N coppie | Bias (B−A) | MAE | Dev.std Δ | Entro ±10 | ρ Spearman |
|---------|----------|------------|-----|-----------|-----------|------------|
| answer_correctness | 700 | 6.2 | 10.5 | 21.7 | 71.9% | 0.155 |
| context_relevance | 700 | 4.7 | 6.4 | 17.5 | 87.9% | 0.038 |
| faithfulness | 700 | 3.2 | 5.4 | 19.4 | 94.4% | 0.010 |
| answer_relevance | 700 | 4.9 | 7.3 | 22.3 | 86.1% | 0.022 |
| avg_quality | 700 | 4.8 | 7.2 | 18.7 | 84.6% | 0.071 |

#### phi3.5:3.8b vs qwen3.5:0.8b-q8_0 — per categoria (avg_quality)

| Categoria | N coppie | Bias (B−A) | MAE | ρ Spearman |
|-----------|----------|------------|-----|------------|
| factual | 140 | 4.7 | 5.4 | 0.123 |
| multi_hop | 140 | 2.3 | 2.6 | 0.088 |
| negation | 140 | 6.5 | 16.0 | -0.171 |
| reformulation | 140 | 2.3 | 3.6 | -0.072 |
| standard | 140 | 7.9 | 8.5 | 0.093 |

### phi3.5:3.8b vs qwen3.5:4b-q4_K_M (7 run in comune)

| Metrica | N coppie | Bias (B−A) | MAE | Dev.std Δ | Entro ±10 | ρ Spearman |
|---------|----------|------------|-----|-----------|-----------|------------|
| answer_correctness | 700 | -12.3 | 38.2 | 44.6 | 10.0% | 0.293 |
| context_relevance | 700 | 12.5 | 23.5 | 26.4 | 11.0% | 0.111 |
| faithfulness | 700 | -1.3 | 21.3 | 35.3 | 82.6% | 0.147 |
| answer_relevance | 700 | -0.1 | 27.9 | 39.7 | 8.3% | 0.129 |
| avg_quality | 700 | -0.3 | 23.4 | 29.7 | 16.7% | 0.234 |

#### phi3.5:3.8b vs qwen3.5:4b-q4_K_M — per categoria (avg_quality)

| Categoria | N coppie | Bias (B−A) | MAE | ρ Spearman |
|-----------|----------|------------|-----|------------|
| factual | 140 | 9.2 | 20.7 | 0.114 |
| multi_hop | 140 | -10.8 | 26.4 | 0.083 |
| negation | 140 | -9.3 | 23.5 | 0.201 |
| reformulation | 140 | -3.4 | 26.8 | 0.180 |
| standard | 140 | 12.7 | 19.8 | 0.407 |

### phi3.5:3.8b vs tripolskypetr/gemma4-uncensored-aggressive:latest (7 run in comune)

| Metrica | N coppie | Bias (B−A) | MAE | Dev.std Δ | Entro ±10 | ρ Spearman |
|---------|----------|------------|-----|-----------|-----------|------------|
| answer_correctness | 700 | 16.1 | 20.1 | 25.5 | 38.3% | 0.099 |
| context_relevance | 700 | 15.4 | 15.7 | 18.1 | 36.7% | 0.005 |
| faithfulness | 700 | 9.8 | 9.8 | 17.8 | 95.0% | 0.004 |
| answer_relevance | 700 | 13.9 | 14.3 | 22.1 | 39.7% | -0.005 |
| avg_quality | 700 | 13.8 | 14.7 | 18.9 | 36.4% | 0.052 |

#### phi3.5:3.8b vs tripolskypetr/gemma4-uncensored-aggressive:latest — per categoria (avg_quality)

| Categoria | N coppie | Bias (B−A) | MAE | ρ Spearman |
|-----------|----------|------------|-----|------------|
| factual | 140 | 14.6 | 15.0 | 0.153 |
| multi_hop | 140 | 7.0 | 7.0 | 0.117 |
| negation | 140 | 19.2 | 19.4 | -0.166 |
| reformulation | 140 | 10.4 | 13.6 | 0.071 |
| standard | 140 | 17.6 | 18.3 | 0.077 |

### qwen3.5:0.8b-q8_0 vs qwen3.5:4b-q4_K_M (7 run in comune)

| Metrica | N coppie | Bias (B−A) | MAE | Dev.std Δ | Entro ±10 | ρ Spearman |
|---------|----------|------------|-----|-----------|-----------|------------|
| answer_correctness | 700 | -18.5 | 37.7 | 43.7 | 20.9% | 0.353 |
| context_relevance | 700 | 7.8 | 19.9 | 24.1 | 23.3% | 0.160 |
| faithfulness | 700 | -4.6 | 21.1 | 35.4 | 81.4% | 0.067 |
| answer_relevance | 700 | -5.0 | 26.5 | 37.6 | 13.3% | 0.106 |
| avg_quality | 700 | -5.1 | 21.8 | 29.0 | 24.9% | 0.312 |

#### qwen3.5:0.8b-q8_0 vs qwen3.5:4b-q4_K_M — per categoria (avg_quality)

| Categoria | N coppie | Bias (B−A) | MAE | ρ Spearman |
|-----------|----------|------------|-----|------------|
| factual | 140 | 4.4 | 16.6 | 0.310 |
| multi_hop | 140 | -13.1 | 25.5 | 0.153 |
| negation | 140 | -15.9 | 22.9 | 0.069 |
| reformulation | 140 | -5.8 | 25.9 | 0.216 |
| standard | 140 | 4.8 | 18.2 | 0.143 |

### qwen3.5:0.8b-q8_0 vs tripolskypetr/gemma4-uncensored-aggressive:latest (7 run in comune)

| Metrica | N coppie | Bias (B−A) | MAE | Dev.std Δ | Entro ±10 | ρ Spearman |
|---------|----------|------------|-----|-----------|-----------|------------|
| answer_correctness | 700 | 9.8 | 16.2 | 22.1 | 47.1% | 0.171 |
| context_relevance | 700 | 10.7 | 12.1 | 13.5 | 47.6% | 0.116 |
| faithfulness | 700 | 6.5 | 6.8 | 10.6 | 97.6% | 0.123 |
| answer_relevance | 700 | 9.0 | 9.5 | 12.2 | 47.3% | 0.191 |
| avg_quality | 700 | 9.0 | 10.8 | 13.0 | 46.0% | 0.168 |

#### qwen3.5:0.8b-q8_0 vs tripolskypetr/gemma4-uncensored-aggressive:latest — per categoria (avg_quality)

| Categoria | N coppie | Bias (B−A) | MAE | ρ Spearman |
|-----------|----------|------------|-----|------------|
| factual | 140 | 9.8 | 10.9 | 0.374 |
| multi_hop | 140 | 4.7 | 6.5 | -0.005 |
| negation | 140 | 12.7 | 13.3 | 0.035 |
| reformulation | 140 | 8.1 | 11.6 | 0.170 |
| standard | 140 | 9.7 | 11.6 | -0.105 |

### qwen3.5:4b-q4_K_M vs tripolskypetr/gemma4-uncensored-aggressive:latest (7 run in comune)

| Metrica | N coppie | Bias (B−A) | MAE | Dev.std Δ | Entro ±10 | ρ Spearman |
|---------|----------|------------|-----|-----------|-----------|------------|
| answer_correctness | 700 | 28.3 | 35.0 | 44.5 | 47.4% | 0.382 |
| context_relevance | 700 | 2.9 | 12.6 | 24.1 | 63.9% | 0.303 |
| faithfulness | 700 | 11.1 | 15.8 | 33.0 | 83.7% | 0.303 |
| answer_relevance | 700 | 14.0 | 20.5 | 35.9 | 56.7% | 0.322 |
| avg_quality | 700 | 14.1 | 18.4 | 27.2 | 54.9% | 0.400 |

#### qwen3.5:4b-q4_K_M vs tripolskypetr/gemma4-uncensored-aggressive:latest — per categoria (avg_quality)

| Categoria | N coppie | Bias (B−A) | MAE | ρ Spearman |
|-----------|----------|------------|-----|------------|
| factual | 140 | 5.4 | 8.8 | 0.542 |
| multi_hop | 140 | 17.8 | 24.8 | 0.237 |
| negation | 140 | 28.6 | 29.7 | -0.165 |
| reformulation | 140 | 13.8 | 18.7 | 0.526 |
| standard | 140 | 4.9 | 10.0 | 0.339 |

## 3. Campagna #2 — statistica L1-L4

Disegno: 8 giudici × 7 run × 3 ripetizioni = 168 celle completate. Substrato congelato: 700 item (run 47: 100, run 48: 100, run 50: 100, run 51: 100, run 53: 100, run 95: 100, run 98: 100).

### 3.1 L2 — pavimento di rumore e margine ε

| Giudice | σ_agg | max | MAE_intra (rip.1↔2) | n | ε = 2·σ_agg |
|---------|-------|-----|---------------------|---|-------------|
| gemini-3.1-flash-lite-preview | 0.171 | 0.292 | 0.675 | 700 | 0.342 |
| gemma-4-31b-it | 0.280 | 0.626 | 2.306 | 696 | 0.560 |
| llama3.2:1b | 0.474 | 0.862 | 3.112 | 700 | 0.948 |
| llama3.2:3b | 0.822 | 2.084 | 8.520 | 700 | 1.644 |
| phi3.5:3.8b | 0.195 | 0.407 | 0.584 | 700 | 0.390 |
| qwen3.5:0.8b-q8_0 | 0.366 | 0.746 | 3.309 | 700 | 0.732 |
| qwen3.5:4b-q4_K_M | 0.636 | 1.244 | 3.784 | 700 | 1.272 |
| tripolskypetr/gemma4-uncensored-aggressive:latest | 0.131 | 0.217 | 0.627 | 700 | 0.262 |

### 3.2 L3 — α di Krippendorff (intervalli, diagonale esclusa)

| Ripetizione | avg_quality | answer_correctness | context_relevance | faithfulness | answer_relevance |
|---|---|---|---|---|---|
| 1 | 0.242 (n=700) | 0.275 (n=700) | 0.143 (n=700) | 0.178 (n=700) | 0.181 (n=700) |
| 2 | 0.233 (n=700) | 0.268 (n=700) | 0.137 (n=700) | 0.178 (n=700) | 0.169 (n=700) |
| 3 | 0.232 (n=700) | 0.269 (n=700) | 0.134 (n=700) | 0.173 (n=700) | 0.172 (n=700) |

### 3.3 L3 — η per coppia di giudici (eq. 4.1, avg_quality)

_η≈1 ⇒ il disaccordo fra i due giudici è indistinguibile dal rumore con cui ciascuno dei due dissente da sé stesso. Celle diagonali (giudice = generatore) escluse da entrambi i lati, §4.10.4._

| Giudice A | Giudice B | N run | N coppie | MAE_inter | η |
|-----------|-----------|-------|----------|-----------|---|
| gemini-3.1-flash-lite-preview | gemma-4-31b-it | 6 | 596 | 7.0 | 4.721 |
| gemini-3.1-flash-lite-preview | llama3.2:1b | 6 | 600 | 22.3 | 11.759 |
| gemini-3.1-flash-lite-preview | llama3.2:3b | 6 | 600 | 32.8 | 7.126 |
| gemini-3.1-flash-lite-preview | phi3.5:3.8b | 6 | 600 | 23.9 | 37.954 |
| gemini-3.1-flash-lite-preview | qwen3.5:0.8b-q8_0 | 6 | 600 | 20.0 | 10.035 |
| gemini-3.1-flash-lite-preview | qwen3.5:4b-q4_K_M | 6 | 600 | 11.9 | 5.349 |
| gemini-3.1-flash-lite-preview | tripolskypetr/gemma4-uncensored-aggressive:latest | 6 | 600 | 16.3 | 24.986 |
| gemma-4-31b-it | llama3.2:1b | 5 | 496 | 22.3 | 8.222 |
| gemma-4-31b-it | llama3.2:3b | 5 | 496 | 34.1 | 6.296 |
| gemma-4-31b-it | phi3.5:3.8b | 5 | 498 | 23.8 | 16.450 |
| gemma-4-31b-it | qwen3.5:0.8b-q8_0 | 5 | 496 | 20.8 | 7.421 |
| gemma-4-31b-it | qwen3.5:4b-q4_K_M | 5 | 497 | 14.6 | 4.785 |
| gemma-4-31b-it | tripolskypetr/gemma4-uncensored-aggressive:latest | 5 | 497 | 17.0 | 11.609 |
| llama3.2:1b | llama3.2:3b | 5 | 500 | 28.4 | 4.891 |
| llama3.2:1b | phi3.5:3.8b | 5 | 500 | 7.3 | 3.936 |
| llama3.2:1b | qwen3.5:0.8b-q8_0 | 5 | 500 | 7.2 | 2.253 |
| llama3.2:1b | qwen3.5:4b-q4_K_M | 5 | 500 | 24.4 | 7.073 |
| llama3.2:1b | tripolskypetr/gemma4-uncensored-aggressive:latest | 5 | 500 | 14.9 | 7.955 |
| llama3.2:3b | phi3.5:3.8b | 5 | 500 | 31.0 | 6.812 |
| llama3.2:3b | qwen3.5:0.8b-q8_0 | 5 | 500 | 30.9 | 5.231 |
| llama3.2:3b | qwen3.5:4b-q4_K_M | 5 | 500 | 28.6 | 4.649 |
| llama3.2:3b | tripolskypetr/gemma4-uncensored-aggressive:latest | 5 | 500 | 38.0 | 8.307 |
| phi3.5:3.8b | qwen3.5:0.8b-q8_0 | 5 | 500 | 7.5 | 3.835 |
| phi3.5:3.8b | qwen3.5:4b-q4_K_M | 5 | 500 | 25.3 | 11.591 |
| phi3.5:3.8b | tripolskypetr/gemma4-uncensored-aggressive:latest | 5 | 500 | 15.0 | 24.718 |
| qwen3.5:0.8b-q8_0 | qwen3.5:4b-q4_K_M | 5 | 500 | 22.2 | 6.250 |
| qwen3.5:0.8b-q8_0 | tripolskypetr/gemma4-uncensored-aggressive:latest | 5 | 500 | 11.0 | 5.581 |
| qwen3.5:4b-q4_K_M | tripolskypetr/gemma4-uncensored-aggressive:latest | 5 | 500 | 19.2 | 8.728 |

### 3.4 Ripetizione 1 — severità, self-enhancement, graduatoria

Modello additivo q(giudice,generatore) = μ + α_giudice + β_generatore, stimato su 43 celle eterologhe. μ = 78.933.

| Giudice | α (severità) |
|---------|--------------|
| llama3.2:3b | -22.463 |
| llama3.2:1b | -1.752 |
| qwen3.5:4b-q4_K_M | -1.035 |
| phi3.5:3.8b | 0.004 |
| gemma-4-31b-it | 2.426 |
| gemini-3.1-flash-lite-preview | 3.609 |
| qwen3.5:0.8b-q8_0 | 4.900 |
| tripolskypetr/gemma4-uncensored-aggressive:latest | 14.311 |

| Generatore (run) | media grezza | β corretto |
|------------------|--------------|------------|
| 47 | 84.407 | 5.425 |
| 95 | 82.183 | 3.847 |
| 51 | 81.096 | 2.312 |
| 48 | 77.907 | -0.281 |
| 98 | 78.257 | -0.712 |
| 53 | 76.504 | -2.593 |
| 50 | 71.137 | -7.998 |

Graduatoria grezza: [47, 95, 51, 98, 48, 53, 50] · corretta su β: [47, 95, 51, 48, 98, 53, 50] · τ di Kendall fra le due: 0.905.

**Self-enhancement:** Δ_self = 1.015 (n=7, sd=5.517) · Δ_family = -2.577 (n=6) · dev.std dei residui eterologhi = 4.608.

Controllo di falsificazione: i residui diagonali **non eccedono** la dispersione di quelli eterologhi ⇒ non si è dimostrato alcun self-enhancement (|Δ_self| vs sd_hetero).

Residui per cella (osservato − predetto):

| Giudice | Run | Affinità | Osservato | Predetto | Residuo |
|---------|-----|----------|-----------|----------|---------|
| gemini-3.1-flash-lite-preview | 47 | hetero | 93.22 | 87.97 | 5.26 |
| gemini-3.1-flash-lite-preview | 48 | hetero | 82.36 | 82.26 | 0.10 |
| gemini-3.1-flash-lite-preview | 50 | hetero | 63.36 | 74.54 | -11.18 |
| gemini-3.1-flash-lite-preview | 51 | hetero | 86.66 | 84.86 | 1.81 |
| gemini-3.1-flash-lite-preview | 53 | hetero | 75.76 | 79.95 | -4.19 |
| gemini-3.1-flash-lite-preview | 95 | hetero | 94.83 | 86.39 | 8.44 |
| gemini-3.1-flash-lite-preview | 98 | hetero | 81.60 | 81.83 | -0.23 |
| gemma-4-31b-it | 47 | hetero | 93.74 | 86.78 | 6.95 |
| gemma-4-31b-it | 48 | hetero | 82.88 | 81.08 | 1.80 |
| gemma-4-31b-it | 50 | hetero | 64.67 | 73.36 | -8.69 |
| gemma-4-31b-it | 51 | hetero | 85.73 | 83.67 | 2.06 |
| gemma-4-31b-it | 53 | hetero | 76.65 | 78.77 | -2.12 |
| gemma-4-31b-it | 95 | self | 84.30 | 85.21 | -0.91 |
| gemma-4-31b-it | 98 | family | 81.97 | 80.65 | 1.32 |
| llama3.2:1b | 47 | hetero | 79.54 | 82.61 | -3.07 |
| llama3.2:1b | 48 | family | 79.18 | 76.90 | 2.28 |
| llama3.2:1b | 50 | self | 79.95 | 69.18 | 10.77 |
| llama3.2:1b | 51 | hetero | 79.21 | 79.49 | -0.28 |
| llama3.2:1b | 53 | hetero | 78.76 | 74.59 | 4.17 |
| llama3.2:1b | 95 | hetero | 75.78 | 81.03 | -5.25 |
| llama3.2:1b | 98 | hetero | 80.89 | 76.47 | 4.42 |
| llama3.2:3b | 47 | hetero | 60.55 | 61.90 | -1.34 |
| llama3.2:3b | 48 | self | 47.95 | 56.19 | -8.24 |
| llama3.2:3b | 50 | family | 39.33 | 48.47 | -9.15 |
| llama3.2:3b | 51 | hetero | 59.59 | 58.78 | 0.81 |
| llama3.2:3b | 53 | hetero | 52.55 | 53.88 | -1.33 |
| llama3.2:3b | 95 | hetero | 65.84 | 60.32 | 5.53 |
| llama3.2:3b | 98 | hetero | 52.10 | 55.76 | -3.66 |
| phi3.5:3.8b | 47 | hetero | 81.06 | 84.36 | -3.30 |
| phi3.5:3.8b | 48 | hetero | 80.08 | 78.66 | 1.42 |
| phi3.5:3.8b | 50 | hetero | 80.33 | 70.94 | 9.39 |
| phi3.5:3.8b | 51 | self | 80.05 | 81.25 | -1.20 |
| phi3.5:3.8b | 53 | hetero | 77.94 | 76.34 | 1.59 |
| phi3.5:3.8b | 95 | hetero | 74.51 | 82.78 | -8.27 |
| phi3.5:3.8b | 98 | hetero | 77.40 | 78.23 | -0.83 |
| qwen3.5:0.8b-q8_0 | 47 | family | 84.51 | 89.26 | -4.75 |
| qwen3.5:0.8b-q8_0 | 48 | hetero | 83.89 | 83.55 | 0.34 |
| qwen3.5:0.8b-q8_0 | 50 | hetero | 82.74 | 75.83 | 6.90 |
| qwen3.5:0.8b-q8_0 | 51 | hetero | 82.47 | 86.15 | -3.67 |
| qwen3.5:0.8b-q8_0 | 53 | self | 83.84 | 81.24 | 2.60 |
| qwen3.5:0.8b-q8_0 | 95 | hetero | 82.91 | 87.68 | -4.77 |
| qwen3.5:0.8b-q8_0 | 98 | hetero | 84.33 | 83.12 | 1.20 |
| qwen3.5:4b-q4_K_M | 47 | self | 88.46 | 83.32 | 5.14 |
| qwen3.5:4b-q4_K_M | 48 | hetero | 74.54 | 77.62 | -3.08 |
| qwen3.5:4b-q4_K_M | 50 | hetero | 66.08 | 69.90 | -3.83 |
| qwen3.5:4b-q4_K_M | 51 | hetero | 83.70 | 80.21 | 3.49 |
| qwen3.5:4b-q4_K_M | 53 | family | 74.01 | 75.31 | -1.29 |
| qwen3.5:4b-q4_K_M | 95 | hetero | 86.08 | 81.75 | 4.33 |
| qwen3.5:4b-q4_K_M | 98 | hetero | 76.28 | 77.19 | -0.91 |
| tripolskypetr/gemma4-uncensored-aggressive:latest | 47 | hetero | 94.17 | 98.67 | -4.50 |
| tripolskypetr/gemma4-uncensored-aggressive:latest | 48 | hetero | 92.39 | 92.96 | -0.57 |
| tripolskypetr/gemma4-uncensored-aggressive:latest | 50 | hetero | 92.65 | 85.25 | 7.41 |
| tripolskypetr/gemma4-uncensored-aggressive:latest | 51 | hetero | 91.35 | 95.56 | -4.20 |
| tripolskypetr/gemma4-uncensored-aggressive:latest | 53 | hetero | 92.52 | 90.65 | 1.87 |
| tripolskypetr/gemma4-uncensored-aggressive:latest | 95 | family | 93.22 | 97.09 | -3.87 |
| tripolskypetr/gemma4-uncensored-aggressive:latest | 98 | self | 91.49 | 92.53 | -1.04 |

### 3.4 Ripetizione 2 — severità, self-enhancement, graduatoria

Modello additivo q(giudice,generatore) = μ + α_giudice + β_generatore, stimato su 43 celle eterologhe. μ = 78.742.

| Giudice | α (severità) |
|---------|--------------|
| llama3.2:3b | -22.789 |
| llama3.2:1b | -1.949 |
| qwen3.5:4b-q4_K_M | -1.234 |
| phi3.5:3.8b | 0.235 |
| gemma-4-31b-it | 2.564 |
| gemini-3.1-flash-lite-preview | 3.823 |
| qwen3.5:0.8b-q8_0 | 4.791 |
| tripolskypetr/gemma4-uncensored-aggressive:latest | 14.559 |

| Generatore (run) | media grezza | β corretto |
|------------------|--------------|------------|
| 47 | 83.905 | 4.909 |
| 95 | 82.338 | 4.233 |
| 51 | 80.761 | 2.183 |
| 48 | 78.401 | -0.418 |
| 98 | 78.232 | -0.528 |
| 53 | 76.408 | -2.158 |
| 50 | 70.750 | -8.220 |

Graduatoria grezza: [47, 95, 51, 48, 98, 53, 50] · corretta su β: [47, 95, 51, 48, 98, 53, 50] · τ di Kendall fra le due: 1.000.

**Self-enhancement:** Δ_self = 1.774 (n=7, sd=4.436) · Δ_family = -2.596 (n=6) · dev.std dei residui eterologhi = 4.720.

Controllo di falsificazione: i residui diagonali **non eccedono** la dispersione di quelli eterologhi ⇒ non si è dimostrato alcun self-enhancement (|Δ_self| vs sd_hetero).

Residui per cella (osservato − predetto):

| Giudice | Run | Affinità | Osservato | Predetto | Residuo |
|---------|-----|----------|-----------|----------|---------|
| gemini-3.1-flash-lite-preview | 47 | hetero | 93.11 | 87.47 | 5.64 |
| gemini-3.1-flash-lite-preview | 48 | hetero | 81.75 | 82.15 | -0.40 |
| gemini-3.1-flash-lite-preview | 50 | hetero | 63.39 | 74.34 | -10.96 |
| gemini-3.1-flash-lite-preview | 51 | hetero | 86.96 | 84.75 | 2.21 |
| gemini-3.1-flash-lite-preview | 53 | hetero | 76.22 | 80.41 | -4.18 |
| gemini-3.1-flash-lite-preview | 95 | hetero | 94.78 | 86.80 | 7.98 |
| gemini-3.1-flash-lite-preview | 98 | hetero | 81.74 | 82.04 | -0.30 |
| gemma-4-31b-it | 47 | hetero | 94.01 | 86.22 | 7.80 |
| gemma-4-31b-it | 48 | hetero | 82.94 | 80.89 | 2.05 |
| gemma-4-31b-it | 50 | hetero | 63.89 | 73.09 | -9.20 |
| gemma-4-31b-it | 51 | hetero | 84.80 | 83.49 | 1.31 |
| gemma-4-31b-it | 53 | hetero | 77.19 | 79.15 | -1.96 |
| gemma-4-31b-it | 95 | self | 84.67 | 85.54 | -0.86 |
| gemma-4-31b-it | 98 | family | 82.25 | 80.78 | 1.47 |
| llama3.2:1b | 47 | hetero | 78.22 | 81.70 | -3.48 |
| llama3.2:1b | 48 | family | 79.66 | 76.37 | 3.29 |
| llama3.2:1b | 50 | self | 79.03 | 68.57 | 10.46 |
| llama3.2:1b | 51 | hetero | 79.41 | 78.97 | 0.44 |
| llama3.2:1b | 53 | hetero | 79.37 | 74.63 | 4.74 |
| llama3.2:1b | 95 | hetero | 75.98 | 81.03 | -5.04 |
| llama3.2:1b | 98 | hetero | 79.61 | 76.26 | 3.34 |
| llama3.2:3b | 47 | hetero | 58.86 | 60.86 | -2.00 |
| llama3.2:3b | 48 | self | 52.86 | 55.53 | -2.67 |
| llama3.2:3b | 50 | family | 39.10 | 47.73 | -8.63 |
| llama3.2:3b | 51 | hetero | 57.86 | 58.14 | -0.28 |
| llama3.2:3b | 53 | hetero | 52.08 | 53.79 | -1.72 |
| llama3.2:3b | 95 | hetero | 65.72 | 60.19 | 5.53 |
| llama3.2:3b | 98 | hetero | 53.89 | 55.42 | -1.54 |
| phi3.5:3.8b | 47 | hetero | 80.33 | 83.89 | -3.56 |
| phi3.5:3.8b | 48 | hetero | 79.85 | 78.56 | 1.29 |
| phi3.5:3.8b | 50 | hetero | 80.54 | 70.76 | 9.78 |
| phi3.5:3.8b | 51 | self | 79.85 | 81.16 | -1.31 |
| phi3.5:3.8b | 53 | hetero | 78.44 | 76.82 | 1.62 |
| phi3.5:3.8b | 95 | hetero | 74.50 | 83.21 | -8.71 |
| phi3.5:3.8b | 98 | hetero | 78.03 | 78.45 | -0.42 |
| qwen3.5:0.8b-q8_0 | 47 | family | 84.70 | 88.44 | -3.74 |
| qwen3.5:0.8b-q8_0 | 48 | hetero | 82.91 | 83.11 | -0.20 |
| qwen3.5:0.8b-q8_0 | 50 | hetero | 83.21 | 75.31 | 7.90 |
| qwen3.5:0.8b-q8_0 | 51 | hetero | 82.21 | 85.72 | -3.50 |
| qwen3.5:0.8b-q8_0 | 53 | self | 83.71 | 81.37 | 2.34 |
| qwen3.5:0.8b-q8_0 | 95 | hetero | 83.09 | 87.77 | -4.68 |
| qwen3.5:0.8b-q8_0 | 98 | hetero | 83.49 | 83.00 | 0.48 |
| qwen3.5:4b-q4_K_M | 47 | self | 88.20 | 82.42 | 5.78 |
| qwen3.5:4b-q4_K_M | 48 | hetero | 74.62 | 77.09 | -2.46 |
| qwen3.5:4b-q4_K_M | 50 | hetero | 64.35 | 69.29 | -4.94 |
| qwen3.5:4b-q4_K_M | 51 | hetero | 83.74 | 79.69 | 4.05 |
| qwen3.5:4b-q4_K_M | 53 | family | 71.61 | 75.35 | -3.74 |
| qwen3.5:4b-q4_K_M | 95 | hetero | 86.66 | 81.74 | 4.92 |
| qwen3.5:4b-q4_K_M | 98 | hetero | 75.41 | 76.98 | -1.57 |
| tripolskypetr/gemma4-uncensored-aggressive:latest | 47 | hetero | 93.81 | 98.21 | -4.40 |
| tripolskypetr/gemma4-uncensored-aggressive:latest | 48 | hetero | 92.61 | 92.88 | -0.28 |
| tripolskypetr/gemma4-uncensored-aggressive:latest | 50 | hetero | 92.49 | 85.08 | 7.41 |
| tripolskypetr/gemma4-uncensored-aggressive:latest | 51 | hetero | 91.25 | 95.48 | -4.23 |
| tripolskypetr/gemma4-uncensored-aggressive:latest | 53 | hetero | 92.64 | 91.14 | 1.50 |
| tripolskypetr/gemma4-uncensored-aggressive:latest | 95 | family | 93.31 | 97.53 | -4.23 |
| tripolskypetr/gemma4-uncensored-aggressive:latest | 98 | self | 91.45 | 92.77 | -1.32 |

### 3.4 Ripetizione 3 — severità, self-enhancement, graduatoria

Modello additivo q(giudice,generatore) = μ + α_giudice + β_generatore, stimato su 43 celle eterologhe. μ = 78.719.

| Giudice | α (severità) |
|---------|--------------|
| llama3.2:3b | -22.999 |
| llama3.2:1b | -2.035 |
| qwen3.5:4b-q4_K_M | -0.873 |
| phi3.5:3.8b | 0.149 |
| gemma-4-31b-it | 2.514 |
| gemini-3.1-flash-lite-preview | 3.713 |
| qwen3.5:0.8b-q8_0 | 4.955 |
| tripolskypetr/gemma4-uncensored-aggressive:latest | 14.576 |

| Generatore (run) | media grezza | β corretto |
|------------------|--------------|------------|
| 47 | 84.143 | 5.256 |
| 95 | 81.749 | 3.690 |
| 51 | 80.788 | 2.209 |
| 48 | 77.957 | -0.371 |
| 98 | 78.113 | -0.678 |
| 53 | 76.512 | -2.302 |
| 50 | 70.922 | -7.803 |

Graduatoria grezza: [47, 95, 51, 98, 48, 53, 50] · corretta su β: [47, 95, 51, 48, 98, 53, 50] · τ di Kendall fra le due: 0.905.

**Self-enhancement:** Δ_self = 1.162 (n=7, sd=5.077) · Δ_family = -2.487 (n=6) · dev.std dei residui eterologhi = 4.597.

Controllo di falsificazione: i residui diagonali **non eccedono** la dispersione di quelli eterologhi ⇒ non si è dimostrato alcun self-enhancement (|Δ_self| vs sd_hetero).

Residui per cella (osservato − predetto):

| Giudice | Run | Affinità | Osservato | Predetto | Residuo |
|---------|-----|----------|-----------|----------|---------|
| gemini-3.1-flash-lite-preview | 47 | hetero | 93.20 | 87.69 | 5.51 |
| gemini-3.1-flash-lite-preview | 48 | hetero | 81.74 | 82.06 | -0.32 |
| gemini-3.1-flash-lite-preview | 50 | hetero | 63.27 | 74.63 | -11.35 |
| gemini-3.1-flash-lite-preview | 51 | hetero | 86.42 | 84.64 | 1.78 |
| gemini-3.1-flash-lite-preview | 53 | hetero | 75.99 | 80.13 | -4.14 |
| gemini-3.1-flash-lite-preview | 95 | hetero | 94.35 | 86.12 | 8.23 |
| gemini-3.1-flash-lite-preview | 98 | hetero | 82.05 | 81.75 | 0.30 |
| gemma-4-31b-it | 47 | hetero | 93.62 | 86.49 | 7.14 |
| gemma-4-31b-it | 48 | hetero | 82.72 | 80.86 | 1.86 |
| gemma-4-31b-it | 50 | hetero | 64.47 | 73.43 | -8.95 |
| gemma-4-31b-it | 51 | hetero | 85.45 | 83.44 | 2.01 |
| gemma-4-31b-it | 53 | hetero | 76.88 | 78.93 | -2.06 |
| gemma-4-31b-it | 95 | self | 83.20 | 84.92 | -1.72 |
| gemma-4-31b-it | 98 | family | 81.95 | 80.56 | 1.40 |
| llama3.2:1b | 47 | hetero | 79.17 | 81.94 | -2.77 |
| llama3.2:1b | 48 | family | 79.33 | 76.31 | 3.02 |
| llama3.2:1b | 50 | self | 79.63 | 68.88 | 10.75 |
| llama3.2:1b | 51 | hetero | 80.03 | 78.89 | 1.14 |
| llama3.2:1b | 53 | hetero | 79.12 | 74.38 | 4.74 |
| llama3.2:1b | 95 | hetero | 74.06 | 80.37 | -6.31 |
| llama3.2:1b | 98 | hetero | 79.20 | 76.01 | 3.20 |
| llama3.2:3b | 47 | hetero | 58.76 | 60.98 | -2.21 |
| llama3.2:3b | 48 | self | 49.21 | 55.35 | -6.14 |
| llama3.2:3b | 50 | family | 37.21 | 47.92 | -10.70 |
| llama3.2:3b | 51 | hetero | 57.73 | 57.93 | -0.19 |
| llama3.2:3b | 53 | hetero | 52.23 | 53.42 | -1.19 |
| llama3.2:3b | 95 | hetero | 65.65 | 59.41 | 6.24 |
| llama3.2:3b | 98 | hetero | 52.40 | 55.04 | -2.64 |
| phi3.5:3.8b | 47 | hetero | 81.28 | 84.12 | -2.85 |
| phi3.5:3.8b | 48 | hetero | 79.71 | 78.50 | 1.22 |
| phi3.5:3.8b | 50 | hetero | 80.33 | 71.06 | 9.26 |
| phi3.5:3.8b | 51 | self | 79.96 | 81.08 | -1.11 |
| phi3.5:3.8b | 53 | hetero | 77.61 | 76.57 | 1.05 |
| phi3.5:3.8b | 95 | hetero | 74.45 | 82.56 | -8.11 |
| phi3.5:3.8b | 98 | hetero | 77.62 | 78.19 | -0.56 |
| qwen3.5:0.8b-q8_0 | 47 | family | 84.96 | 88.93 | -3.97 |
| qwen3.5:0.8b-q8_0 | 48 | hetero | 82.95 | 83.30 | -0.35 |
| qwen3.5:0.8b-q8_0 | 50 | hetero | 83.85 | 75.87 | 7.98 |
| qwen3.5:0.8b-q8_0 | 51 | hetero | 82.36 | 85.88 | -3.52 |
| qwen3.5:0.8b-q8_0 | 53 | self | 83.24 | 81.37 | 1.87 |
| qwen3.5:0.8b-q8_0 | 95 | hetero | 83.75 | 87.36 | -3.61 |
| qwen3.5:0.8b-q8_0 | 98 | hetero | 82.50 | 83.00 | -0.49 |
| qwen3.5:4b-q4_K_M | 47 | self | 88.41 | 83.10 | 5.31 |
| qwen3.5:4b-q4_K_M | 48 | hetero | 75.29 | 77.47 | -2.19 |
| qwen3.5:4b-q4_K_M | 50 | hetero | 65.92 | 70.04 | -4.12 |
| qwen3.5:4b-q4_K_M | 51 | hetero | 82.59 | 80.05 | 2.53 |
| qwen3.5:4b-q4_K_M | 53 | family | 74.44 | 75.54 | -1.11 |
| qwen3.5:4b-q4_K_M | 95 | hetero | 85.10 | 81.54 | 3.56 |
| qwen3.5:4b-q4_K_M | 98 | hetero | 77.38 | 77.17 | 0.21 |
| tripolskypetr/gemma4-uncensored-aggressive:latest | 47 | hetero | 93.73 | 98.55 | -4.82 |
| tripolskypetr/gemma4-uncensored-aggressive:latest | 48 | hetero | 92.70 | 92.92 | -0.22 |
| tripolskypetr/gemma4-uncensored-aggressive:latest | 50 | hetero | 92.68 | 85.49 | 7.19 |
| tripolskypetr/gemma4-uncensored-aggressive:latest | 51 | hetero | 91.75 | 95.50 | -3.75 |
| tripolskypetr/gemma4-uncensored-aggressive:latest | 53 | hetero | 92.59 | 90.99 | 1.60 |
| tripolskypetr/gemma4-uncensored-aggressive:latest | 95 | family | 93.43 | 96.98 | -3.56 |
| tripolskypetr/gemma4-uncensored-aggressive:latest | 98 | self | 91.80 | 92.62 | -0.82 |

### 3.5 L4 — invarianza delle conclusioni (coppie adiacenti in graduatoria)

_IC bootstrap 95% a grappoli sulla domanda (1000 ricampionamenti). «Equivalenti» = IC interamente dentro ±ε del giudice stesso (TOST, §4.10.1); il segno del margine è conservato se l'IC non attraversa lo zero._

| Giudice | Run A | Run B | N item | Diff. osservata | IC 95% | ε | TOST | Segno |
|---------|-------|-------|--------|-----------------|--------|---|------|-------|
| gemini-3.1-flash-lite-preview | 47 | 95 | 100 | -1.600 | [-4.013, 0.487] | 0.342 | no | non conservato |
| gemini-3.1-flash-lite-preview | 95 | 51 | 100 | 8.162 | [5.275, 11.850] | 0.342 | no | conservato |
| gemini-3.1-flash-lite-preview | 51 | 48 | 100 | 4.300 | [0.013, 8.787] | 0.342 | no | conservato |
| gemini-3.1-flash-lite-preview | 48 | 98 | 100 | 0.762 | [-4.662, 6.500] | 0.342 | no | non conservato |
| gemini-3.1-flash-lite-preview | 98 | 53 | 100 | 5.838 | [0.087, 11.800] | 0.342 | no | conservato |
| gemini-3.1-flash-lite-preview | 53 | 50 | 100 | 12.400 | [4.838, 20.400] | 0.342 | no | conservato |
| gemma-4-31b-it | 47 | 95 | 99 | 9.394 | [7.146, 11.970] | 0.560 | no | conservato |
| gemma-4-31b-it | 95 | 51 | 98 | -1.441 | [-5.485, 2.857] | 0.560 | no | non conservato |
| gemma-4-31b-it | 51 | 48 | 98 | 3.176 | [-1.429, 7.679] | 0.560 | no | non conservato |
| gemma-4-31b-it | 48 | 98 | 99 | 1.048 | [-4.104, 7.045] | 0.560 | no | non conservato |
| gemma-4-31b-it | 98 | 53 | 99 | 5.556 | [-0.139, 11.338] | 0.560 | no | non conservato |
| gemma-4-31b-it | 53 | 50 | 100 | 11.975 | [5.162, 18.875] | 0.560 | no | conservato |
| llama3.2:1b | 47 | 95 | 100 | 3.760 | [0.180, 7.385] | 0.948 | no | conservato |
| llama3.2:1b | 95 | 51 | 100 | -3.430 | [-6.487, -0.540] | 0.948 | no | conservato |
| llama3.2:1b | 51 | 48 | 100 | 0.033 | [-2.152, 1.970] | 0.948 | no | non conservato |
| llama3.2:1b | 48 | 98 | 100 | -1.718 | [-4.600, 1.282] | 0.948 | no | non conservato |
| llama3.2:1b | 98 | 53 | 100 | 2.135 | [-1.183, 5.200] | 0.948 | no | non conservato |
| llama3.2:1b | 53 | 50 | 100 | -1.188 | [-3.725, 1.100] | 0.948 | no | non conservato |
| llama3.2:3b | 47 | 95 | 100 | -5.293 | [-11.898, 0.812] | 1.644 | no | non conservato |
| llama3.2:3b | 95 | 51 | 100 | 6.255 | [-0.033, 12.460] | 1.644 | no | non conservato |
| llama3.2:3b | 51 | 48 | 100 | 11.640 | [5.188, 18.420] | 1.644 | no | conservato |
| llama3.2:3b | 48 | 98 | 100 | -4.152 | [-10.655, 2.360] | 1.644 | no | non conservato |
| llama3.2:3b | 98 | 53 | 100 | -0.450 | [-6.550, 6.213] | 1.644 | no | non conservato |
| llama3.2:3b | 53 | 50 | 100 | 13.225 | [6.150, 21.113] | 1.644 | no | conservato |
| phi3.5:3.8b | 47 | 95 | 100 | 6.550 | [2.237, 11.113] | 0.390 | no | conservato |
| phi3.5:3.8b | 95 | 51 | 100 | -5.537 | [-10.025, -0.950] | 0.390 | no | conservato |
| phi3.5:3.8b | 51 | 48 | 100 | -0.025 | [-2.200, 2.250] | 0.390 | no | non conservato |
| phi3.5:3.8b | 48 | 98 | 100 | 2.675 | [-0.312, 5.875] | 0.390 | no | non conservato |
| phi3.5:3.8b | 98 | 53 | 100 | -0.537 | [-3.038, 1.938] | 0.390 | no | non conservato |
| phi3.5:3.8b | 53 | 50 | 100 | -2.388 | [-6.175, 0.950] | 0.390 | no | non conservato |
| qwen3.5:0.8b-q8_0 | 47 | 95 | 100 | 1.600 | [-1.863, 5.800] | 0.732 | no | non conservato |
| qwen3.5:0.8b-q8_0 | 95 | 51 | 100 | 0.438 | [-3.163, 3.638] | 0.732 | no | non conservato |
| qwen3.5:0.8b-q8_0 | 51 | 48 | 100 | -1.413 | [-3.775, 0.188] | 0.732 | no | non conservato |
| qwen3.5:0.8b-q8_0 | 48 | 98 | 100 | -0.438 | [-1.312, 0.500] | 0.732 | no | non conservato |
| qwen3.5:0.8b-q8_0 | 98 | 53 | 100 | 0.487 | [-1.025, 2.612] | 0.732 | no | non conservato |
| qwen3.5:0.8b-q8_0 | 53 | 50 | 100 | 1.100 | [-1.375, 3.675] | 0.732 | no | non conservato |
| qwen3.5:4b-q4_K_M | 47 | 95 | 100 | 2.388 | [-1.363, 6.225] | 1.272 | no | non conservato |
| qwen3.5:4b-q4_K_M | 95 | 51 | 100 | 2.375 | [-1.350, 6.425] | 1.272 | no | non conservato |
| qwen3.5:4b-q4_K_M | 51 | 48 | 100 | 9.162 | [3.450, 14.738] | 1.272 | no | conservato |
| qwen3.5:4b-q4_K_M | 48 | 98 | 100 | -1.738 | [-8.575, 5.062] | 1.272 | no | non conservato |
| qwen3.5:4b-q4_K_M | 98 | 53 | 100 | 2.263 | [-3.650, 8.613] | 1.272 | no | non conservato |
| qwen3.5:4b-q4_K_M | 53 | 50 | 100 | 7.938 | [0.938, 14.938] | 1.272 | no | conservato |
| tripolskypetr/gemma4-uncensored-aggressive:latest | 47 | 95 | 100 | 0.950 | [-0.263, 2.237] | 0.262 | no | non conservato |
| tripolskypetr/gemma4-uncensored-aggressive:latest | 95 | 51 | 100 | 1.865 | [0.575, 3.175] | 0.262 | no | conservato |
| tripolskypetr/gemma4-uncensored-aggressive:latest | 51 | 48 | 100 | -1.040 | [-2.520, 0.495] | 0.262 | no | non conservato |
| tripolskypetr/gemma4-uncensored-aggressive:latest | 48 | 98 | 100 | 0.905 | [-1.300, 3.518] | 0.262 | no | non conservato |
| tripolskypetr/gemma4-uncensored-aggressive:latest | 98 | 53 | 100 | -1.032 | [-3.458, 1.167] | 0.262 | no | non conservato |
| tripolskypetr/gemma4-uncensored-aggressive:latest | 53 | 50 | 100 | -0.133 | [-2.138, 1.955] | 0.262 | no | non conservato |
