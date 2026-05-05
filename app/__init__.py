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

    # Blueprint per API di utilità (es. test endpoint, health check)
    app.register_blueprint(utils_bp)

    app.register_blueprint(projects_bp)
    app.register_blueprint(dataset_bp)
    app.register_blueprint(golden_bp)
    app.register_blueprint(runs_bp)
    app.register_blueprint(settings_bp)
    app.register_blueprint(compare_bp)

    @app.get("/")
    def index():
        return render_template("index.html")

    return app


def _seed_settings_from_env() -> None:
    """Write .env values into settings table (only if the DB value is empty)."""
    from .database import get_db

    env_map = {
        "OLLAMA_BASE_URL": "ollama_base_url",
        "OLLAMA_MODEL": "ollama_model",
        "EMBEDDING_MODEL": "ollama_embed_model",
        "GOOGLE_API_KEY": "google_api_key",
        "GOOGLE_MODEL": "google_model",
        "LLM_PROVIDER": "llm_provider",
    }
    with get_db() as conn:
        for env_key, db_key in env_map.items():
            val = os.getenv(env_key, "").strip()
            if val:
                conn.execute(
                    """INSERT INTO settings (key, value)
                       VALUES (?, ?)
                       ON CONFLICT(key) DO UPDATE SET value = excluded.value
                       WHERE settings.value = ''""",
                    (db_key, val),
                )
