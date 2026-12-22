"""Phase 12 — user lifecycle audit integration tests."""

from __future__ import annotations

import re
from uuid import UUID

import pytest
from sqlalchemy import func, select

from app.models.audit_log import AuditLog
from app.models.user import User, UserRole
from tests.integration.helpers import auth_headers_for_user, create_user

pytestmark = pytest.mark.integration

UUID_PATTERN = re.compile(
    r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$",
    re.I,
)


@pytest.mark.asyncio
async def test_user_role_change_writes_audit_event(
    integration_client,
    db_session,
    test_tenant,
    test_admin_user: User,
):
    member = await create_user(
        db_session,
        tenant_id=test_tenant.id,
        role=UserRole.CUSTOMER,
        email=f"member-{UUID(int=0).hex[:8]}@example.com",
    )
    await db_session.flush()
    headers = auth_headers_for_user(test_admin_user)

    response = await integration_client.patch(
        f"/api/v1/tenants/me/members/{member.id}/role",
        json={"role": "driver"},
        headers=headers,
    )
    assert response.status_code == 200
    assert response.json()["role"] == "driver"

    row = await db_session.scalar(
        select(AuditLog)
        .where(
            AuditLog.action == "user_role_changed",
            AuditLog.entity_id == member.id,
            AuditLog.tenant_id == test_tenant.id,
            AuditLog.actor_user_id == test_admin_user.id,
        )
        .order_by(AuditLog.created_at.desc())
        .limit(1)
    )
    assert row is not None
    assert row.old_values["role"] == "customer"
    assert row.new_values["role"] == "driver"
    assert row.new_values["user_id"] == str(member.id)


@pytest.mark.asyncio
async def test_user_deactivation_writes_audit_event(
    integration_client,
    db_session,
    test_tenant,
    test_admin_user: User,
):
    member = await create_user(
        db_session,
        tenant_id=test_tenant.id,
        role=UserRole.DRIVER,
    )
    await db_session.flush()
    headers = auth_headers_for_user(test_admin_user)

    response = await integration_client.patch(
        f"/api/v1/tenants/me/members/{member.id}/status",
        json={"is_active": False, "reason": "left company"},
        headers=headers,
    )
    assert response.status_code == 200
    assert response.json()["is_active"] is False

    row = await db_session.scalar(
        select(AuditLog)
        .where(
            AuditLog.action == "user_deactivated",
            AuditLog.entity_id == member.id,
            AuditLog.tenant_id == test_tenant.id,
        )
        .limit(1)
    )
    assert row is not None
    assert row.old_values["is_active"] is True
    assert row.new_values["is_active"] is False
    assert row.new_values["reason"] == "left company"


@pytest.mark.asyncio
async def test_user_reactivation_writes_audit_event(
    integration_client,
    db_session,
    test_tenant,
    test_admin_user: User,
):
    member = await create_user(
        db_session,
        tenant_id=test_tenant.id,
        role=UserRole.DRIVER,
        is_active=False,
    )
    await db_session.flush()
    headers = auth_headers_for_user(test_admin_user)

    response = await integration_client.patch(
        f"/api/v1/tenants/me/members/{member.id}/status",
        json={"is_active": True},
        headers=headers,
    )
    assert response.status_code == 200

    count = await db_session.scalar(
        select(func.count())
        .select_from(AuditLog)
        .where(
            AuditLog.action == "user_reactivated",
            AuditLog.entity_id == member.id,
        )
    )
    assert count == 1


@pytest.mark.asyncio
async def test_public_tracking_never_returns_internal_uuid(
    integration_client, db_session, test_tenant
):
    customer = await create_user(db_session, tenant_id=test_tenant.id, role=UserRole.CUSTOMER)
    from tests.integration.helpers import create_shipment_via_service

    shipment = await create_shipment_via_service(
        db_session, tenant_id=test_tenant.id, customer_id=customer.id
    )

    response = await integration_client.get(
        f"/api/v1/public/track/{shipment.tracking_number}"
    )
    assert response.status_code == 200
    data = response.json()
    assert "id" not in data
    assert data["tracking_number"] == shipment.tracking_number

    hist = await integration_client.get(
        f"/api/v1/public/track/{shipment.tracking_number}/history"
    )
    assert hist.status_code == 200
    hist_data = hist.json()
    assert hist_data["tracking_number"] == shipment.tracking_number
    for event in hist_data.get("events", []):
        assert "id" not in event
        assert "sequence" in event

    dumped = str(data) + str(hist_data)
    assert str(shipment.id) not in dumped
