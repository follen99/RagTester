from flask import Blueprint, request, jsonify
from app.services.runner import _query_rag
import asyncio

bp = Blueprint('utils', __name__, url_prefix='/api/utils')

@bp.route('/test-rag', methods=['POST'])
def test_rag_endpoint():
    """Testa la connettività a un endpoint RAG generico (senza progetto)."""
    data = request.get_json(silent=True) or {}
    endpoint = (data.get('endpoint') or '').strip()
    if not endpoint:
        return jsonify({"ok": False, "error": "Nessun endpoint fornito"}), 400

    try:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        answer, _, latency, _ = loop.run_until_complete(
            _query_rag(endpoint, "ping", timeout=8)
        )
        loop.close()

        if answer.startswith("ERROR"):
            return jsonify({
                "ok": False,
                "endpoint": endpoint,
                "error": answer
            })

        return jsonify({
            "ok": True,
            "endpoint": endpoint,
            "status": "online",
            "latency_ms": round(latency * 1000, 1)
        })
    except Exception as e:
        return jsonify({
            "ok": False,
            "endpoint": endpoint,
            "error": f"Connessione fallita: {str(e)}"
        })