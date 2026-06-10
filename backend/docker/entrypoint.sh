#!/usr/bin/env bash
set -euo pipefail

echo "[entrypoint] waiting for database at ${DB_HOST:-db}..."
until pg_isready -h "${DB_HOST:-db}" -U "${DB_USER:-postgres}" >/dev/null 2>&1; do
  sleep 1
done

echo "[entrypoint] applying migrations (alembic upgrade head)..."
alembic upgrade head

echo "[entrypoint] seeding database..."
python -m app.seed

echo "[entrypoint] ready — serving API with uvicorn on :8000 (--reload)."
exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
