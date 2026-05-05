from __future__ import annotations

from flask import Blueprint, jsonify

from ..database import get_db

bp = Blueprint("golden", __name__, url_prefix="/api/projects/<int:project_id>/golden")


@bp.get("/")
def list_golden(project_id: int):
    with get_db() as conn:
        rows = conn.execute(
            """SELECT id, category, query, expected_answer
               FROM golden_items
               WHERE project_id = ?
               ORDER BY id""",
            (project_id,),
        ).fetchall()
    return jsonify([dict(r) for r in rows])
