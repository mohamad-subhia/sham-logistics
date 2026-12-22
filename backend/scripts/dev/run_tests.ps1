# Unit/mock baseline — runs the full tests/ tree excluding @pytest.mark.integration.
# Integration tests (e.g. billing DB tests) are deferred to Phase 4B; see run_integration_tests.ps1.
# Previously this script ran only 14 of 18 files and hid failures in excluded files.
$ErrorActionPreference = "Stop"
$BackendRoot = Split-Path -Parent $PSScriptRoot
Set-Location $BackendRoot

$Python = Join-Path $BackendRoot "venv\Scripts\python.exe"
if (-not (Test-Path $Python)) {
    Write-Error "Virtualenv not found at backend/venv. Create it and run: pip install -r requirements-dev.txt"
}

& $Python -m pytest tests -q -m "not integration" @args
