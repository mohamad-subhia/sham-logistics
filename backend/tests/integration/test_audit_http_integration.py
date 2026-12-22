"""Extended Phase 11 audit validation — exports, RBAC, flows, timeline."""

from __future__ import annotations

from unittest.mock import AsyncMock

import pytest
from uuid import UUID, uuid4
from sqlalchemy import func, select

from app.models.audit_log import AuditLog
from app.models.entity_activity_log import EntityActivityLog
from app.models.notification import Notification
from app.models.shipment_change_log import ShipmentChangeLog
from app.models.user import User, UserRole
from tests.integration.helpers import (
    auth_headers_for_user,
    create_tenant,
    create_user,
    minimal_shipment_create_payload,
)

pytestmark = pytest.mark.integration


def _assert_audit_row(row: AuditLog, *, action: str, entity_type: str) -> None:
    assert row.action == action
    assert row.entity_type == entity_type
    assert row.actor_user_id is not None
    assert row.actor_role is not None
    assert row.created_at is not None


@pytest.mark.asyncio
async def test_login_writes_audit_with_actor_fields(
    integration_client,
    db_session,
    test_admin_user: User,
):
    response = await integration_client.post(
        "/api/v1/auth/login",
        json={"email": test_admin_user.email, "password": "integration-test-password"},
    )
    assert response.status_code == 200
    count = await db_session.scalar(
        select(func.count())
        .select_from(AuditLog)
        .where(
            AuditLog.action == "login_success",
            AuditLog.actor_user_id == test_admin_user.id,
            AuditLog.actor_role == test_admin_user.role.value,
        )
    )
    assert count >= 1


@pytest.mark.asyncio
async def test_shipment_create_writes_audit_and_change_logs(
    integration_client,
    db_session,
    test_tenant,
    test_admin_user: User,
    test_customer_user: User,
):
    payload = minimal_shipment_create_payload(test_customer_user.id)
    headers = auth_headers_for_user(test_admin_user)
    response = await integration_client.post(
        "/api/v1/shipments", json=payload, headers=headers
    )
    assert response.status_code == 201
    shipment_id = UUID(response.json()["id"])
    audit_count = await db_session.scalar(
        select(func.count())
        .select_from(AuditLog)
        .where(
            AuditLog.tenant_id == test_tenant.id,
            AuditLog.entity_type == "shipment",
            AuditLog.entity_id == shipment_id,
            AuditLog.action == "create",
        )
    )
    assert audit_count == 1
    change_count = await db_session.scalar(
        select(func.count())
        .select_from(ShipmentChangeLog)
        .where(
            ShipmentChangeLog.tenant_id == test_tenant.id,
            ShipmentChangeLog.shipment_id == shipment_id,
        )
    )
    assert change_count >= 1


@pytest.mark.asyncio
async def test_shipment_update_writes_audit(
    integration_client,
    db_session,
    test_admin_user: User,
    test_customer_user: User,
):
    headers = auth_headers_for_user(test_admin_user)
    create_resp = await integration_client.post(
        "/api/v1/shipments",
        json=minimal_shipment_create_payload(test_customer_user.id),
        headers=headers,
    )
    shipment_id = create_resp.json()["id"]
    update_resp = await integration_client.put(
        f"/api/v1/shipments/{shipment_id}",
        json={"notes": "audit validation note"},
        headers=headers,
    )
    assert update_resp.status_code == 200
    row = await db_session.scalar(
        select(AuditLog)
        .where(
            AuditLog.entity_id == UUID(shipment_id),
            AuditLog.action == "update",
            AuditLog.entity_type == "shipment",
        )
        .order_by(AuditLog.created_at.desc())
        .limit(1)
    )
    assert row is not None
    _assert_audit_row(row, action="update", entity_type="shipment")


@pytest.mark.asyncio
async def test_assign_driver_writes_audit(
    integration_client,
    db_session,
    test_admin_user: User,
    test_customer_user: User,
    test_driver_user: User,
):
    headers = auth_headers_for_user(test_admin_user)
    create_resp = await integration_client.post(
        "/api/v1/shipments",
        json=minimal_shipment_create_payload(test_customer_user.id),
        headers=headers,
    )
    shipment_id = create_resp.json()["id"]
    assign_resp = await integration_client.post(
        f"/api/v1/shipments/{shipment_id}/assign-driver",
        params={"driver_id": str(test_driver_user.id)},
        headers=headers,
    )
    assert assign_resp.status_code == 200
    count = await db_session.scalar(
        select(func.count())
        .select_from(AuditLog)
        .where(
            AuditLog.entity_id == UUID(shipment_id),
            AuditLog.action == "driver_assigned",
        )
    )
    assert count >= 1


@pytest.mark.asyncio
async def test_warehouse_create_update_write_audit(
    integration_client,
    db_session,
    test_admin_user: User,
):
    headers = auth_headers_for_user(test_admin_user)
    create_resp = await integration_client.post(
        "/api/v1/warehouses",
        json={"name": "Audit WH", "city": "Damascus", "country": "SY"},
        headers=headers,
    )
    assert create_resp.status_code == 201
    wh_id = UUID(create_resp.json()["id"])
    update_resp = await integration_client.patch(
        f"/api/v1/warehouses/{wh_id}",
        json={"notes": "validated"},
        headers=headers,
    )
    assert update_resp.status_code == 200
    actions = (
        await db_session.execute(
            select(AuditLog.action).where(
                AuditLog.entity_id == wh_id, AuditLog.entity_type == "warehouse"
            )
        )
    ).scalars().all()
    assert "create" in actions
    assert "update" in actions


@pytest.mark.asyncio
async def test_invite_member_writes_user_created_audit(
    integration_client,
    db_session,
    test_admin_user: User,
):
    headers = auth_headers_for_user(test_admin_user)
    resp = await integration_client.post(
        "/api/v1/tenants/me/members",
        json={
            "email": f"invited-{uuid4().hex[:8]}@example.com",
            "full_name": "Invited Driver",
            "password": "SecurePass1",
            "role": "driver",
        },
        headers=headers,
    )
    assert resp.status_code == 201
    user_id = UUID(resp.json()["id"])
    row = await db_session.scalar(
        select(AuditLog).where(
            AuditLog.entity_id == user_id,
            AuditLog.action == "user_created",
            AuditLog.entity_type == "user",
        )
    )
    assert row is not None
    assert row.actor_user_id == test_admin_user.id


@pytest.mark.asyncio
async def test_notification_retry_writes_audit(
    integration_client,
    db_session,
    test_tenant,
    test_admin_user: User,
    test_customer_user: User,
    monkeypatch,
):
    headers = auth_headers_for_user(test_admin_user)
    create = await integration_client.post(
        "/api/v1/shipments",
        json=minimal_shipment_create_payload(test_customer_user.id),
        headers=headers,
    )
    notification = Notification(
        tenant_id=test_tenant.id,
        shipment_id=UUID(create.json()["id"]),
        channel="email",
        recipient="fail@example.com",
        subject="Test",
        body="body",
        status="FAILED",
        error_message="simulated",
    )
    db_session.add(notification)
    await db_session.flush()
    monkeypatch.setattr(
        "app.services.notification_service.NotificationService.retry_failed_notification",
        AsyncMock(return_value=(notification, "TRK-1")),
    )
    resp = await integration_client.post(
        f"/api/v1/notifications/{notification.id}/retry",
        headers=headers,
    )
    assert resp.status_code == 200
    row = await db_session.scalar(
        select(AuditLog).where(
            AuditLog.action == "notification_retry",
            AuditLog.entity_id == notification.id,
        )
    )
    assert row is not None


@pytest.mark.asyncio
async def test_entity_activity_log_written_on_shipment_create(
    integration_client,
    test_admin_user: User,
    test_customer_user: User,
    db_session,
):
    headers = auth_headers_for_user(test_admin_user)
    resp = await integration_client.post(
        "/api/v1/shipments",
        json=minimal_shipment_create_payload(test_customer_user.id),
        headers=headers,
    )
    shipment_id = UUID(resp.json()["id"])
    count = await db_session.scalar(
        select(func.count())
        .select_from(EntityActivityLog)
        .where(
            EntityActivityLog.entity_id == shipment_id,
            EntityActivityLog.action == "create",
        )
    )
    assert count >= 1


@pytest.mark.asyncio
async def test_shipment_timeline_returns_status_and_change_events(
    integration_client,
    test_admin_user: User,
    test_customer_user: User,
):
    headers = auth_headers_for_user(test_admin_user)
    create_resp = await integration_client.post(
        "/api/v1/shipments",
        json=minimal_shipment_create_payload(test_customer_user.id),
        headers=headers,
    )
    shipment_id = create_resp.json()["id"]
    await integration_client.patch(
        f"/api/v1/shipments/{shipment_id}/status",
        json={"status": "cancelled", "notes": "audit test"},
        headers=headers,
    )
    timeline_resp = await integration_client.get(
        f"/api/v1/audit/shipments/{shipment_id}/timeline",
        headers=headers,
    )
    assert timeline_resp.status_code == 200
    assert timeline_resp.json()["total"] >= 2


@pytest.mark.asyncio
async def test_export_all_formats(
    integration_client,
    test_admin_user: User,
    test_customer_user: User,
):
    headers = auth_headers_for_user(test_admin_user)
    await integration_client.post(
        "/api/v1/shipments",
        json=minimal_shipment_create_payload(test_customer_user.id),
        headers=headers,
    )
    for fmt, expected in (("csv", b"occurred_at"), ("excel", b"PK"), ("pdf", b"%PDF")):
        resp = await integration_client.get(
            "/api/v1/audit/export", params={"format": fmt}, headers=headers
        )
        assert resp.status_code == 200
        assert expected in resp.content[:20] or expected in resp.content


@pytest.mark.asyncio
async def test_timeline_export_all_formats(
    integration_client,
    test_admin_user: User,
    test_customer_user: User,
):
    headers = auth_headers_for_user(test_admin_user)
    create = await integration_client.post(
        "/api/v1/shipments",
        json=minimal_shipment_create_payload(test_customer_user.id),
        headers=headers,
    )
    sid = create.json()["id"]
    for fmt in ("csv", "excel", "pdf"):
        resp = await integration_client.get(
            f"/api/v1/audit/shipments/{sid}/timeline/export",
            params={"format": fmt},
            headers=headers,
        )
        assert resp.status_code == 200


@pytest.mark.asyncio
async def test_warehouse_staff_cannot_query_audit_logs(
    integration_client,
    test_warehouse_staff_user: User,
):
    headers = auth_headers_for_user(test_warehouse_staff_user)
    assert (await integration_client.get("/api/v1/audit/logs", headers=headers)).status_code == 403
    assert (
        await integration_client.get(
            "/api/v1/audit/export", params={"format": "csv"}, headers=headers
        )
    ).status_code == 403


@pytest.mark.asyncio
async def test_driver_cannot_access_audit_logs(
    integration_client,
    test_driver_user: User,
):
    headers = auth_headers_for_user(test_driver_user)
    assert (await integration_client.get("/api/v1/audit/logs", headers=headers)).status_code == 403


@pytest.mark.asyncio
async def test_customer_cannot_access_audit_logs(
    integration_client,
    test_customer_user: User,
):
    headers = auth_headers_for_user(test_customer_user)
    assert (await integration_client.get("/api/v1/audit/logs", headers=headers)).status_code == 403


@pytest.mark.asyncio
async def test_manufacturer_cannot_access_audit_logs(
    integration_client,
    db_session,
    test_tenant,
):
    mfg = await create_user(db_session, tenant_id=test_tenant.id, role=UserRole.MANUFACTURER)
    headers = auth_headers_for_user(mfg)
    assert (await integration_client.get("/api/v1/audit/logs", headers=headers)).status_code == 403


@pytest.mark.asyncio
async def test_org_admin_cannot_see_other_tenant_shipment_timeline(
    integration_client,
    test_admin_user: User,
    test_customer_user: User,
    db_session,
):
    headers = auth_headers_for_user(test_admin_user)
    create_a = await integration_client.post(
        "/api/v1/shipments",
        json=minimal_shipment_create_payload(test_customer_user.id),
        headers=headers,
    )
    sid_a = create_a.json()["id"]
    tenant_b = await create_tenant(db_session, name="Audit B")
    admin_b = await create_user(db_session, tenant_id=tenant_b.id, role=UserRole.ORG_ADMIN)
    cross = await integration_client.get(
        f"/api/v1/audit/shipments/{sid_a}/timeline",
        headers=auth_headers_for_user(admin_b),
    )
    assert cross.status_code == 404


@pytest.mark.asyncio
async def test_audit_logs_filter_by_action(
    integration_client,
    test_admin_user: User,
    test_customer_user: User,
):
    headers = auth_headers_for_user(test_admin_user)
    await integration_client.post(
        "/api/v1/shipments",
        json=minimal_shipment_create_payload(test_customer_user.id),
        headers=headers,
    )
    resp = await integration_client.get(
        "/api/v1/audit/logs",
        params={"action": "create", "entity_type": "shipment"},
        headers=headers,
    )
    assert resp.status_code == 200
    for item in resp.json()["items"]:
        assert item["action"] == "create"
        assert item["entity_type"] == "shipment"


@pytest.mark.asyncio
async def test_logout_writes_audit_row(
    integration_client,
    db_session,
    test_admin_user: User,
):
    headers = auth_headers_for_user(test_admin_user)
    response = await integration_client.post("/api/v1/auth/logout", headers=headers)
    assert response.status_code == 204
    count = await db_session.scalar(
        select(func.count())
        .select_from(AuditLog)
        .where(
            AuditLog.actor_user_id == test_admin_user.id,
            AuditLog.action == "logout",
        )
    )
    assert count == 1


@pytest.mark.asyncio
async def test_audit_tenant_isolation_timeline(
    integration_client,
    db_session,
    test_admin_user: User,
    test_customer_user: User,
):
    headers = auth_headers_for_user(test_admin_user)
    create_resp = await integration_client.post(
        "/api/v1/shipments",
        json=minimal_shipment_create_payload(test_customer_user.id),
        headers=headers,
    )
    shipment_id = create_resp.json()["id"]
    tenant_b = await create_tenant(db_session, name="Audit Isolation B")
    admin_b = await create_user(
        db_session, tenant_id=tenant_b.id, role=UserRole.ORG_ADMIN
    )
    other_resp = await integration_client.get(
        f"/api/v1/audit/shipments/{shipment_id}/timeline",
        headers=auth_headers_for_user(admin_b),
    )
    assert other_resp.status_code == 404
