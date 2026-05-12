#!/usr/bin/env python3
"""Entry point — run with: python run.py"""
import logging
import os

from app import create_app

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO").upper(),
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)

app = create_app()

if __name__ == "__main__":
    port = int(os.getenv("PORT", 5000))
    debug = os.getenv("FLASK_DEBUG", "false").lower() == "true"
    print(f"\n  RAG Tester  →  http://localhost:{port}\n")
    app.run(host="0.0.0.0", port=port, debug=debug)
