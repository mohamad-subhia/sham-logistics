"""Shared helpers for HTTP integration tests."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import create_access_token, get_password_hash
from app.models.customer_membership import CustomerTenantMembership
from app.models.notification import Notification
from app.models.shipment import ShipmentStatus
from app.models.tenant import BillingPlan, Tenant
from app.models.user import User, UserRole
from app.models.warehouse import Warehouse
from app.services.notification_service import NotificationService
from app.services.shipment_service import ShipmentService

INTEGRATION_TEST_PASSWORD = "integration-test-password"


async def login_via_http(client, email: str, password: str = INTEGRATION_TEST_PASSWORD) -> dict:
    """POST /api/v1/auth/login and return JSON body (tokens + user)."""
    response = await client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    assert response.status_code == 200, response.text
    return response.json()


def auth_headers_for_user(user: User) -> dict[str, str]:
    token = create_access_token(
        {"sub": str(user.id), "email": user.email, "role": user.role.value}
    )
    return {"Authorization": f"Bearer {token}"}


async def create_tenant(
    db: AsyncSession,
    *,
    name: str | None = None,
    slug: str | None = None,
) -> Tenant:
    tenant = Tenant(
        id=uuid4(),
        name=name or f"Tenant {uuid4().hex[:6]}",
        slug=slug or f"tenant-{uuid4().hex[:10]}",
        plan=BillingPlan.FREE,
        is_active=True,
    )
    db.add(tenant)
    await db.flush()
    return tenant


async def create_user(
    db: AsyncSession,
    *,
    tenant_id: UUID | None,
    role: UserRole,
    email: str | None = None,
    is_active: bool = True,
) -> User:
    user = User(
        email=email or f"{role.value}-{uuid4().hex[:8]}@example.com",
        hashed_password=get_password_hash(INTEGRATION_TEST_PASSWORD),
        full_name=f"Integration {role.value}",
        role=role,
        tenant_id=tenant_id,
        is_active=is_active,
        is_verified=True,
    )
    db.add(user)
    await db.flush()
    return user


async def create_warehouse(db: AsyncSession, tenant_id: UUID, name: str = "WH-1") -> Warehouse:
    wh = Warehouse(
        tenant_id=tenant_id,
        name=name,
        address="123 Test St",
        is_active=True,
    )
    db.add(wh)
    await db.flush()
    return wh


async def create_portal_user(
    db: AsyncSession,
    *,
    email: str | None = None,
) -> User:
    """Standalone recipient account (tenant_id NULL) for /api/v1/customer/shipments."""
    return await create_user(
        db,
        tenant_id=None,
        role=UserRole.CUSTOMER,
        email=email or f"portal-{uuid4().hex[:8]}@example.com",
    )


async def link_portal_membership(
    db: AsyncSession,
    *,
    portal_user: User,
    tenant_customer_user: User,
    tenant_id: UUID,
) -> CustomerTenantMembership:
    membership = CustomerTenantMembership(
        portal_user_id=portal_user.id,
        tenant_customer_user_id=tenant_customer_user.id,
        tenant_id=tenant_id,
    )
    db.add(membership)
    await db.flush()
    return membership


async def create_notification(
    db: AsyncSession,
    *,
    tenant_id: UUID,
    status: str,
    channel: str = "email",
    recipient: str = "recipient@example.com",
    body: str = "Integration test notification body",
    subject: str | None = "Test subject",
    shipment_id: UUID | None = None,
    error_message: str | None = None,
) -> Notification:
    svc = NotificationService(db)
    return await svc.record_notification(
        tenant_id=tenant_id,
        channel=channel,
        recipient=recipient,
        body=body,
        status=status,
        subject=subject,
        shipment_id=shipment_id,
        error_message=error_message,
    )


def tracking_location_payload(
    shipment_id: UUID,
    *,
    latitude: float = 33.5138,
    longitude: float = 36.2765,
    status: str = "in_transit",
) -> dict[str, Any]:
    return {
        "shipment_id": str(shipment_id),
        "status": status,
        "location": {
            "lat": latitude,
            "lng": longitude,
            "address": "GPS point",
        },
        "latitude": latitude,
        "longitude": longitude,
        "speed": 45.0,
        "heading": 90.0,
        "source": "GPS",
    }


def warehouse_create_payload(
    *,
    name: str = "Integration WH",
    address: str = "123 Warehouse Rd",
    city: str = "Damascus",
    country: str = "SY",
    capacity: int = 500,
) -> dict[str, Any]:
    return {
        "name": name,
        "address": address,
        "city": city,
        "country": country,
        "capacity": capacity,
        "is_active": True,
    }


async def create_shipment_via_service(
    db: AsyncSession,
    *,
    tenant_id: UUID,
    customer_id: UUID,
    driver_id: UUID | None = None,
    warehouse_id: UUID | None = None,
    notification_email: str | None = None,
) -> Any:
    svc = ShipmentService(db)
    now = datetime.now(timezone.utc)
    shipment = await svc.create_shipment(
        tenant_id=tenant_id,
        customer_id=customer_id,
        origin={"lat": 33.0, "lng": 36.0, "address": "Origin", "city": "Damascus"},
        destination={"lat": 33.5, "lng": 36.5, "address": "Destination", "city": "Aleppo"},
        estimated_delivery=now + timedelta(days=2),
        weight_kg=2.5,
        package_type="box",
        description="HTTP integration shipment",
        base_price=10.0,
        total_price=12.0,
        driver_id=driver_id,
    )
    assert shipment is not None
    if warehouse_id is not None:
        shipment.warehouse_id = warehouse_id
        await db.flush()
    if notification_email is not None:
        shipment.notification_email = notification_email
        await db.flush()
    return shipment


def minimal_shipment_create_payload(customer_id: UUID) -> dict[str, Any]:
    eta = datetime.now(timezone.utc) + timedelta(days=3)
    return {
        "tracking_number": f"HTTP-{uuid4().hex[:8].upper()}",
        "customer_id": str(customer_id),
        "origin": {
            "lat": 33.5138,
            "lng": 36.2765,
            "address": "Umayyad Square",
            "city": "Damascus",
        },
        "destination": {
            "lat": 34.7324,
            "lng": 36.7137,
            "address": "Clock Tower",
            "city": "Homs",
        },
        "estimated_delivery": eta.isoformat(),
        "weight_kg": 4.0,
        "package_type": "parcel",
        "description": "HTTP integration create",
        "base_price": 15.0,
        "total_price": 18.0,
    }


async def assign_driver_via_service(
    db: AsyncSession,
    *,
    shipment_id: UUID,
    tenant_id: UUID,
    driver_id: UUID,
) -> Any:
    svc = ShipmentService(db)
    shipment = await svc.assign_driver(shipment_id, tenant_id, driver_id)
    assert shipment is not None
    assert shipment.status == ShipmentStatus.ASSIGNED
    return shipment
