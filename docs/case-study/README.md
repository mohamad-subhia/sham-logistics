# Sham Logistics

**Multi-tenant logistics SaaS platform** · Bachelor's capstone, Syrian Virtual University (2026)

Logistics firms that ran shipments by phone and spreadsheet get one platform to create, dispatch and track shipments live on a map, in Arabic and English.

> The source code is in this repository. A live demo is available on request.

![Landing page](screenshots/hero.webp)

## My role

Requirements were gathered as a team through interviews and surveys. Everything after that was mine:

- Analysis, architecture and planning
- Backend (FastAPI) and frontend (Next.js, TypeScript)
- 65 pytest test modules, updates and the project report

## What it does

- Tenants, roles and permissions; shipping, dispatch and status workflows
- Live tracking over WebSockets and Redis, plus a public tracking page
- AI risk scoring with several providers and automatic fallback
- Stripe subscriptions, monitoring with Prometheus and Grafana

## Stack

FastAPI · PostgreSQL · Redis · WebSockets · Celery · Next.js · TypeScript · Mapbox · Stripe · Docker · Prometheus · Grafana · pytest

## Screenshots

| | |
|---|---|
| ![Dashboard](screenshots/dashboard.webp) | ![Live map](screenshots/map.webp) |
| ![Shipment tracking](screenshots/tracking.webp) | ![Features](screenshots/features.webp) |
| ![AI operations](screenshots/ai-ops.webp) | ![AI risk scoring](screenshots/ai-risk.webp) |
| ![Pricing](screenshots/pricing.webp) | |

---

More projects and the full case study: **[mohamad-subhia.github.io](https://mohamad-subhia.github.io)**
