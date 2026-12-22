"""
Sham Logistics demo seed — MENA-themed shipments & customers.

What this script creates / upserts (idempotent — safe to run multiple times):

* Primary tenant "Sham Logistics" (slug: ``sham``) plus extra demo companies for platform admin.
* A small staff: 1 admin, 1 logistics manager, 3 drivers — all sharing password ``Demo123!``.
* 8 customers with Arabic-friendly names.
* ~20 shipments routed across real MENA corridors (Damascus, Aleppo, Latakia,
  Homs, Amman, Beirut, Dubai, Riyadh, Istanbul, Cairo) with ``SHAM-*``
  tracking numbers — including the three numbers the landing page demos:

      SHAM-ABC-123  (in_transit)
      SHAM-DEF-456  (picked_up)
      SHAM-GHI-789  (delivered)

* Realistic tracking-event breadcrumbs for everything past "created".

Usage:
    python backend/scripts/seed_sham.py
"""

from __future__ import annotations

import asyncio
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import uuid4

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

# Make the backend package importable regardless of where this is invoked from.
BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.database import AsyncSessionLocal  # noqa: E402
from app.core.security import get_password_hash  # noqa: E402
from app.models.billing import (  # noqa: E402
    BillingPlanModel,
    Subscription,
    SubscriptionStatus,
)
from app.models.shipment import Shipment, ShipmentStatus  # noqa: E402
from app.models.tenant import BillingPlan, Tenant  # noqa: E402
from app.models.tracking import TrackingEvent  # noqa: E402
from app.models.user import User, UserRole  # noqa: E402

SHAM_TENANT_SLUG = "sham"
SHARED_PASSWORD = "Demo123!"
PLATFORM_SUPERADMIN_EMAIL = "superadmin@sham-demo.com"

# Real MENA logistics endpoints: (city, country, lat, lng, address).
MENA_LOCATIONS: list[tuple[str, str, float, float, str]] = [
    ("Damascus", "Syria", 33.5138, 36.2765, "Al-Mazzeh Highway"),
    ("Aleppo", "Syria", 36.2021, 37.1343, "Industrial City"),
    ("Latakia", "Syria", 35.5138, 35.7914, "Port District"),
    ("Homs", "Syria", 34.7324, 36.7137, "Al-Waer Road"),
    ("Tartus", "Syria", 34.8951, 35.8867, "Port Highway"),
    ("Amman", "Jordan", 31.9454, 35.9284, "King Abdullah Industrial Estate"),
    ("Beirut", "Lebanon", 33.8938, 35.5018, "Hamra District"),
    ("Dubai", "UAE", 25.2048, 55.2708, "Jebel Ali Free Zone"),
    ("Riyadh", "Saudi Arabia", 24.7136, 46.6753, "Sulay Industrial"),
    ("Istanbul", "Turkey", 41.0082, 28.9784, "Ataturk Logistic Hub"),
    ("Cairo", "Egypt", 30.0444, 31.2357, "10th of Ramadan City"),
    ("Baghdad", "Iraq", 33.3152, 44.3661, "Al-Jihad Industrial"),
]

# Arabic-friendly demo customers. Names are common, phones are E.164-formatted.
DEMO_CUSTOMERS: list[tuple[str, str, str]] = [
    ("Hala Najjar", "hala.najjar@example.com", "+963991234567"),
    ("Omar Khaled", "omar.khaled@example.com", "+963991234568"),
    ("Layla Haddad", "layla.haddad@example.com", "+963991234569"),
    ("Karim Saleh", "karim.saleh@example.com", "+962791234567"),
    ("Noor Tarabichi", "noor.tarabichi@example.com", "+9613456789"),
    ("Rami Al-Khoury", "rami.alkhoury@example.com", "+971501234567"),
    ("Yasmin Al-Sayed", "yasmin.alsayed@example.com", "+966551234567"),
    ("Bashir Othman", "bashir.othman@example.com", "+905321234567"),
]


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def loc_dict(loc: tuple[str, str, float, float, str]) -> dict:
    city, country, lat, lng, address = loc
    return {
        "city": city,
        "country": country,
        "lat": lat,
        "lng": lng,
        "address": address,
    }


def between(start: tuple, end: tuple, t: float) -> dict:
    """Interpolate an `{lat, lng}` point between two ``MENA_LOCATIONS`` entries."""
    lat = start[2] + (end[2] - start[2]) * t
    lng = start[3] + (end[3] - start[3]) * t
    return {"lat": lat, "lng": lng, "address": "In transit"}


async def ensure_tenant_record(
    db: AsyncSession,
    *,
    slug: str,
    name: str,
    plan: BillingPlan,
    features: dict | None = None,
    website: str | None = None,
    max_shipments: int = -1,
    max_users: int = -1,
    ai_enabled: bool = True,
) -> Tenant:
    existing = await db.scalar(select(Tenant).where(Tenant.slug == slug))
    if existing is not None:
        return existing
    tenant = Tenant(
        name=name,
        slug=slug,
        plan=plan,
        is_active=True,
        max_shipments=max_shipments,
        max_users=max_users,
        ai_enabled=ai_enabled,
        real_time_tracking=True,
        website=website,
        features=features or {},
    )
    db.add(tenant)
    await db.flush()
    return tenant


async def ensure_tenant(db: AsyncSession) -> Tenant:
    return await ensure_tenant_record(
        db,
        slug=SHAM_TENANT_SLUG,
        name="Sham Logistics",
        plan=BillingPlan.ENTERPRISE,
        website="https://shamlogistics.example",
        features={
            "route_optimization": True,
            "predictive_analytics": True,
            "custom_branding": True,
        },
    )


async def ensure_user(
    db: AsyncSession,
    *,
    tenant_id,
    email: str,
    full_name: str,
    role: UserRole,
    phone: str | None = None,
) -> User:
    existing = await db.scalar(
        select(User).where(User.tenant_id == tenant_id, User.email == email)
    )
    if existing is not None:
        existing.hashed_password = get_password_hash(SHARED_PASSWORD)
        existing.failed_login_attempts = 0
        existing.locked_until = None
        existing.is_active = True
        existing.is_verified = True
        return existing
    user = User(
        email=email,
        hashed_password=get_password_hash(SHARED_PASSWORD),
        full_name=full_name,
        role=role,
        tenant_id=tenant_id,
        phone_number=phone,
        is_active=True,
        is_verified=True,
    )
    db.add(user)
    await db.flush()
    return user


async def ensure_subscription(
    db: AsyncSession, tenant: Tenant
) -> Subscription | None:
    existing = await db.scalar(
        select(Subscription).where(Subscription.tenant_id == tenant.id)
    )
    if existing is not None:
        return existing
    plan = await db.scalar(
        select(BillingPlanModel).where(BillingPlanModel.plan_type == tenant.plan)
    )
    if plan is None:
        return None
    sub = Subscription(
        tenant_id=tenant.id,
        plan_id=plan.id,
        status=SubscriptionStatus.ACTIVE,
        current_period_start=datetime.now(timezone.utc),
        current_period_end=datetime.now(timezone.utc) + timedelta(days=30),
        monthly_price=plan.price_monthly,
        auto_renew=True,
    )
    db.add(sub)
    await db.flush()
    return sub


# ---------------------------------------------------------------------------
# Shipment plan
# ---------------------------------------------------------------------------

# Each entry: tracking number, origin index, destination index, status, urgent.
SHIPMENT_PLAN: list[tuple[str, int, int, ShipmentStatus, bool]] = [
    # Landing-page demo numbers — these are referenced in
    # frontend/src/app/page.tsx → LiveTrackingSection.
    ("SHAM-ABC-123", 0, 1, ShipmentStatus.IN_TRANSIT, False),  # Damascus → Aleppo
    ("SHAM-DEF-456", 2, 1, ShipmentStatus.PICKED_UP, False),  # Latakia → Aleppo
    ("SHAM-GHI-789", 3, 11, ShipmentStatus.DELIVERED, False),  # Homs → Baghdad
    # General fleet
    ("SHAM-9032", 0, 5, ShipmentStatus.IN_TRANSIT, True),  # Damascus → Amman
    ("SHAM-7741", 5, 7, ShipmentStatus.IN_TRANSIT, False),  # Amman → Dubai
    ("SHAM-6510", 2, 6, ShipmentStatus.PICKED_UP, False),  # Latakia → Beirut
    ("SHAM-4488", 1, 9, ShipmentStatus.DELAYED, False),  # Aleppo → Istanbul
    ("SHAM-3219", 6, 10, ShipmentStatus.IN_TRANSIT, False),  # Beirut → Cairo
    ("SHAM-2810", 8, 7, ShipmentStatus.DELIVERED, True),  # Riyadh → Dubai
    ("SHAM-2031", 7, 5, ShipmentStatus.DELIVERED, False),  # Dubai → Amman
    ("SHAM-1672", 4, 0, ShipmentStatus.PICKED_UP, False),  # Tartus → Damascus
    ("SHAM-1490", 9, 1, ShipmentStatus.IN_TRANSIT, True),  # Istanbul → Aleppo
    ("SHAM-1283", 0, 10, ShipmentStatus.CREATED, False),  # Damascus → Cairo
    ("SHAM-1145", 3, 8, ShipmentStatus.IN_TRANSIT, False),  # Homs → Riyadh
    ("SHAM-1027", 5, 6, ShipmentStatus.DELIVERED, False),  # Amman → Beirut
    ("SHAM-0918", 11, 0, ShipmentStatus.DELAYED, True),  # Baghdad → Damascus
    ("SHAM-0833", 1, 2, ShipmentStatus.DELIVERED, False),  # Aleppo → Latakia
    ("SHAM-0712", 10, 5, ShipmentStatus.IN_TRANSIT, False),  # Cairo → Amman
    ("SHAM-0604", 7, 8, ShipmentStatus.PICKED_UP, False),  # Dubai → Riyadh
    ("SHAM-0511", 0, 9, ShipmentStatus.CREATED, False),  # Damascus → Istanbul
]

PACKAGE_TYPES = ["box", "envelope", "pallet", "container"]

# Extra companies visible in platform admin (multi-tenant demo).
EXTRA_TENANT_SPECS: list[dict] = [
    {
        "name": "TechLogistics Inc",
        "slug": "techlogistics",
        "plan": BillingPlan.PRO,
        "prefix": "TECH",
        "max_shipments": 2000,
        "max_users": 25,
        "features": {"route_optimization": True, "predictive_analytics": True},
    },
    {
        "name": "FastShip Global",
        "slug": "fastship",
        "plan": BillingPlan.ENTERPRISE,
        "prefix": "FAST",
        "max_shipments": -1,
        "max_users": -1,
        "features": {
            "route_optimization": True,
            "predictive_analytics": True,
            "custom_branding": True,
        },
    },
    {
        "name": "Local Deliveries",
        "slug": "localdeliveries",
        "plan": BillingPlan.FREE,
        "prefix": "LOC",
        "max_shipments": 100,
        "max_users": 5,
        "ai_enabled": False,
        "features": {},
    },
]

# origin_idx, dest_idx, status for lighter per-tenant fleets
MINI_SHIPMENT_ROUTES: list[tuple[int, int, ShipmentStatus]] = [
    (0, 1, ShipmentStatus.IN_TRANSIT),
    (2, 6, ShipmentStatus.PICKED_UP),
    (5, 7, ShipmentStatus.IN_TRANSIT),
    (7, 5, ShipmentStatus.DELIVERED),
    (1, 9, ShipmentStatus.DELAYED),
    (0, 10, ShipmentStatus.CREATED),
]


async def seed_extra_tenants(db: AsyncSession) -> int:
    """Ensure additional demo tenants (staff + sample shipments). Returns tenant count created this run."""
    created_tenants = 0
    now = datetime.now(timezone.utc)

    for spec in EXTRA_TENANT_SPECS:
        slug = spec["slug"]
        before = await db.scalar(select(Tenant).where(Tenant.slug == slug))
        tenant = await ensure_tenant_record(
            db,
            slug=slug,
            name=spec["name"],
            plan=spec["plan"],
            features=spec.get("features"),
            max_shipments=spec.get("max_shipments", -1),
            max_users=spec.get("max_users", -1),
            ai_enabled=spec.get("ai_enabled", True),
        )
        if before is None:
            created_tenants += 1

        admin = await ensure_user(
            db,
            tenant_id=tenant.id,
            email=f"admin@{slug}.com",
            full_name=f"{spec['name']} Admin",
            role=UserRole.ADMIN,
        )
        manager = await ensure_user(
            db,
            tenant_id=tenant.id,
            email=f"manager@{slug}.com",
            full_name=f"{spec['name']} Operations",
            role=UserRole.LOGISTICS_MANAGER,
        )
        driver = await ensure_user(
            db,
            tenant_id=tenant.id,
            email=f"driver1@{slug}.com",
            full_name=f"{spec['name']} Driver 1",
            role=UserRole.DRIVER,
        )
        customer = await ensure_user(
            db,
            tenant_id=tenant.id,
            email=f"customer1@{slug}.com",
            full_name=f"{spec['name']} Customer",
            role=UserRole.CUSTOMER,
        )
        _ = manager
        await ensure_subscription(db, tenant)

        prefix = spec["prefix"]
        for seq, (oi, di, status) in enumerate(MINI_SHIPMENT_ROUTES, start=1):
            tn = f"{prefix}-{seq:04d}"
            existing = await db.scalar(
                select(Shipment).where(Shipment.tracking_number == tn)
            )
            if existing is not None:
                continue

            origin_t = MENA_LOCATIONS[oi]
            dest_t = MENA_LOCATIONS[di]
            origin = loc_dict(origin_t)
            destination = loc_dict(dest_t)
            progress = {
                ShipmentStatus.CREATED: 0.0,
                ShipmentStatus.PICKED_UP: 0.08,
                ShipmentStatus.IN_TRANSIT: 0.5,
                ShipmentStatus.DELAYED: 0.6,
                ShipmentStatus.DELIVERED: 1.0,
            }.get(status, 0.0)
            current_loc = (
                None
                if status in (ShipmentStatus.CREATED, ShipmentStatus.DELIVERED)
                else between(origin_t, dest_t, progress)
            )
            shipment_uuid = uuid4()
            shipment = Shipment(
                id=shipment_uuid,
                tenant_id=tenant.id,
                tracking_number=tn,
                status=status,
                origin=origin,
                destination=destination,
                current_location=current_loc,
                customer_id=customer.id,
                driver_id=driver.id if status != ShipmentStatus.CREATED else None,
                created_by=admin.id,
                estimated_delivery=now + timedelta(days=2 + seq),
                pickup_time=(
                    now - timedelta(hours=6 + seq)
                    if status != ShipmentStatus.CREATED
                    else None
                ),
                actual_delivery=(
                    now - timedelta(hours=seq)
                    if status == ShipmentStatus.DELIVERED
                    else None
                ),
                weight_kg=3.0 + seq,
                package_type=PACKAGE_TYPES[seq % len(PACKAGE_TYPES)],
                description=f"{spec['name']}: {origin_t[0]} -> {dest_t[0]}",
                base_price=40.0 + (seq * 5),
                total_price=55.0 + (seq * 7),
                currency="USD",
                notes=f"Auto-seeded tenant fleet ({slug})",
                is_urgent=seq % 3 == 0,
            )
            db.add(shipment)
            await db.flush()

            if status == ShipmentStatus.CREATED:
                continue

            hops = 3 if status == ShipmentStatus.DELIVERED else 2
            for hop_idx in range(hops):
                t_frac = hop_idx / max(hops - 1, 1)
                lat = origin_t[2] + (dest_t[2] - origin_t[2]) * t_frac
                lng = origin_t[3] + (dest_t[3] - origin_t[3]) * t_frac
                hop_status = (
                    ShipmentStatus.PICKED_UP
                    if hop_idx == 0
                    else ShipmentStatus.DELIVERED
                    if hop_idx == hops - 1 and status == ShipmentStatus.DELIVERED
                    else ShipmentStatus.IN_TRANSIT
                )
                event_at = now - timedelta(minutes=(hops - hop_idx) * 90)
                db.add(
                    TrackingEvent(
                        shipment_id=shipment_uuid,
                        tenant_id=tenant.id,
                        status=hop_status,
                        location={
                            "lat": lat,
                            "lng": lng,
                            "address": f"{spec['name']} checkpoint {hop_idx + 1}",
                        },
                        latitude=lat,
                        longitude=lng,
                        speed=48.0 + hop_idx,
                        heading=float(hop_idx * 45),
                        altitude=100.0,
                        event_type="status_change" if hop_idx == 0 else "location_update",
                        source="gps",
                        notes=f"Seed {slug} hop {hop_idx + 1}",
                        event_time=event_at,
                        created_at=event_at,
                        updated_at=event_at,
                    )
                )

    return created_tenants


# Main seeding routine

async def seed_sham() -> bool:
    async with AsyncSessionLocal() as db:
        try:
            print("Ensuring Sham Logistics tenant...")
            tenant = await ensure_tenant(db)

            print("Ensuring staff users...")
            await ensure_user(
                db,
                tenant_id=tenant.id,
                email="admin@sham.com",
                full_name="Sham Admin",
                role=UserRole.ADMIN,
            )
            manager = await ensure_user(
                db,
                tenant_id=tenant.id,
                email="manager@sham.com",
                full_name="Operations Manager",
                role=UserRole.LOGISTICS_MANAGER,
            )
            _ = manager
            await ensure_user(
                db,
                tenant_id=tenant.id,
                email="dispatcher@sham.com",
                full_name="Dispatch Coordinator",
                role=UserRole.DISPATCHER,
            )
            await ensure_user(
                db,
                tenant_id=tenant.id,
                email="whmanager@sham.com",
                full_name="Warehouse Manager",
                role=UserRole.WAREHOUSE_MANAGER,
            )
            await ensure_user(
                db,
                tenant_id=tenant.id,
                email="staff@sham.com",
                full_name="Warehouse Staff Demo",
                role=UserRole.WAREHOUSE_STAFF,
            )
            await ensure_user(
                db,
                tenant_id=tenant.id,
                email="sales@sham.com",
                full_name="Sales Agent",
                role=UserRole.SALES_AGENT,
            )
            print("Ensuring platform super admin...")
            await ensure_user(
                db,
                tenant_id=None,
                email=PLATFORM_SUPERADMIN_EMAIL,
                full_name="Platform Super Admin",
                role=UserRole.SUPER_ADMIN,
            )

            drivers: list[User] = []
            for i in range(1, 4):
                drivers.append(
                    await ensure_user(
                        db,
                        tenant_id=tenant.id,
                        email=f"driver{i}@sham.com",
                        full_name=f"Driver {i}",
                        role=UserRole.DRIVER,
                    )
                )

            print("Ensuring customers...")
            customers: list[User] = []
            for name, email, phone in DEMO_CUSTOMERS:
                customers.append(
                    await ensure_user(
                        db,
                        tenant_id=tenant.id,
                        email=email,
                        full_name=name,
                        role=UserRole.CUSTOMER,
                        phone=phone,
                    )
                )

            print("Ensuring subscription...")
            await ensure_subscription(db, tenant)

            print("Seeding shipments + tracking events...")
            now = datetime.now(timezone.utc)
            created = 0
            tracking_events_created = 0
            skipped = 0

            for idx, (tn, oi, di, status, urgent) in enumerate(SHIPMENT_PLAN):
                # Idempotency: skip any tracking_number that already exists.
                existing = await db.scalar(
                    select(Shipment).where(Shipment.tracking_number == tn)
                )
                if existing is not None:
                    skipped += 1
                    continue

                origin_t = MENA_LOCATIONS[oi]
                dest_t = MENA_LOCATIONS[di]
                origin = loc_dict(origin_t)
                destination = loc_dict(dest_t)

                # Progress along the route depends on status.
                if status == ShipmentStatus.CREATED:
                    progress = 0.0
                elif status == ShipmentStatus.PICKED_UP:
                    progress = 0.05
                elif status == ShipmentStatus.IN_TRANSIT:
                    progress = 0.55
                elif status == ShipmentStatus.DELAYED:
                    progress = 0.65
                elif status == ShipmentStatus.DELIVERED:
                    progress = 1.0
                else:
                    progress = 0.0

                current_loc = (
                    None
                    if status in (ShipmentStatus.CREATED, ShipmentStatus.DELIVERED)
                    else between(origin_t, dest_t, progress)
                )

                customer = customers[idx % len(customers)]
                driver = (
                    drivers[idx % len(drivers)]
                    if status != ShipmentStatus.CREATED
                    else None
                )

                shipment_uuid = uuid4()
                shipment = Shipment(
                    id=shipment_uuid,
                    tenant_id=tenant.id,
                    tracking_number=tn,
                    status=status,
                    origin=origin,
                    destination=destination,
                    current_location=current_loc,
                    customer_id=customer.id,
                    driver_id=driver.id if driver else None,
                    estimated_delivery=now + timedelta(days=2 + (idx % 5)),
                    pickup_time=(
                        now - timedelta(hours=(8 + idx))
                        if status != ShipmentStatus.CREATED
                        else None
                    ),
                    actual_delivery=(
                        now - timedelta(hours=idx)
                        if status == ShipmentStatus.DELIVERED
                        else None
                    ),
                    weight_kg=4.5 + (idx % 25),
                    package_type=PACKAGE_TYPES[idx % len(PACKAGE_TYPES)],
                    description=(
                        f"Shipment from {origin_t[0]} to {dest_t[0]} "
                        f"({origin_t[1]} -> {dest_t[1]})"
                    ),
                    base_price=45 + (idx * 7),
                    total_price=60 + (idx * 9),
                    currency="USD",
                    notes=(
                        f"Auto-seeded MENA shipment via seed_sham.py "
                        f"(plan idx {idx})"
                    ),
                    is_urgent=urgent,
                    notification_email=customer.email,
                    notification_phone_e164=customer.phone_number,
                    notify_on_location_updates=True,
                    ai_risk_score=round(0.12 + ((idx % 6) * 0.11), 2),
                    ai_delay_probability=round(0.08 + ((idx % 5) * 0.09), 2),
                    ai_risk_factors=(
                        [
                            {
                                "name": "border_crossing",
                                "impact": 0.35,
                                "description": "Cross-border customs delay risk.",
                            },
                            {
                                "name": "weather",
                                "impact": 0.22,
                                "description": "Seasonal heat / sandstorm risk.",
                            },
                        ]
                        if idx % 2 == 0
                        else []
                    ),
                )
                db.add(shipment)
                await db.flush()
                created += 1

                # Build a sensible breadcrumb trail for anything past "created".
                if status == ShipmentStatus.CREATED:
                    continue

                if status == ShipmentStatus.DELIVERED:
                    hops = 6
                elif status in (ShipmentStatus.IN_TRANSIT, ShipmentStatus.DELAYED):
                    hops = 5
                else:
                    hops = 3

                for hop_idx in range(hops):
                    t = hop_idx / max(hops - 1, 1)
                    lat = origin_t[2] + (dest_t[2] - origin_t[2]) * t
                    lng = origin_t[3] + (dest_t[3] - origin_t[3]) * t

                    if hop_idx == 0:
                        hop_status = ShipmentStatus.PICKED_UP
                        event_type = "status_change"
                    elif hop_idx == hops - 1 and status == ShipmentStatus.DELIVERED:
                        hop_status = ShipmentStatus.DELIVERED
                        event_type = "status_change"
                    elif status == ShipmentStatus.DELAYED and hop_idx == hops - 2:
                        hop_status = ShipmentStatus.DELAYED
                        event_type = "status_change"
                    else:
                        hop_status = ShipmentStatus.IN_TRANSIT
                        event_type = "location_update"

                    minutes_ago = (hops - hop_idx) * 95
                    event_at = now - timedelta(minutes=minutes_ago)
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
                        speed=52.0 + (hop_idx * 2.5),
                        heading=float((hop_idx * 41) % 360),
                        altitude=110.0,
                        event_type=event_type,
                        source="gps",
                        notes=f"Auto-seeded checkpoint {hop_idx + 1} ({origin_t[0]} -> {dest_t[0]})",
                        event_time=event_at,
                    )
                    event.created_at = event_at
                    event.updated_at = event_at
                    db.add(event)
                    tracking_events_created += 1

            print("Ensuring additional demo tenants...")
            extra_created = await seed_extra_tenants(db)

            tenant_count = await db.scalar(select(func.count()).select_from(Tenant))

            await db.commit()

            print()
            print("Sham Logistics seed complete.")
            print(f"  Tenants total  : {tenant_count} (new this run: {extra_created})")
            print(f"  Primary tenant : {tenant.name} (slug={tenant.slug})")
            print(f"  Customers      : {len(customers)}")
            print(f"  Drivers        : {len(drivers)}")
            print(f"  Shipments new  : {created}")
            print(f"  Shipments seen : {skipped} (already present, left untouched)")
            print(f"  Tracking events: {tracking_events_created}")
            print()
            print("Demo login (shared password = Demo123!):")
            print(f"  Platform -> {PLATFORM_SUPERADMIN_EMAIL}  (/admin)")
            print("  Org admin -> admin@sham.com  (/dashboard)")
            print("  Also     -> admin@techlogistics.com, admin@fastship.com, admin@localdeliveries.com")
            print("  Manager  -> manager@sham.com")
            print("  Driver   -> driver1@sham.com")
            print("  Customer -> hala.najjar@example.com")
            print()
            print("Public tracking numbers you can paste into the landing page tracker:")
            print("  SHAM-ABC-123, SHAM-DEF-456, SHAM-GHI-789, SHAM-9032, SHAM-7741, ...")

        except Exception as exc:  # pragma: no cover — surface error to operator
            await db.rollback()
            print(f"Error seeding Sham Logistics: {exc}")
            import traceback

            traceback.print_exc()
            return False

        return True


if __name__ == "__main__":
    ok = asyncio.run(seed_sham())
    sys.exit(0 if ok else 1)
