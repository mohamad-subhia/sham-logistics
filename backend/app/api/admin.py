from datetime import datetime, timezone
import time
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, text, func
from uuid import UUID
from app.core.database import get_db
from app.core.redis import RedisManager
from app.api.deps import require_permission, require_platform_operator, require_role
from app.models.user import User, UserRole
from app.models.tenant import Tenant, BillingPlan
from app.models.shipment import Shipment, ShipmentStatus
from app.models.billing import BillingPlanModel
from app.rbac.permissions import Permission
from app.websocket.manager import manager as ws_manager

router = APIRouter()


@router.get("/tenants")
async def list_tenants(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission(Permission.PLATFORM_MANAGE_TENANTS)),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=500),
):
    """
    List all tenants in the system (platform operators only).

    Returns paginated tenant list with key metrics.
    """
    result = await db.execute(select(Tenant))
    tenants = result.scalars().all()
    total = len(tenants)

    tenants_paginated = tenants[skip : skip + limit]

    return {
        "total": total,
        "page": skip // limit + 1 if limit > 0 else 1,
        "page_size": limit,
        "tenants": [
            {
                "id": str(t.id),
                "name": t.name,
                "slug": t.slug,
                "plan": t.plan.value,
                "is_active": t.is_active,
                "max_shipments": t.max_shipments,
                "max_users": t.max_users,
                "ai_enabled": t.ai_enabled,
                "real_time_tracking": t.real_time_tracking,
                "created_at": t.created_at.isoformat(),
                "updated_at": t.updated_at.isoformat(),
            }
            for t in tenants_paginated
        ],
    }


@router.get("/tenants/{tenant_id}")
async def get_tenant(
    tenant_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission(Permission.PLATFORM_MANAGE_TENANTS)),
):
    """Get detailed information about a specific tenant."""
    result = await db.execute(select(Tenant).where(Tenant.id == tenant_id))
    tenant = result.scalar_one_or_none()

    if not tenant:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Tenant not found",
        )

    shipment_result = await db.execute(
        select(Shipment).where(Shipment.tenant_id == tenant_id)
    )
    tenant_shipments = shipment_result.scalars().all()

    return {
        "id": str(tenant.id),
        "name": tenant.name,
        "slug": tenant.slug,
        "plan": tenant.plan.value,
        "is_active": tenant.is_active,
        "logo_url": tenant.logo_url,
        "website": tenant.website,
        "max_shipments": tenant.max_shipments,
        "max_users": tenant.max_users,
        "ai_enabled": tenant.ai_enabled,
        "real_time_tracking": tenant.real_time_tracking,
        "features": tenant.features,
        "shipment_count": len(tenant_shipments),
        "user_count": len(tenant.users),
        "created_at": tenant.created_at.isoformat(),
        "updated_at": tenant.updated_at.isoformat(),
    }


@router.put("/tenants/{tenant_id}")
async def update_tenant(
    tenant_id: UUID,
    name: str = Query(None),
    is_active: bool = Query(None),
    ai_enabled: bool = Query(None),
    real_time_tracking: bool = Query(None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission(Permission.PLATFORM_MANAGE_TENANTS)),
):
    """Update tenant configuration."""
    result = await db.execute(select(Tenant).where(Tenant.id == tenant_id))
    tenant = result.scalar_one_or_none()

    if not tenant:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Tenant not found",
        )

    if name:
        tenant.name = name
    if is_active is not None:
        tenant.is_active = is_active
    if ai_enabled is not None:
        tenant.ai_enabled = ai_enabled
    if real_time_tracking is not None:
        tenant.real_time_tracking = real_time_tracking

    await db.commit()
    await db.refresh(tenant)

    return {"id": str(tenant.id), "name": tenant.name, "updated_at": tenant.updated_at.isoformat()}


@router.get("/system/health")
async def get_system_health(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_platform_operator),
):
    """
    Get system health status and metrics (platform operators only).

    Returns:
    - Active tenants and users
    - Shipment statistics
    - WebSocket connection stats
    """
    tenants_result = await db.execute(select(Tenant).where(Tenant.is_active == True))
    active_tenants = len(tenants_result.scalars().all())

    users_result = await db.execute(select(User).where(User.is_active == True))
    active_users = len(users_result.scalars().all())

    shipments_result = await db.execute(select(Shipment))
    all_shipments = shipments_result.scalars().all()

    in_transit = sum(
        1 for s in all_shipments if s.status == ShipmentStatus.IN_TRANSIT
    )
    delivered = sum(
        1 for s in all_shipments if s.status == ShipmentStatus.DELIVERED
    )
    delayed = sum(1 for s in all_shipments if s.status == ShipmentStatus.DELAYED)

    ws_stats = ws_manager.get_connection_stats()

    db_status = "ok"
    db_latency_ms: float | None = None
    try:
        t0 = time.perf_counter()
        await db.execute(text("SELECT 1"))
        db_latency_ms = (time.perf_counter() - t0) * 1000
    except Exception:
        db_status = "error"

    redis_status = "ok" if await RedisManager.ping() else "error"
    overall = "healthy" if db_status == "ok" and redis_status == "ok" else "degraded"

    return {
        "status": overall,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "database": {"status": db_status, "latency_ms": db_latency_ms},
        "redis": {"status": redis_status},
        "system": {
            "active_tenants": active_tenants,
            "active_users": active_users,
            "total_shipments": len(all_shipments),
            "shipments_in_transit": in_transit,
            "shipments_delivered": delivered,
            "shipments_delayed": delayed,
        },
        "websocket": ws_stats,
    }


@router.get("/system/connections")
async def get_connections(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_platform_operator),
):
    """Get active WebSocket connections statistics (platform operators only)."""
    stats = ws_manager.get_connection_stats()
    return {
        "total_connections": stats["total_connections"],
        "total_tenants_connected": stats["total_tenants"],
        "total_shipments_subscribed": stats["total_shipments_subscribed"],
        "connections_by_tenant": stats["tenants"],
    }


@router.post("/seed")
async def seed_demo_data(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.SUPER_ADMIN)),
):
    """
    Seed the database with demo data for testing.

    Creates:
    - 3 demo tenants with different plans
    - Sample users with various roles
    - Sample shipments in different states
    - Billing plans
    """
    from app.models.billing import Subscription, BillingPlanModel
    from datetime import timedelta
    from app.core.security import get_password_hash

    try:
        billing_plans = [
            BillingPlanModel(
                name="Free",
                plan_type=BillingPlan.FREE,
                price_monthly=0,
                price_yearly=0,
                max_shipments=100,
                max_users=5,
                max_ai_requests=10,
                features=["basic_tracking"],
                is_active=True,
            ),
            BillingPlanModel(
                name="Pro",
                plan_type=BillingPlan.PRO,
                price_monthly=29,
                price_yearly=290,
                max_shipments=2000,
                max_users=25,
                max_ai_requests=500,
                features=[
                    "advanced_tracking",
                    "ai_predictions",
                    "api_access",
                ],
                is_active=True,
            ),
            BillingPlanModel(
                name="Enterprise",
                plan_type=BillingPlan.ENTERPRISE,
                price_monthly=149,
                price_yearly=1490,
                max_shipments=-1,
                max_users=-1,
                max_ai_requests=-1,
                features=[
                    "all_features",
                    "dedicated_support",
                    "sso",
                ],
                is_active=True,
            ),
        ]

        for plan in billing_plans:
            db.add(plan)

        tenants = [
            Tenant(
                name="TechLogistics Inc",
                slug="techlogistics",
                plan=BillingPlan.PRO,
                is_active=True,
                max_shipments=2000,
                max_users=25,
                ai_enabled=True,
                real_time_tracking=True,
            ),
            Tenant(
                name="FastShip Global",
                slug="fastship",
                plan=BillingPlan.ENTERPRISE,
                is_active=True,
                max_shipments=-1,
                max_users=-1,
                ai_enabled=True,
                real_time_tracking=True,
            ),
            Tenant(
                name="LocalDeliveries",
                slug="localdeliveries",
                plan=BillingPlan.FREE,
                is_active=True,
                max_shipments=100,
                max_users=5,
                ai_enabled=False,
                real_time_tracking=True,
            ),
        ]

        for tenant in tenants:
            db.add(tenant)

        await db.flush()

        for tenant in tenants:
            manager_user = User(
                email=f"manager@{tenant.slug}.com",
                hashed_password=get_password_hash("password123"),
                full_name="Logistics Manager",
                role=UserRole.LOGISTICS_MANAGER,
                tenant_id=tenant.id,
                is_active=True,
                is_verified=True,
            )

            driver_user = User(
                email=f"driver@{tenant.slug}.com",
                hashed_password=get_password_hash("password123"),
                full_name="John Driver",
                role=UserRole.DRIVER,
                tenant_id=tenant.id,
                is_active=True,
                is_verified=True,
            )

            customer_user = User(
                email=f"customer@{tenant.slug}.com",
                hashed_password=get_password_hash("password123"),
                full_name="Jane Customer",
                role=UserRole.CUSTOMER,
                tenant_id=tenant.id,
                is_active=True,
                is_verified=True,
            )

            db.add(manager_user)
            db.add(driver_user)
            db.add(customer_user)

            await db.flush()

            plan = next(
                p for p in billing_plans if p.plan_type == tenant.plan
            )

            subscription = Subscription(
                tenant_id=tenant.id,
                plan_id=plan.id,
                status="active",
                current_period_start=datetime.now(timezone.utc),
                current_period_end=datetime.now(timezone.utc)
                + timedelta(days=30),
                monthly_price=plan.price_monthly,
                auto_renew=True,
            )
            db.add(subscription)

            for i in range(3):
                shipment = Shipment(
                    tenant_id=tenant.id,
                    tracking_number=f"DEMO-{tenant.slug.upper()}-{i:05d}",
                    status=[
                        ShipmentStatus.CREATED,
                        ShipmentStatus.IN_TRANSIT,
                        ShipmentStatus.DELIVERED,
                    ][i],
                    origin={
                        "lat": 40.7128 + (i * 0.1),
                        "lng": -74.0060 + (i * 0.1),
                        "address": f"123 Main St, NYC",
                        "city": "New York",
                        "country": "USA",
                    },
                    destination={
                        "lat": 34.0522 + (i * 0.1),
                        "lng": -118.2437 + (i * 0.1),
                        "address": f"456 Oak Ave, LA",
                        "city": "Los Angeles",
                        "country": "USA",
                    },
                    current_location={
                        "lat": 40.7128 + (i * 0.05),
                        "lng": -74.0060 + (i * 0.05),
                        "address": "In Transit",
                    },
                    customer_id=customer_user.id,
                    driver_id=driver_user.id if i > 0 else None,
                    estimated_delivery=datetime.now(timezone.utc)
                    + timedelta(days=2),
                    weight_kg=10 + i,
                    package_type="box",
                    description=f"Demo package {i}",
                    base_price=50 + (i * 10),
                    total_price=60 + (i * 10),
                    notes=f"Demo shipment {i}",
                    is_urgent=i == 0,
                    ai_risk_score=0.2 + (i * 0.2),
                    ai_delay_probability=0.1 + (i * 0.15),
                )
                db.add(shipment)

        await db.commit()

        return {
            "status": "success",
            "message": "Demo data seeded successfully",
            "tenants_created": len(tenants),
            "plans_created": len(billing_plans),
        }

    except Exception as e:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to seed data: {str(e)}",
        )
