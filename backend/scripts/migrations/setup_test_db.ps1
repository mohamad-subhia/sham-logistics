# Create and migrate the dedicated PostgreSQL test database (Phase 4B).
$ErrorActionPreference = "Stop"
$BackendRoot = Split-Path -Parent $PSScriptRoot
Set-Location $BackendRoot

$TestDbName = if ($env:TEST_DB_NAME) { $env:TEST_DB_NAME } else { "sham_logistics_test" }
$PgHost = if ($env:POSTGRES_HOST) { $env:POSTGRES_HOST } else { "localhost" }
$PgPort = if ($env:POSTGRES_PORT) { $env:POSTGRES_PORT } else { "5432" }
$PgUser = if ($env:POSTGRES_USER) { $env:POSTGRES_USER } else { "postgres" }
$PgPassword = if ($env:POSTGRES_PASSWORD) { $env:POSTGRES_PASSWORD } else { "postgres" }

$Python = Join-Path $BackendRoot "venv\Scripts\python.exe"
if (-not (Test-Path $Python)) {
    Write-Error "Virtualenv not found at backend/venv."
}

$TestSyncUrl = "postgresql://${PgUser}:${PgPassword}@${PgHost}:${PgPort}/${TestDbName}"
$TestAsyncUrl = "postgresql+asyncpg://${PgUser}:${PgPassword}@${PgHost}:${PgPort}/${TestDbName}"

Write-Host "Creating database '$TestDbName' if missing..."
& $Python (Join-Path $BackendRoot "scripts\create_test_database.py")

Write-Host "Bootstrapping test schema (drop + Alembic head via migrate_test_db.py)..."
$env:TEST_DATABASE_URL_SYNC = $TestSyncUrl
$env:TEST_DATABASE_URL = $TestAsyncUrl
& $Python (Join-Path $BackendRoot "scripts\migrate_test_db.py")
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host ""
Write-Host "Test database ready. Set for integration tests:"
Write-Host "  `$env:TEST_DATABASE_URL = '$TestAsyncUrl'"
Write-Host "  `$env:TEST_DATABASE_URL_SYNC = '$TestSyncUrl'"
