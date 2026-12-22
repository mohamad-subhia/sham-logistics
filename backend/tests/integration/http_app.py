"""FastAPI app for HTTP integration tests (no lifespan / create_all / Redis listener)."""

from __future__ import annotations

from fastapi import FastAPI

from app.api.admin import router as admin_router
from app.api.analytics import router as analytics_router
from app.api.auth import router as auth_router
from app.api.billing import router as billing_router
from app.api.customer import router as customer_router
from app.api.geocoding import router as geocoding_router
from app.api.notifications import router as notifications_router
from app.api.oauth import router as oauth_router
from app.api.public import router as public_router
from app.api.shipments import router as shipments_router
from app.api.tenants import router as tenants_router
from app.api.tracking import router as tracking_router
from app.api.warehouses import router as warehouses_router
from app.api.audit import router as audit_router
from app.api.rbac import router as rbac_router
from app.api.platform_admin import router as platform_admin_router
from app.api.warehouse_operations import router as warehouse_operations_router
from app.api.dispatch_operations import router as dispatch_operations_router
from app.api.sales_operations import router as sales_operations_router
from app.api.ai import router as ai_router


def create_integration_app() -> FastAPI:
    """Build the API app without startup DB bootstrap (tests use TEST_DATABASE_URL)."""
    app = FastAPI(title="Integration Test API")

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

    return app
