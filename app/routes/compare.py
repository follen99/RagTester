from flask import Blueprint, jsonify, request, Response
from app.database import get_db
from app.services.exporter import export_run_json
from app.services.benchmark_report import build_html

bp = Blueprint('compare', __name__, url_prefix='/api/projects/<int:pid>/compare')


@bp.route('/runs', methods=['GET'])
def list_comparable_runs(pid):
    """Ritorna le run con evaluation completata per un progetto."""
    with get_db() as db:
        rows = db.execute("""
            SELECT r.id, r.name, r.status, r.created_at,
                   r.endpoint as rag_endpoint, r.rag_model, r.embedding_model,
                   COUNT(e.id) as eval_count
            FROM runs r
            LEFT JOIN run_results rr ON rr.run_id = r.id
            LEFT JOIN evaluations e ON e.result_id = rr.id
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

    if len(run_ids) < 2:
        return jsonify({'error': 'Seleziona almeno 2 run'}), 400

    runs_data = []
    for rid in run_ids:
        run_dict = export_run_json(rid, include_evaluations=True)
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

    if not run_ids:
        return jsonify({'error': 'Seleziona almeno una run'}), 400

    exported = []
    for rid in run_ids:
        run_dict = export_run_json(rid, include_evaluations=True)
        if run_dict:
            exported.append(run_dict)

    if not exported:
        return jsonify({'error': 'Nessuna run valida trovata'}), 404

    return jsonify(exported)