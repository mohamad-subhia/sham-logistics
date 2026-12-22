"""
Database seeding script for Sham Logistics.

Creates demo tenants, users, shipments, and billing plans for testing.

Usage:
    python scripts/seed.py
"""

import asyncio
import sys
from datetime import datetime, timezone, timedelta
from pathlib import Path
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

# Ensure the backend package is importable regardless of CWD.
BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.database import AsyncSessionLocal
from app.core.security import get_password_hash
from app.models.tenant import Tenant, BillingPlan
from app.models.user import User, UserRole
from app.models.shipment import Shipment, ShipmentStatus
from app.models.billing import BillingPlanModel, Subscription, SubscriptionStatus
from app.models.tracking import TrackingEvent

print("Starting database seeding...")

DEMO_TENANT_SLUG = "techlogistics"


async def ensure_billing_plans(db: AsyncSession) -> list[BillingPlanModel]:
    """Return FREE/PRO/ENTERPRISE rows, inserting any that are missing."""
    plan_candidates = [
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
                "webhooks",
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
                "custom_branding",
                "dedicated_infrastructure",
            ],
            is_active=True,
        ),
    ]
    result = await db.execute(select(BillingPlanModel))
    by_type = {p.plan_type: p for p in result.scalars().all()}
    billing_plans: list[BillingPlanModel] = []
    for candidate in plan_candidates:
        pt = candidate.plan_type
        if pt in by_type:
            existing = by_type[pt]
            existing.name = candidate.name
            existing.price_monthly = candidate.price_monthly
            existing.price_yearly = candidate.price_yearly
            existing.max_shipments = candidate.max_shipments
            existing.max_users = candidate.max_users
            existing.max_ai_requests = candidate.max_ai_requests
            existing.features = candidate.features
            existing.is_active = candidate.is_active
            billing_plans.append(existing)
        else:
            db.add(candidate)
            billing_plans.append(candidate)
            by_type[pt] = candidate
    await db.flush()
    return billing_plans


async def seed_database():
    """Seed the database with demo data."""
    async with AsyncSessionLocal() as db:
        try:
            print("Ensuring billing plans...")
            billing_plans = await ensure_billing_plans(db)

            existing_demo = await db.scalar(
                select(Tenant).where(Tenant.slug == DEMO_TENANT_SLUG)
            )
            if existing_demo is not None:
                await db.commit()
                print(
                    f"Demo data already present (tenant slug '{DEMO_TENANT_SLUG}'). "
                    "Nothing to do."
                )
                return True

            print("Creating tenants...")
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
                    features={
                        "route_optimization": True,
                        "predictive_analytics": True,
                    },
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
                    features={
                        "route_optimization": True,
                        "predictive_analytics": True,
                        "custom_branding": True,
                    },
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
                    features={},
                ),
            ]

            for tenant in tenants:
                db.add(tenant)

            await db.flush()

            print("Creating users...")
            # Build a per-tenant user index so we don't rely on lazy-loaded
            # relationships in the async session (which aren't populated by flush()).
            users_by_tenant: dict = {}
            shared_password = get_password_hash("Demo123!")

            for tenant in tenants:
                admin = User(
                    email=f"admin@{tenant.slug}.com",
                    hashed_password=shared_password,
                    full_name="Admin User",
                    role=UserRole.ADMIN,
                    tenant_id=tenant.id,
                    is_active=True,
                    is_verified=True,
                )

                manager = User(
                    email=f"manager@{tenant.slug}.com",
                    hashed_password=shared_password,
                    full_name="John Manager",
                    role=UserRole.LOGISTICS_MANAGER,
                    tenant_id=tenant.id,
                    is_active=True,
                    is_verified=True,
                )

                drivers = [
                    User(
                        email=f"driver{i}@{tenant.slug}.com",
                        hashed_password=shared_password,
                        full_name=f"Driver {i}",
                        role=UserRole.DRIVER,
                        tenant_id=tenant.id,
                        is_active=True,
                        is_verified=True,
                    )
                    for i in range(1, 4)
                ]

                customers = [
                    User(
                        email=f"customer{i}@{tenant.slug}.com",
                        hashed_password=shared_password,
                        full_name=f"Customer {i}",
                        role=UserRole.CUSTOMER,
                        tenant_id=tenant.id,
                        is_active=True,
                        is_verified=True,
                    )
                    for i in range(1, 6)
                ]

                db.add(admin)
                db.add(manager)
                for driver in drivers:
                    db.add(driver)
                for customer in customers:
                    db.add(customer)

                users_by_tenant[tenant.id] = {
                    "admin": admin,
                    "manager": manager,
                    "drivers": drivers,
                    "customers": customers,
                }

            await db.flush()

            print("Creating subscriptions...")
            for tenant in tenants:
                plan = next(p for p in billing_plans if p.plan_type == tenant.plan)

                subscription = Subscription(
                    tenant_id=tenant.id,
                    plan_id=plan.id,
                    status=SubscriptionStatus.ACTIVE,
                    current_period_start=datetime.now(timezone.utc),
                    current_period_end=datetime.now(timezone.utc)
                    + timedelta(days=30),
                    monthly_price=plan.price_monthly,
                    auto_renew=True,
                )
                db.add(subscription)

            await db.flush()

            print("Creating shipments...")
            locations = [
                ("New York", 40.7128, -74.0060),
                ("Los Angeles", 34.0522, -118.2437),
                ("Chicago", 41.8781, -87.6298),
                ("Houston", 29.7604, -95.3698),
                ("Phoenix", 33.4484, -112.0742),
                ("Miami", 25.7617, -80.1918),
                ("Seattle", 47.6062, -122.3321),
                ("Boston", 42.3601, -71.0589),
                ("Denver", 39.7392, -104.9903),
                ("San Francisco", 37.7749, -122.4194),
            ]

            shipment_count = 0
            tracking_count = 0
            now = datetime.now(timezone.utc)

            for tenant in tenants:
                tenant_users = users_by_tenant[tenant.id]
                drivers = tenant_users["drivers"]
                customers = tenant_users["customers"]

                for shipment_idx in range(15):
                    origin = locations[shipment_idx % len(locations)]
                    dest = locations[(shipment_idx + 1) % len(locations)]

                    status = [
                        ShipmentStatus.CREATED,
                        ShipmentStatus.PICKED_UP,
                        ShipmentStatus.IN_TRANSIT,
                        ShipmentStatus.DELIVERED,
                        ShipmentStatus.DELAYED,
                    ][shipment_idx % 5]

                    progress = 0.5 + (0.1 * (shipment_idx % 3))
                    current_lat = origin[1] + (dest[1] - origin[1]) * progress
                    current_lng = origin[2] + (dest[2] - origin[2]) * progress

                    shipment_uuid = uuid4()
                    shipment = Shipment(
                        id=shipment_uuid,
                        tenant_id=tenant.id,
                        tracking_number=f"DEMO-{tenant.slug.upper()}-{shipment_idx:05d}",
                        status=status,
                        origin={
                            "lat": origin[1],
                            "lng": origin[2],
                            "address": f"123 {origin[0]} St",
                            "city": origin[0],
                            "country": "USA",
                        },
                        destination={
                            "lat": dest[1],
                            "lng": dest[2],
                            "address": f"456 {dest[0]} Ave",
                            "city": dest[0],
                            "country": "USA",
                        },
                        current_location={
                            "lat": current_lat,
                            "lng": current_lng,
                            "address": "In Transit",
                        }
                        if status in (ShipmentStatus.PICKED_UP, ShipmentStatus.IN_TRANSIT, ShipmentStatus.DELAYED)
                        else None,
                        customer_id=customers[shipment_idx % len(customers)].id,
                        driver_id=drivers[shipment_idx % len(drivers)].id
                        if status != ShipmentStatus.CREATED
                        else None,
                        estimated_delivery=now + timedelta(days=2 + (shipment_idx % 5)),
                        pickup_time=now - timedelta(hours=12)
                        if status != ShipmentStatus.CREATED
                        else None,
                        actual_delivery=now
                        if status == ShipmentStatus.DELIVERED
                        else None,
                        weight_kg=5 + (shipment_idx % 20),
                        package_type=["box", "envelope", "pallet"][shipment_idx % 3],
                        description=f"Demo shipment {shipment_idx}",
                        base_price=50 + (shipment_idx * 5),
                        total_price=60 + (shipment_idx * 5),
                        notes="Sample shipment for testing",
                        is_urgent=shipment_idx % 5 == 0,
                        ai_risk_score=0.1 + ((shipment_idx % 5) * 0.15),
                        ai_delay_probability=0.05 + ((shipment_idx % 4) * 0.1),
                        ai_risk_factors=[
                            {
                                "name": "distance",
                                "impact": 0.3 + (shipment_idx % 3) * 0.2,
                                "description": "Long distance delivery",
                            },
                            {
                                "name": "traffic",
                                "impact": 0.2 + (shipment_idx % 2) * 0.3,
                                "description": "Potential traffic congestion",
                            },
                        ]
                        if shipment_idx % 2 == 0
                        else [],
                    )
                    db.add(shipment)
                    shipment_count += 1
                    # Flush so the FK (shipment_id) exists before we insert tracking events.
                    await db.flush()

                    # Generate a realistic tracking breadcrumb trail for anything that
                    # has progressed past "created".
                    if status == ShipmentStatus.CREATED:
                        continue

                    hops = 5 if status in (ShipmentStatus.IN_TRANSIT, ShipmentStatus.DELAYED) else 3
                    if status == ShipmentStatus.DELIVERED:
                        hops = 6

                    for hop_idx in range(hops):
                        t = hop_idx / max(hops - 1, 1)
                        lat = origin[1] + (dest[1] - origin[1]) * t
                        lng = origin[2] + (dest[2] - origin[2]) * t

                        if hop_idx == 0:
                            hop_status = ShipmentStatus.PICKED_UP
                            event_type = "status_change"
                        elif hop_idx == hops - 1 and status == ShipmentStatus.DELIVERED:
                            hop_status = ShipmentStatus.DELIVERED
                            event_type = "status_change"
                        else:
                            hop_status = ShipmentStatus.IN_TRANSIT
                            event_type = "location_update"

                        minutes_ago = (hops - hop_idx) * 90
                        event = TrackingEvent(
                            shipment_id=shipment_uuid,
                            tenant_id=tenant.id,
                            status=hop_status,
                            location={
                                "lat": lat,
                                "lng": lng,
                                "address": f"Checkpoint {hop_idx + 1}",
                            },
                            latitude=lat,
                            longitude=lng,
                            speed=45.0 + (hop_idx * 3.5),
                            heading=float((hop_idx * 37) % 360),
                            altitude=120.0,
                            event_type=event_type,
                            source="gps",
                            notes=f"Automated checkpoint {hop_idx + 1}",
                        )
                        # Manually backdate so the timeline makes sense.
                        event.created_at = now - timedelta(minutes=minutes_ago)
                        event.updated_at = event.created_at
                        db.add(event)
                        tracking_count += 1

            await db.commit()

            print("\nDatabase seeding completed successfully!")
            print(f"  - Billing Plans:  {len(billing_plans)}")
            print(f"  - Tenants:        {len(tenants)}")
            print(f"  - Shipments:      {shipment_count}")
            print(f"  - Tracking events:{tracking_count}")
            print("\nAll demo accounts share the password: Demo123!")
            print("\nYou can now log in with:")
            for tenant in tenants:
                print(f"\n  Tenant: {tenant.name}")
                print(f"    Admin:    admin@{tenant.slug}.com     / Demo123!")
                print(f"    Manager:  manager@{tenant.slug}.com   / Demo123!")
                print(f"    Driver:   driver1@{tenant.slug}.com   / Demo123!")
                print(f"    Customer: customer1@{tenant.slug}.com / Demo123!")

        except Exception as e:
            await db.rollback()
            print(f"Error seeding database: {str(e)}")
            import traceback

            traceback.print_exc()
            return False

        return True


if __name__ == "__main__":
    success = asyncio.run(seed_database())
    sys.exit(0 if success else 1)
