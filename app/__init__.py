from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv
from flask import Flask, render_template

# Load .env from project root
load_dotenv(Path(__file__).parent.parent / ".env", override=False)


def create_app() -> Flask:
    app = Flask(__name__, template_folder="templates", static_folder="static")
    app.secret_key = os.getenv("FLASK_SECRET", "dev-secret-change-me")

    # Initialize DB
    from .database import init_db
    init_db()

    # Job cleanup
    from .services.job_manager import cleanup_old_jobs
    try:
        cleanup_old_jobs(max_age_hours=24)
    except Exception:
        pass

    # App log buffer
    from .services.log_buffer import setup_log_buffer
    setup_log_buffer(max_entries=500)

    # Seed settings from .env if not already set
    _seed_settings_from_env()

    # Register blueprints
    from .routes.projects import bp as projects_bp
    from .routes.dataset import bp as dataset_bp
    from .routes.golden import bp as golden_bp
    from .routes.runs import bp as runs_bp
    from .routes.settings import bp as settings_bp
    from .routes.compare import bp as compare_bp
    from .routes.utils import bp as utils_bp
    from .routes.logs_route import bp as logs_bp

    # Blueprint per API di utilità (es. test endpoint, health check)
    app.register_blueprint(utils_bp)

    app.register_blueprint(projects_bp)
    app.register_blueprint(dataset_bp)
    app.register_blueprint(golden_bp)
    app.register_blueprint(runs_bp)
    app.register_blueprint(settings_bp)
    app.register_blueprint(compare_bp)
    app.register_blueprint(logs_bp)

    @app.get("/")
    def index():
        return render_template("index.html")

    return app


def _seed_settings_from_env() -> None:
    """Write .env values into settings table if DB value is empty or default."""
    from .database import get_db

    defaults = {
        "google_model": "gemini-2.0-flash",
    }

    env_map = {
        "OLLAMA_BASE_URL": "ollama_base_url",
        "OLLAMA_MODEL": "ollama_model",
        "EMBEDDING_MODEL": "ollama_embed_model",
        "GOOGLE_API_KEY": "google_api_key",
        "GOOGLE_MODEL": "google_model",
        "LLM_PROVIDER": "llm_provider",
        "LLM_TPM": "llm_tpm",
        "LLM_RPM": "llm_rpm",
        "LLM_RPD": "llm_rpd",
    }
    with get_db() as conn:
        rows = conn.execute("SELECT key, value FROM settings").fetchall()
        existing = {row["key"]: row["value"] for row in rows}

        for env_key, db_key in env_map.items():
            val = os.getenv(env_key, "").strip()
            if not val:
                continue

            current = existing.get(db_key, "")
            if current and current != defaults.get(db_key, current):
                continue

            conn.execute(
                """INSERT INTO settings (key, value)
                   VALUES (?, ?)
                   ON CONFLICT(key) DO UPDATE SET value = excluded.value""",
                (db_key, val),
            )
