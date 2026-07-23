# syntax=docker/dockerfile:1
FROM python:3.11-slim

WORKDIR /app

# Dependencies are installed in their own layer, before the app code is
# copied in. Docker only re-runs this step when requirements.txt changes,
# so day-to-day code edits rebuild in seconds instead of re-downloading
# every package. The BuildKit cache mount additionally persists pip's
# download cache across builds (including ones that DO touch
# requirements.txt), so even a dependency bump only re-fetches what changed.
COPY requirements.txt .
RUN --mount=type=cache,target=/root/.cache/pip \
    pip install -r requirements.txt "pypdf>=4.0"

# App code changes invalidate only this layer, never the one above.
COPY app/ ./app/
COPY run.py .

RUN useradd --create-home --uid 1000 appuser \
    && mkdir -p /app/data \
    && chown -R appuser:appuser /app
USER appuser

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PORT=5000

EXPOSE 5000

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:${PORT}/', timeout=3)" || exit 1

CMD ["python", "run.py"]
