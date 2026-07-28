from flask import Blueprint, jsonify, request, Response
from app.database import get_db
from app.services.exporter import export_run_json
from app.services.benchmark_report import build_html

bp = Blueprint('compare', __name__, url_prefix='/api/projects/<int:pid>/compare')


def _parse_version_map(data: dict) -> dict[int, int]:
    """Body opzionale `evaluation_version_ids`: mappa run_id -> evaluation_version_id
    (selettore giudice della vista Compare). Le chiavi JSON sono sempre stringhe."""
    raw = (data or {}).get('evaluation_version_ids') or {}
    try:
        return {int(k): int(v) for k, v in raw.items()}
    except (TypeError, ValueError, AttributeError):
        return {}


@bp.route('/runs', methods=['GET'])
def list_comparable_runs(pid):
    """Ritorna le run con evaluation completata per un progetto.

    `eval_count` conta solo la valutazione di default (baseline, altrimenti la
    più vecchia) — con più giudici per run, contare tutte le evaluation_versions
    indistintamente gonfierebbe il numero senza motivo.
    """
    with get_db() as db:
        rows = db.execute("""
            SELECT r.id, r.name, r.status, r.created_at,
                   r.endpoint as rag_endpoint, r.rag_model, r.embedding_model,
                   (SELECT COUNT(*) FROM evaluation_versions ev WHERE ev.run_id = r.id) as n_eval_versions,
                   COUNT(e.id) as eval_count
            FROM runs r
            LEFT JOIN run_results rr ON rr.run_id = r.id
            LEFT JOIN evaluations e
              ON e.result_id = rr.id
              AND e.evaluation_version_id = (
                SELECT ev.id FROM evaluation_versions ev WHERE ev.run_id = r.id
                ORDER BY ev.is_baseline DESC, ev.created_at ASC, ev.id ASC LIMIT 1
              )
            WHERE r.project_id = ?
              AND r.status IN ('evaluated', 'completed')
            GROUP BY r.id
            HAVING eval_count > 0
            ORDER BY r.created_at DESC
        """, (pid,)).fetchall()
    return jsonify([dict(r) for r in rows])


@bp.route('/report', methods=['POST'])
def generate_report(pid):
    """
    Body: { "run_ids": [1, 2, 3] }
    Genera il report HTML comparativo e lo restituisce come stringa HTML.
    """
    data = request.get_json()
    run_ids = data.get('run_ids', [])
    version_map = _parse_version_map(data)

    if len(run_ids) < 2:
        return jsonify({'error': 'Seleziona almeno 2 run'}), 400

    runs_data = []
    for rid in run_ids:
        run_dict = export_run_json(rid, include_evaluations=True, evaluation_version_id=version_map.get(rid))
        if run_dict:
            # Ensure _source_file is present for report generation
            run_dict.setdefault('_source_file', f"run_{rid}.json")
            runs_data.append(run_dict)

    if len(runs_data) < 2:
        return jsonify({'error': 'Dati insufficienti per il confronto'}), 400

    html_content = build_html(runs_data)
    return Response(html_content, mimetype='text/html')


@bp.route('/export-data', methods=['POST'])
def export_compare_data(pid):
    """
    Body: { "run_ids": [1, 2, 3] }
    Restituisce un JSON contenente i dati completi delle run selezionate.
    """
    data = request.get_json()
    run_ids = data.get('run_ids', [])
    version_map = _parse_version_map(data)

    if not run_ids:
        return jsonify({'error': 'Seleziona almeno una run'}), 400

    exported = []
    for rid in run_ids:
        run_dict = export_run_json(rid, include_evaluations=True, evaluation_version_id=version_map.get(rid))
        if run_dict:
            exported.append(run_dict)

    if not exported:
        return jsonify({'error': 'Nessuna run valida trovata'}), 404

    return jsonify(exported)


@bp.route('/export-metrics', methods=['POST'])
def export_metrics(pid):
    """
    Body: { "run_ids": [1,2], "format": "json" | "csv" }
    Restituisce metriche aggregate + per-query (JSON) o solo aggregate (CSV).
    """
    data = request.get_json()
    run_ids = data.get('run_ids', [])
    fmt = data.get('format', 'json').lower()
    version_map = _parse_version_map(data)

    if not run_ids:
        return jsonify({'error': 'Seleziona almeno una run'}), 400

    from app.services.exporter import export_compare_metrics, export_compare_metrics_csv

    if fmt == 'csv':
        csv_data = export_compare_metrics_csv(run_ids, version_map)
        return Response(csv_data, mimetype='text/csv',
                        headers={'Content-Disposition': f'attachment; filename=compare_metrics_{pid}.csv'})
    else:
        metrics = export_compare_metrics(run_ids, version_map)
        return jsonify(metrics)


@bp.route('/export-ai-digest', methods=['POST'])
def export_ai_digest(pid):
    """
    Body: { "run_ids": [1,2,3] }
    Digest Markdown con sole metriche aggregate (nessun testo di domande/risposte),
    pensato per valutazioni quantitative tramite AI.
    """
    data = request.get_json()
    run_ids = data.get('run_ids', [])
    version_map = _parse_version_map(data)
    if not run_ids:
        return jsonify({'error': 'Seleziona almeno una run'}), 400

    from app.services.exporter import export_ai_digest_md
    md = export_ai_digest_md(run_ids, version_map)
    return Response(md, mimetype='text/markdown',
                    headers={'Content-Disposition': f'attachment; filename=rag_ai_digest_{pid}.md'})


@bp.route('/export-aggregate-csv', methods=['POST'])
def export_aggregate_csv(pid):
    """
    Body: { "run_ids": [1,2,3] }
    CSV con una riga per run e le 10 metriche complete (incl. tok/s, avg quality,
    ret.score, n retrieved). Comodo per foglio di calcolo / pandas.
    """
    data = request.get_json()
    run_ids = data.get('run_ids', [])
    version_map = _parse_version_map(data)
    if not run_ids:
        return jsonify({'error': 'Seleziona almeno una run'}), 400

    from app.services.exporter import export_aggregate_metrics_csv
    csv_data = export_aggregate_metrics_csv(run_ids, version_map)
    return Response(csv_data, mimetype='text/csv',
                    headers={'Content-Disposition': f'attachment; filename=rag_aggregate_metrics_{pid}.csv'})


@bp.route('/export-single-metrics/<int:run_id>', methods=['GET'])
def export_single_run_metrics(pid, run_id):
    """Esporta metriche lean di una singola run (JSON)."""
    # Opzionale: verifica che la run appartenga al progetto pid
    eval_id = request.args.get('eval_id', type=int)
    from app.services.exporter import export_run_metrics
    try:
        metrics = export_run_metrics(run_id, include_per_query=True, evaluation_version_id=eval_id)
        return jsonify(metrics)
    except ValueError as e:
        return jsonify({'error': str(e)}), 404