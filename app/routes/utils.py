import time
from urllib.parse import urlparse

import httpx
from flask import Blueprint, request, jsonify

bp = Blueprint('utils', __name__, url_prefix='/api/utils')

@bp.route('/test-rag', methods=['POST'])
def test_rag_endpoint():
    """Testa la raggiungibilità di un endpoint generico (senza protocollo specifico)."""
    data = request.get_json(silent=True) or {}
    endpoint = (data.get('endpoint') or '').strip()
    if not endpoint:
        return jsonify({"ok": False, "error": "Nessun endpoint fornito"}), 400

    parsed = urlparse(endpoint)
    if not parsed.scheme:
        endpoint = f"http://{endpoint}"

    start = time.monotonic()
    timeout = httpx.Timeout(6.0, connect=3.0)

    try:
        with httpx.Client(timeout=timeout, follow_redirects=True) as client:
            try:
                resp = client.head(endpoint)
                if resp.status_code == 405:
                    resp = client.get(endpoint)
            except httpx.RequestError:
                resp = client.get(endpoint)

        latency_ms = round((time.monotonic() - start) * 1000, 1)
        return jsonify({
            "ok": True,
            "endpoint": endpoint,
            "status": "online",
            "latency_ms": latency_ms,
            "http_status": resp.status_code,
        })
    except Exception:
        return jsonify({
            "ok": False,
            "endpoint": endpoint,
            "status": "offline",
            "error": "Endpoint irraggiungibile",
        })