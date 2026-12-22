#!/usr/bin/env bash
# Bootstrap Sham Logistics staging stack (Linux/macOS).
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$ROOT"

if [[ ! -f .env ]]; then
  echo "==> Copy .env.staging.example to .env and edit secrets/URLs first."
  cp .env.staging.example .env
  echo "    Edit .env then re-run this script."
  exit 1
fi

echo "==> Building and starting staging stack..."
docker compose -f docker-compose.yml -f docker-compose.staging.yml up -d --build

echo "==> Waiting for backend health..."
for i in $(seq 1 30); do
  if curl -sf http://localhost:8000/health >/dev/null 2>&1; then
    break
  fi
  sleep 2
done

echo "==> Seeding billing plans..."
docker exec -w /app -e PYTHONPATH=/app sham_logistics_backend \
  python scripts/maintenance/setup_billing.py --seed-plans

echo "==> Seeding demo data..."
docker exec -w /app -e PYTHONPATH=/app sham_logistics_backend \
  python scripts/seed_sham.py

echo "==> Staging ready."
echo "    Frontend: http://localhost:3000"
echo "    Backend:  http://localhost:8000/docs"
echo "    Demo:     admin@sham.com / Demo123!"
