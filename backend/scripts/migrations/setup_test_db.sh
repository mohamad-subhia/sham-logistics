#!/usr/bin/env bash
# Create and migrate the dedicated PostgreSQL test database (Phase 4B).
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

TEST_DB_NAME="${TEST_DB_NAME:-sham_logistics_test}"
PG_HOST="${POSTGRES_HOST:-localhost}"
PG_PORT="${POSTGRES_PORT:-5432}"
PG_USER="${POSTGRES_USER:-postgres}"
PG_PASSWORD="${POSTGRES_PASSWORD:-postgres}"

if [[ ! "$TEST_DB_NAME" =~ _test$ ]] && [[ "$TEST_DB_NAME" != "sham_logistics_test" ]]; then
  echo "Refusing to setup database '$TEST_DB_NAME'. Name must end with '_test'." >&2
  exit 1
fi

PYTHON="${ROOT}/venv/bin/python"
ALEMBIC="${ROOT}/venv/bin/alembic"
ADMIN_URL="postgresql://${PG_USER}:${PG_PASSWORD}@${PG_HOST}:${PG_PORT}/postgres"
TEST_SYNC_URL="postgresql://${PG_USER}:${PG_PASSWORD}@${PG_HOST}:${PG_PORT}/${TEST_DB_NAME}"
TEST_ASYNC_URL="postgresql+asyncpg://${PG_USER}:${PG_PASSWORD}@${PG_HOST}:${PG_PORT}/${TEST_DB_NAME}"

echo "Creating database '${TEST_DB_NAME}' if missing..."
export TEST_DB_NAME
"$PYTHON" "${ROOT}/scripts/create_test_database.py"

echo "Bootstrapping test schema (drop + Alembic head via migrate_test_db.py)..."
export TEST_DATABASE_URL_SYNC="$TEST_SYNC_URL"
export TEST_DATABASE_URL="$TEST_ASYNC_URL"
"$PYTHON" "${ROOT}/scripts/migrate_test_db.py"
if [ $? -ne 0 ]; then exit 1; fi

echo ""
echo "Test database ready. Set for integration tests:"
echo "  export TEST_DATABASE_URL='${TEST_ASYNC_URL}'"
echo "  export TEST_DATABASE_URL_SYNC='${TEST_SYNC_URL}'"
