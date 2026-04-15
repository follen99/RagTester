#!/usr/bin/env python3
"""Entry point — run with: python run.py"""
import os
from app import create_app

app = create_app()

if __name__ == "__main__":
    port = int(os.getenv("PORT", 5000))
    debug = os.getenv("FLASK_DEBUG", "false").lower() == "true"
    print(f"\n  RAG Tester  →  http://localhost:{port}\n")
    app.run(host="0.0.0.0", port=port, debug=debug)
