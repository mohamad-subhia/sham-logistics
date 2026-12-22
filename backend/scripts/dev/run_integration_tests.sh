#!/usr/bin/env bash
# Integration test runner — requires TEST_DATABASE_URL (dedicated *_test database).
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

PYTHON="${ROOT}/venv/bin/python"
if [[ ! -x "$PYTHON" ]]; then
  echo "Virtualenv not found at backend/venv." >&2
  exit 1
fi

if [[ -z "${TEST_DATABASE_URL:-}" ]]; then
  echo "TEST_DATABASE_URL is not set." >&2
  echo "" >&2
  echo "Integration tests require a dedicated PostgreSQL test database." >&2
  echo "  1. docker compose up -d postgres" >&2
  echo "  2. ./scripts/setup_test_db.sh" >&2
  echo "  3. export TEST_DATABASE_URL='postgresql+asyncpg://postgres:postgres@localhost:5432/sham_logistics_test'" >&2
  echo "" >&2
  echo "See docs/testing/INTEGRATION_TESTS.md" >&2
  echo "" >&2
fi

exec "$PYTHON" -m pytest tests -q -m integration "$@"
