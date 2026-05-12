"""
/api/logs — exposes the in-memory log buffer to the frontend terminal.
"""
from __future__ import annotations

from flask import Blueprint, jsonify, request

from ..services.log_buffer import get_recent_logs, get_last_seq

bp = Blueprint("logs", __name__, url_prefix="/api/logs")


@bp.get("/")
def list_logs():
    """
    GET /api/logs/?since=<seq>&limit=<n>

    Returns log entries with seq > since (default 0).
    Frontend polls this to get new entries incrementally.
    """
    try:
        since = int(request.args.get("since", 0))
    except ValueError:
        since = 0
    try:
        limit = min(int(request.args.get("limit", 200)), 500)
    except ValueError:
        limit = 200

    entries = get_recent_logs(since_seq=since, limit=limit)
    return jsonify({
        "entries": entries,
        "last_seq": get_last_seq(),
    })


@bp.get("/last-seq")
def last_seq():
    return jsonify({"last_seq": get_last_seq()})