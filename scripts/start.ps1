# Start Sham Logistics (Docker) — local URLs.
# Run from repo root: .\scripts\start.ps1
#
# Frontend: http://localhost:3000
# API:      http://localhost:8000

$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "lib\env-file.ps1")

$RepoRoot = Resolve-Path (Join-Path $PSScriptRoot "..")
Set-Location $RepoRoot

$EnvFile = Join-Path $RepoRoot ".env"
$FrontendEnv = Join-Path $RepoRoot "frontend\.env.local"

$LocalBackend = "http://localhost:8000"
$LocalApi = "$LocalBackend/api/v1"
$LocalWs = "ws://localhost:8000"
$LocalFrontend = "http://localhost:3000"
$LocalCors = "http://localhost:3000,http://127.0.0.1:3000"

Set-EnvValue -Path $EnvFile -Key "APP_RUN_MODE" -Value "local"
Set-EnvValue -Path $EnvFile -Key "PUBLIC_FRONTEND_URL" -Value $LocalFrontend
Set-EnvValue -Path $EnvFile -Key "PUBLIC_BACKEND_URL" -Value $LocalBackend
Set-EnvValue -Path $EnvFile -Key "NEXT_PUBLIC_API_URL" -Value $LocalApi
Set-EnvValue -Path $EnvFile -Key "NEXT_PUBLIC_WS_URL" -Value $LocalWs
Set-EnvValue -Path $EnvFile -Key "CORS_ORIGINS" -Value $LocalCors

Set-EnvValue -Path $FrontendEnv -Key "NEXT_PUBLIC_API_URL" -Value $LocalApi
Set-EnvValue -Path $FrontendEnv -Key "NEXT_PUBLIC_WS_URL" -Value $LocalWs
Set-EnvValue -Path $FrontendEnv -Key "NEXT_PUBLIC_FRONTEND_URL" -Value $LocalFrontend

Write-Host "Starting Docker stack (local)..." -ForegroundColor Cyan
docker compose up -d | Out-Null
docker compose up -d --force-recreate backend frontend | Out-Null

Write-Host ""
Write-Host "Ready." -ForegroundColor Green
Write-Host "  Frontend:  $LocalFrontend"
Write-Host "  API:       $LocalBackend/docs"
