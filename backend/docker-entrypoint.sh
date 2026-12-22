#!/bin/sh
# Run database migrations then start the API (staging / production).
set -e
cd /app
echo "==> Running Alembic migrations..."
alembic upgrade head
echo "==> Starting Uvicorn..."
exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers "${UVICORN_WORKERS:-2}"
