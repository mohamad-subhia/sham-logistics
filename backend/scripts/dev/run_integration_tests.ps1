# Integration test runner — requires TEST_DATABASE_URL (dedicated *_test database).
#
# Setup (once):
#   docker compose up -d postgres
#   .\scripts\setup_test_db.ps1
#   $env:TEST_DATABASE_URL = "postgresql+asyncpg://postgres:postgres@localhost:5432/sham_logistics_test"
#
# Run:
#   .\scripts\run_integration_tests.ps1
#
# Never points at production. Refuses sham_logistics dev DB unless INTEGRATION_TEST_ALLOW_DEV_DB=1.
$ErrorActionPreference = "Stop"
$BackendRoot = Split-Path -Parent $PSScriptRoot
Set-Location $BackendRoot

$Python = Join-Path $BackendRoot "venv\Scripts\python.exe"
if (-not (Test-Path $Python)) {
    Write-Error "Virtualenv not found at backend/venv. Create it and run: pip install -r requirements-dev.txt"
}

if (-not $env:TEST_DATABASE_URL) {
    $PgHost = if ($env:POSTGRES_HOST) { $env:POSTGRES_HOST } else { "localhost" }
    $PgPort = if ($env:POSTGRES_PORT) { $env:POSTGRES_PORT } else { "5432" }
    $PgUser = if ($env:POSTGRES_USER) { $env:POSTGRES_USER } else { "postgres" }
    $PgPassword = if ($env:POSTGRES_PASSWORD) { $env:POSTGRES_PASSWORD } else { "postgres" }
    $TestDbName = if ($env:TEST_DB_NAME) { $env:TEST_DB_NAME } else { "sham_logistics_test" }
    $env:TEST_DATABASE_URL = "postgresql+asyncpg://${PgUser}:${PgPassword}@${PgHost}:${PgPort}/${TestDbName}"
    $env:TEST_DATABASE_URL_SYNC = "postgresql://${PgUser}:${PgPassword}@${PgHost}:${PgPort}/${TestDbName}"
    Write-Host "TEST_DATABASE_URL defaulted to sham_logistics_test" -ForegroundColor Cyan
}

& $Python -m pytest tests -q -m integration @args
