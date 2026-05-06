L’errore `AttributeError: 'sqlite3.Row' object has no attribute 'get'` si verifica perché stai chiamando il metodo `.get()` su un oggetto `sqlite3.Row`, che non lo supporta (supporta solo l’accesso per indice o per chiave con `row['colonna']`).

## Correzione rapida in `exporter.py`

Converti l’oggetto `Row` in dizionario subito dopo averlo recuperato, così puoi usare `.get()` tranquillamente.

Ecco il pezzo corretto della funzione `export_run_metrics` (righe interessate):

```python
def export_run_metrics(run_id: int, include_per_query: bool = True) -> dict:
    with get_db() as conn:
        run_row = conn.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
        if not run_row:
            raise ValueError(f"Run {run_id} not found")
        run = dict(run_row)   # <-- conversione a dict

        # ... resto del codice invariato ...
        agg = conn.execute(...).fetchone()
        # anche agg è una Row, ma supporta l'indicizzazione, non serve .get()
        # ma se vuoi usare .get() anche su agg, convertilo: agg = dict(agg)

        eval_agg = conn.execute(...).fetchone()
        # idem

        output = {
            "run_id": run_id,
            "run_name": run["name"],
            "created_at": run["created_at"],
            "status": run["status"],
            "rag_model": run["rag_model"],
            "embedding_model": run["embedding_model"],
            "top_k": run.get("top_k", 8),   # ora funziona
            # ...
        }
```

Se vuoi essere ancora più robusto, converti in dizionario anche `agg` e `eval_agg` prima di accedervi, anche se l’accesso con `agg["total_queries"]` è valido su `Row`. Ma per uniformità:

```python
agg = dict(conn.execute(...).fetchone())
eval_agg = dict(conn.execute(...).fetchone())
```

## Correzione completa della funzione

Ecco la versione definitiva di `export_run_metrics` con le conversioni:

```python
def export_run_metrics(run_id: int, include_per_query: bool = True) -> dict:
    with get_db() as conn:
        run_row = conn.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
        if not run_row:
            raise ValueError(f"Run {run_id} not found")
        run = dict(run_row)

        agg = dict(conn.execute("""
            SELECT
                COUNT(*) as total_queries,
                SUM(CASE WHEN status='success' THEN 1 ELSE 0 END) as success_count,
                AVG(latency_sec) as avg_latency_sec,
                AVG(output_token_count) as avg_output_tokens,
                SUM(output_token_count) as total_output_tokens
            FROM run_results WHERE run_id = ?
        """, (run_id,)).fetchone())

        eval_agg = dict(conn.execute("""
            SELECT
                AVG(answer_correctness) as avg_answer_correctness,
                AVG(context_relevance) as avg_context_relevance,
                AVG(faithfulness) as avg_faithfulness,
                AVG(answer_relevance) as avg_answer_relevance,
                COUNT(e.id) as eval_count
            FROM evaluations e
            JOIN run_results rr ON rr.id = e.result_id
            WHERE rr.run_id = ?
        """, (run_id,)).fetchone())

        output = {
            "run_id": run_id,
            "run_name": run["name"],
            "created_at": run["created_at"],
            "status": run["status"],
            "rag_model": run["rag_model"],
            "embedding_model": run["embedding_model"],
            "top_k": run.get("top_k", 8),
            "aggregate_metrics": {
                "total_queries": agg["total_queries"],
                "success_rate": agg["success_count"] / agg["total_queries"] if agg["total_queries"] else 0,
                "avg_latency_sec": round(agg["avg_latency_sec"] or 0, 3),
                "avg_output_tokens": round(agg["avg_output_tokens"] or 0, 1),
                "total_output_tokens": agg["total_output_tokens"] or 0,
                "avg_answer_correctness": round(eval_agg["avg_answer_correctness"] or 0, 3),
                "avg_context_relevance": round(eval_agg["avg_context_relevance"] or 0, 3),
                "avg_faithfulness": round(eval_agg["avg_faithfulness"] or 0, 3),
                "avg_answer_relevance": round(eval_agg["avg_answer_relevance"] or 0, 3),
                "evaluated_queries": eval_agg["eval_count"] or 0,
            }
        }

        if include_per_query:
            rows = conn.execute("""
                SELECT
                    rr.id, rr.query, rr.expected_answer, rr.generated_answer,
                    rr.latency_sec, rr.output_token_count, rr.status,
                    e.answer_correctness, e.context_relevance, e.faithfulness, e.answer_relevance
                FROM run_results rr
                LEFT JOIN evaluations e ON e.result_id = rr.id
                WHERE rr.run_id = ?
                ORDER BY rr.id
            """, (run_id,)).fetchall()

            output["per_query_metrics"] = [
                {
                    "query_id": r["id"],
                    "query": (r["query"][:200] + "…") if r["query"] and len(r["query"]) > 200 else r["query"],
                    "expected_answer": (r["expected_answer"][:200] + "…") if r["expected_answer"] and len(r["expected_answer"]) > 200 else r["expected_answer"],
                    "generated_answer": (r["generated_answer"][:200] + "…") if r["generated_answer"] and len(r["generated_answer"]) > 200 else r["generated_answer"],
                    "latency_sec": r["latency_sec"],
                    "output_token_count": r["output_token_count"],
                    "status": r["status"],
                    "answer_correctness": r["answer_correctness"],
                    "context_relevance": r["context_relevance"],
                    "faithfulness": r["faithfulness"],
                    "answer_relevance": r["answer_relevance"],
                }
                for r in rows
            ]

    return output
```

## Test

Dopo la correzione, sia l’export JSON che CSV funzioneranno senza errori. Se hai altre funzioni che usano `.get()` su oggetti `sqlite3.Row`, applica la stessa conversione a `dict()`.

Ora puoi chiamare l’endpoint `/export-metrics` con `format=json` o `csv` e ottenere dati puliti e pronti per l’analisi (anche con LLM).