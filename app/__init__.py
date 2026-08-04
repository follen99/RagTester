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
    from .routes.providers import bp as providers_bp
    from .routes.rate_limits import bp as rate_limits_bp
    from .routes.judges import bp as judges_bp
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
    app.register_blueprint(providers_bp)
    app.register_blueprint(rate_limits_bp)
    app.register_blueprint(judges_bp)
    app.register_blueprint(compare_bp)
    app.register_blueprint(logs_bp)

    @app.get("/")
    def index():
        return render_template("index.html")

    return app


def _seed_settings_from_env() -> None:
    """
    Write .env values into the settings table, but ONLY while the DB value is
    still empty or at its factory default — a value chosen from the Settings UI
    always wins and survives restarts.

    `defaults` must mirror the factory values seeded by SCHEMA_SQL in
    database.py for every key in `env_map`; otherwise that key is either never
    seeded from .env (if missing here) or silently overwritten on every boot.
    """
    from .database import get_db

    # Factory defaults — keep in sync with the settings INSERT in SCHEMA_SQL.
    defaults = {
        "ollama_base_url": "http://localhost:11434",
        "ollama_model": "llama3.2",
        "ollama_embed_model": "nomic-embed-text",
        "google_api_key": "",
        "google_model": "gemini-2.0-flash",
        "llm_provider": "ollama",
        "llm_tpm": "0",
        "llm_rpm": "0",
        "llm_rpd": "0",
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
            # NB: no fallback on .get() — a fallback of `current` would make the
            # comparison always False and let .env overwrite the user's choice
            # on every startup (the bug this guard is meant to prevent).
            if current and current != defaults.get(db_key):
                continue

            conn.execute(
                """INSERT INTO settings (key, value)
                   VALUES (?, ?)
                   ON CONFLICT(key) DO UPDATE SET value = excluded.value""",
                (db_key, val),
            )
