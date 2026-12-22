#!/usr/bin/env bash
# Unit/mock baseline — runs the full tests/ tree excluding @pytest.mark.integration.
# Integration tests (e.g. billing DB tests) are deferred to Phase 4B; see run_integration_tests.sh.
# Previously this script ran only 14 of 18 files and hid failures in excluded files.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

PYTHON="${ROOT}/venv/bin/python"
if [[ ! -x "$PYTHON" ]]; then
  echo "Virtualenv not found at backend/venv. Create it and run: pip install -r requirements-dev.txt" >&2
  exit 1
fi

exec "$PYTHON" -m pytest tests -q -m "not integration" "$@"
