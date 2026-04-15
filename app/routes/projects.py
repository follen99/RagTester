from __future__ import annotations

from flask import Blueprint, jsonify, request

from ..database import get_db

bp = Blueprint("projects", __name__, url_prefix="/api/projects")


@bp.get("/")
def list_projects():
    with get_db() as conn:
        rows = conn.execute(
            """SELECT p.*, COUNT(DISTINCT gi.id) as dataset_size,
                      COUNT(DISTINCT r.id) as run_count
               FROM projects p
               LEFT JOIN golden_items gi ON gi.project_id = p.id
               LEFT JOIN runs r ON r.project_id = p.id
               GROUP BY p.id ORDER BY p.updated_at DESC"""
        ).fetchall()
    return jsonify([dict(r) for r in rows])


@bp.post("/")
def create_project():
    data = request.json
    name = (data.get("name") or "").strip()
    endpoint = (data.get("endpoint") or "").strip()
    if not name or not endpoint:
        return jsonify({"error": "name and endpoint are required"}), 400

    with get_db() as conn:
        cur = conn.execute(
            "INSERT INTO projects (name, description, endpoint) VALUES (?, ?, ?)",
            (name, data.get("description", ""), endpoint),
        )
        project_id = cur.lastrowid
        conn.execute(
            "INSERT INTO project_versions (project_id, version, notes) VALUES (?, 'v1', 'Initial version')",
            (project_id,),
        )
    return jsonify({"id": project_id}), 201


@bp.get("/<int:project_id>")
def get_project(project_id: int):
    with get_db() as conn:
        row = conn.execute(
            "SELECT * FROM projects WHERE id = ?", (project_id,)
        ).fetchone()
        if not row:
            return jsonify({"error": "Not found"}), 404
        versions = conn.execute(
            "SELECT * FROM project_versions WHERE project_id = ? ORDER BY created_at",
            (project_id,),
        ).fetchall()
    result = dict(row)
    result["versions"] = [dict(v) for v in versions]
    return jsonify(result)


@bp.put("/<int:project_id>")
def update_project(project_id: int):
    data = request.json
    with get_db() as conn:
        conn.execute(
            """UPDATE projects SET name = ?, description = ?, endpoint = ?,
               updated_at = strftime('%Y-%m-%dT%H:%M:%SZ','now')
               WHERE id = ?""",
            (data.get("name"), data.get("description"), data.get("endpoint"), project_id),
        )
    return jsonify({"ok": True})


@bp.delete("/<int:project_id>")
def delete_project(project_id: int):
    with get_db() as conn:
        conn.execute("DELETE FROM projects WHERE id = ?", (project_id,))
    return jsonify({"ok": True})


@bp.post("/<int:project_id>/versions")
def add_version(project_id: int):
    data = request.json
    version = (data.get("version") or "").strip()
    if not version:
        return jsonify({"error": "version is required"}), 400
    with get_db() as conn:
        cur = conn.execute(
            "INSERT INTO project_versions (project_id, version, notes) VALUES (?, ?, ?)",
            (project_id, version, data.get("notes", "")),
        )
    return jsonify({"id": cur.lastrowid}), 201
