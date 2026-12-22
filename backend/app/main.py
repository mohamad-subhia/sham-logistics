"""FastAPI application entry — lifespan, middleware, routers, health probes."""

import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from app.core.config import settings
from app.core.cors_utils import cors_headers_for_request
from app.core.database import engine, get_pool_metrics
from app.core.redis import RedisManager
from app.core.cache_service import cache_service
from prometheus_client import Counter, Histogram, Gauge, generate_latest, CONTENT_TYPE_LATEST
from app.core.middleware import (
    TenantMiddleware,
    RateLimitMiddleware,
    RequestTimingMiddleware,
    SecurityHeadersMiddleware,
    CORSEnsureResponseMiddleware,
)

logging.basicConfig(
    level=getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO),
    format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
)
logger = logging.getLogger(__name__)


async def _wait_for_database(
    *,
    max_attempts: int = settings.DB_CONNECT_RETRIES,
    base_delay: float = settings.DB_CONNECT_BASE_DELAY_SECONDS,
    max_delay: float = settings.DB_CONNECT_MAX_DELAY_SECONDS,
) -> None:
    """Retry Postgres connection on startup (Docker/reload race tolerance)."""
    import asyncio

    last_exc: Exception | None = None
    for attempt in range(1, max_attempts + 1):
        try:
            async with engine.connect() as conn:
                await conn.execute(text("SELECT 1"))
            if attempt > 1:
                logger.info(
                    "Database reachable after %d attempt(s).", attempt
                )
            return
        except Exception as exc:  # noqa: BLE001 — retry on anything connection-y
            last_exc = exc
            delay = min(max_delay, base_delay * (2 ** (attempt - 1)))
            logger.warning(
                "Database not ready (attempt %d/%d): %s. Retrying in %.1fs…",
                attempt,
                max_attempts,
                exc,
                delay,
            )
            await asyncio.sleep(delay)
    # Surface the last exception so misconfigurations (bad URL, wrong creds,
    # missing DB) still crash loudly rather than hang silently.
    assert last_exc is not None
    raise RuntimeError(
        f"Database unreachable after {max_attempts} attempts: {last_exc}"
    ) from last_exc


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup: DB wait, Redis WS listener; shutdown: close pools cleanly."""
    import asyncio
    from app.websocket.manager import manager as ws_manager

    # Register ORM models for runtime use (schema is managed by Alembic only).
    from app import models  # noqa: F401

    # Block until the DB answers — survives transient Postgres restarts and
    # `--reload` worker handovers that don't re-wait on `depends_on`.
    await _wait_for_database()

    logger.info(
        "Database schema is managed by Alembic only — run: alembic upgrade head"
    )

    if settings.ENVIRONMENT == "development":
        logger.info(
            "Notify flags (expect true when .env is set): EMAIL_ENABLED=%s SMTP_HOST_set=%s | "
            "WHATSAPP_ENABLED=%s SMS_ENABLED=%s NOTIFICATION_MOBILE_DEV_MOCK=%s",
            settings.EMAIL_ENABLED,
            bool(settings.SMTP_HOST and settings.EMAIL_FROM),
            settings.WHATSAPP_ENABLED,
            settings.SMS_ENABLED,
            settings.NOTIFICATION_MOBILE_DEV_MOCK,
        )

    if settings.ENVIRONMENT == "production":
        if len(settings.SECRET_KEY) < 32 or "change" in settings.SECRET_KEY.lower():
            logger.warning(
                "SECRET_KEY is weak or placeholder — set a long random value in production."
            )
        if settings.ENABLE_BILLING and not settings.STRIPE_SECRET_KEY:
            logger.warning(
                "STRIPE_SECRET_KEY is empty — billing checkout will fail until configured."
            )
        if settings.ENABLE_BILLING and not settings.STRIPE_WEBHOOK_SECRET:
            logger.warning(
                "STRIPE_WEBHOOK_SECRET is empty — Stripe webhooks cannot be verified."
            )

    logger.info("Starting Redis Pub/Sub listener for WebSocket events")
    redis_listener_task = asyncio.create_task(ws_manager.start_redis_listener())

    yield

    logger.info("Shutting down application...")
    redis_listener_task.cancel()
    try:
        await redis_listener_task
    except asyncio.CancelledError:
        pass

    await RedisManager.close()
    await engine.dispose()
    logger.info("Shutdown complete")


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="Enterprise-grade AI-powered logistics operating system",
    lifespan=lifespan,
)

# Response compression (Brotli if installed, gzip always on)
try:
    from brotli_asgi import BrotliMiddleware

    app.add_middleware(BrotliMiddleware, quality=4, minimum_size=800)
except Exception:
    logger.info("brotli-asgi not available; using gzip only")

app.add_middleware(GZipMiddleware, minimum_size=800)

REQUEST_COUNT = Counter(
    "http_requests_total",
    "Total HTTP requests",
    ["method", "path", "status"],
)
REQUEST_LATENCY = Histogram(
    "http_request_duration_seconds",
    "HTTP request latency",
    ["method", "path"],
)
REDIS_HEALTH = Gauge("redis_health", "Redis availability (1 healthy, 0 unhealthy)")
DB_HEALTH = Gauge("db_health", "Database availability (1 healthy, 0 unhealthy)")


@app.middleware("http")
async def prometheus_request_metrics(request, call_next):
    method = request.method
    path = request.url.path
    with REQUEST_LATENCY.labels(method, path).time():
        response = await call_next(request)
    REQUEST_COUNT.labels(method, path, str(response.status_code)).inc()
    return response

# Middleware stack (Starlette: last add_middleware = outermost; runs first on the request).
# CORSMiddleware handles preflight + normal CORS; CORSEnsureResponseMiddleware is outermost
# so error/short-circuit responses still get ACAO when Origin is allowed (BaseHTTPMiddleware).
app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(RequestTimingMiddleware)
app.add_middleware(RateLimitMiddleware)
app.add_middleware(TenantMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_origin_regex=settings.cors_allow_origin_regex,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(
    CORSEnsureResponseMiddleware,
    allow_origins=list(settings.cors_origins_list),
    allow_origin_regex=settings.cors_allow_origin_regex,
    allow_credentials=True,
)

logger.info(
    "CORS effective allow_origins=%s allow_origin_regex=%s",
    settings.cors_origins_list,
    settings.cors_allow_origin_regex,
)

# Include routers
from app.api.auth import router as auth_router
from app.api.oauth import router as oauth_router
from app.api.shipments import router as shipments_router
from app.api.tracking import router as tracking_router
from app.api.analytics import router as analytics_router
from app.api.admin import router as admin_router
from app.api.billing import router as billing_router
from app.api.tenants import router as tenants_router
from app.api.public import router as public_router
from app.api.customer import router as customer_router
from app.api.geocoding import router as geocoding_router
from app.api.notifications import router as notifications_router
from app.api.warehouses import router as warehouses_router
from app.api.audit import router as audit_router
from app.api.rbac import router as rbac_router
from app.api.platform_admin import router as platform_admin_router
from app.api.warehouse_operations import router as warehouse_operations_router
from app.api.dispatch_operations import router as dispatch_operations_router
from app.api.sales_operations import router as sales_operations_router
from app.api.ai import router as ai_router
from app.api.files import router as files_router
from app.websocket.manager import websocket_endpoint

app.include_router(auth_router, prefix="/api/v1/auth", tags=["auth"])
app.include_router(oauth_router, prefix="/api/v1/auth", tags=["oauth"])
app.include_router(shipments_router, prefix="/api/v1/shipments", tags=["shipments"])
app.include_router(tracking_router, prefix="/api/v1/tracking", tags=["tracking"])
app.include_router(analytics_router, prefix="/api/v1/analytics", tags=["analytics"])
app.include_router(admin_router, prefix="/api/v1/admin", tags=["admin"])
app.include_router(billing_router, prefix="/api/v1/billing", tags=["billing"])
app.include_router(tenants_router, prefix="/api/v1/tenants", tags=["tenants"])
app.include_router(public_router, prefix="/api/v1/public", tags=["public"])
app.include_router(customer_router, prefix="/api/v1/customer", tags=["recipient"])
app.include_router(geocoding_router, prefix="/api/v1/geocoding", tags=["geocoding"])
app.include_router(
    notifications_router, prefix="/api/v1/notifications", tags=["notifications"]
)
app.include_router(warehouses_router, prefix="/api/v1/warehouses", tags=["warehouses"])
app.include_router(audit_router, prefix="/api/v1/audit", tags=["audit"])
app.include_router(rbac_router, prefix="/api/v1/rbac", tags=["rbac"])
app.include_router(
    platform_admin_router, prefix="/api/v1/admin/platform", tags=["platform"]
)
app.include_router(
    warehouse_operations_router,
    prefix="/api/v1/warehouse-ops",
    tags=["warehouse-operations"],
)
app.include_router(
    dispatch_operations_router,
    prefix="/api/v1/dispatch-ops",
    tags=["dispatch-operations"],
)
app.include_router(
    sales_operations_router,
    prefix="/api/v1/sales-ops",
    tags=["sales-operations"],
)
app.include_router(ai_router, prefix="/api/v1/ai", tags=["ai"])
app.include_router(files_router, prefix="/api/v1/files", tags=["files"])

app.add_api_websocket_route("/ws", websocket_endpoint)


# Health check endpoint
@app.get("/health", tags=["System"])
async def health_check():
    """System health status check (includes database connectivity)."""
    db_ok = False
    try:
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        db_ok = True
    except Exception as exc:
        logger.warning("Health DB check failed: %s", exc)
    redis_ok = await RedisManager.ping()
    REDIS_HEALTH.set(1 if redis_ok else 0)
    DB_HEALTH.set(1 if db_ok else 0)
    payload = {
        "status": "healthy" if db_ok else "degraded",
        "database": "connected" if db_ok else "unavailable",
        "redis": "connected" if redis_ok else "unavailable",
        "version": settings.APP_VERSION,
        "environment": settings.ENVIRONMENT,
        "db_pool": get_pool_metrics(),
        "cache_metrics": cache_service.metrics.__dict__,
    }
    if settings.ENVIRONMENT == "development":
        payload["notify_config"] = {
            "email_enabled": settings.EMAIL_ENABLED,
            "smtp_host_configured": bool(settings.SMTP_HOST and settings.EMAIL_FROM),
            "smtp_transport": (
                "ssl"
                if settings.SMTP_USE_SSL
                else ("starttls" if settings.SMTP_USE_TLS else "plain")
            ),
            "notification_mobile_dev_mock": settings.NOTIFICATION_MOBILE_DEV_MOCK,
            "whatsapp_enabled": settings.WHATSAPP_ENABLED,
            "sms_enabled": settings.SMS_ENABLED,
            "twilio_account_configured": bool(settings.TWILIO_ACCOUNT_SID),
        }
    return payload


@app.get("/live", tags=["System"])
async def liveness_check():
    return {"status": "alive", "version": settings.APP_VERSION}


@app.get("/ready", tags=["System"])
async def readiness_check():
    db_ok = False
    redis_ok = await RedisManager.ping()
    try:
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        db_ok = True
    except Exception as exc:
        logger.warning("Readiness DB check failed: %s", exc)
    ready = db_ok and redis_ok
    REDIS_HEALTH.set(1 if redis_ok else 0)
    DB_HEALTH.set(1 if db_ok else 0)
    return {
        "status": "ready" if ready else "not_ready",
        "database": "connected" if db_ok else "unavailable",
        "redis": "connected" if redis_ok else "unavailable",
    }


@app.get("/metrics", tags=["System"])
async def metrics():
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


@app.get("/", tags=["System"])
async def root():
    """API root endpoint."""
    return {
        "name": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "docs": "/docs",
        "redoc": "/redoc",
    }


# Global exception handler
@app.exception_handler(Exception)
async def global_exception_handler(request, exc):
    """Handle unexpected errors."""
    logger.exception("Unhandled exception: %s", exc)
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error"},
        headers=cors_headers_for_request(request),
    )


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000)
