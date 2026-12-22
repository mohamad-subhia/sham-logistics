# Sham Logistics

**Multi-tenant logistics SaaS platform** · Bachelor's capstone, Syrian Virtual University (2026)

Logistics firms that ran shipments by phone and spreadsheet get one platform to create, dispatch and track shipments live on a map, in Arabic and English.

![Landing page](docs/case-study/screenshots/hero.webp)

## My role

Requirements were gathered as a team through interviews and surveys. Everything after that was mine:

- Analysis, architecture and planning
- Backend (FastAPI) and frontend (Next.js, TypeScript)
- 65 pytest test modules, updates and the project report

## Screenshots

| | |
|---|---|
| ![Operations dashboard](docs/case-study/screenshots/dashboard.webp) | ![Live map](docs/case-study/screenshots/map.webp) |
| ![Shipment tracking](docs/case-study/screenshots/tracking.webp) | ![Features](docs/case-study/screenshots/features.webp) |
| ![AI operations](docs/case-study/screenshots/ai-ops.webp) | ![AI risk scoring](docs/case-study/screenshots/ai-risk.webp) |
| ![Pricing](docs/case-study/screenshots/pricing.webp) | |

## Stack

FastAPI · PostgreSQL · Redis · WebSockets · Celery · Next.js · TypeScript · Mapbox · Stripe · Docker · Prometheus · Grafana · pytest

## What This Project Includes

- **Backend (FastAPI):** auth, shipments, tracking, billing, admin analytics, AI APIs
- **Frontend (Next.js):** operations dashboard, admin analytics, dispatch, role-based portals, public tracking
- **AI pipeline:** provider chaining, risk scoring, explainable recommendations, caching
- **External signals:** Google Maps + OpenWeather with budget guardrails
- **Observability:** Prometheus + Grafana

## Quick Start (Local Docker)

1. Copy environment templates:

   ```bash
   cp .env.example .env
   cp frontend/.env.example frontend/.env.local
   ```

2. Start the stack:

   ```bash
   docker compose up -d --build
   ```

   On Windows you can also run:

   ```powershell
   .\scripts\start.ps1
   ```

3. Migrate and seed demo data:

   ```bash
   docker exec sham_logistics_backend alembic upgrade head
   docker exec -w /app -e PYTHONPATH=/app sham_logistics_backend python scripts/maintenance/setup_billing.py --seed-plans
   docker exec -w /app -e PYTHONPATH=/app sham_logistics_backend python scripts/seed_sham.py
   ```

4. Open http://localhost:3000 — use the demo accounts printed by the seed script.

## Staging Deploy

Production-like stack (no hot reload, auto-migrations, Next.js production build):

```bash
cp .env.staging.example .env
# edit .env with staging URLs and secrets
docker compose -f docker-compose.yml -f docker-compose.staging.yml up -d --build
```

Or run `scripts/deploy/bootstrap-staging.ps1` (Windows) / `bootstrap-staging.sh` (Linux/macOS).

## Static media (optional)

Landing videos, logos, and images can be served from object storage (Cloudflare R2). Configure `R2_*` and `NEXT_PUBLIC_ASSETS_CDN_URL` in `.env`, then upload assets:

```bash
python scripts/upload-public-assets-to-r2.py
```

Without R2, place files under `frontend/public/` locally (see `.gitkeep` folders).

## Repository Layout

```
backend/                 FastAPI app, tests, Alembic migrations
backend/scripts/         Seeds, migrations, maintenance
frontend/                Next.js application
infra/                   Prometheus + Grafana
scripts/                 Run helpers and deployment scripts
```

## Testing

**Backend (unit — default):**

```bash
cd backend && pytest tests/ -q
```

**Backend (integration — requires PostgreSQL `sham_logistics_test`):**

```bash
cd backend && pytest tests/integration -q -m integration
```

**Frontend:**

```bash
cd frontend
npm run lint && npm run type-check && npm run test && npm run build
```

CI runs all of the above (integration uses Postgres service on GitHub Actions).

## Security

- Secrets in `.env` / `frontend/.env.local` only (gitignored)
- JWT + RBAC + tenant isolation
- Never commit API keys, `.env`, local archives, or academic-only documents

## License

See [`LICENSE`](LICENSE).

---

More projects: **[mohamad-subhia.github.io](https://mohamad-subhia.github.io)**
