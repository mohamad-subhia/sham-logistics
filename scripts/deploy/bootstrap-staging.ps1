# Sham Logistics — bootstrap staging stack (Windows).
# Run from repo root: .\scripts\deploy\bootstrap-staging.ps1

$ErrorActionPreference = "Stop"
$Root = Resolve-Path (Join-Path $PSScriptRoot "..\..")
Set-Location $Root

if (-not (Test-Path ".env")) {
    Write-Host "==> Copying .env.staging.example to .env — edit secrets/URLs then re-run."
    Copy-Item ".env.staging.example" ".env"
    exit 1
}

Write-Host "==> Building and starting staging stack..."
docker compose -f docker-compose.yml -f docker-compose.staging.yml up -d --build

Write-Host "==> Waiting for backend..."
$ready = $false
for ($i = 0; $i -lt 30; $i++) {
    try {
        Invoke-WebRequest -Uri "http://localhost:8000/health" -UseBasicParsing -TimeoutSec 3 | Out-Null
        $ready = $true
        break
    } catch {
        Start-Sleep -Seconds 2
    }
}
if (-not $ready) { Write-Warning "Backend health check timed out — continue manually if needed." }

Write-Host "==> Seeding billing plans..."
docker exec -w /app -e PYTHONPATH=/app sham_logistics_backend `
  python scripts/maintenance/setup_billing.py --seed-plans

Write-Host "==> Seeding demo data..."
docker exec -w /app -e PYTHONPATH=/app sham_logistics_backend `
  python scripts/seed_sham.py

Write-Host "==> Staging ready."
Write-Host "    Frontend: http://localhost:3000"
Write-Host "    Backend:  http://localhost:8000/docs"
Write-Host "    Demo:     admin@sham.com / Demo123!"
