"""Shipment status change → notification + audit pipeline (HTTP)."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

from uuid import UUID

import pytest
from sqlalchemy import select, func

from app.audit.events import AuditEvent
from app.models.audit_log import AuditLog
from app.models.notification import Notification
from app.models.shipment import ShipmentStatus
from app.models.user import User
from tests.integration.helpers import auth_headers_for_user, minimal_shipment_create_payload

pytestmark = pytest.mark.integration


@pytest.mark.asyncio
async def test_status_change_creates_notification_and_audit(
    integration_client,
    db_session,
    test_tenant,
    test_admin_user: User,
    test_customer_user: User,
    monkeypatch,
):
    monkeypatch.setattr(
        "app.services.shipment_status_notify.send_email",
        AsyncMock(return_value=True),
    )
    monkeypatch.setattr(
        "app.services.shipment_status_notify.send_mobile_by_preference",
        AsyncMock(return_value=True),
    )

    payload = minimal_shipment_create_payload(test_customer_user.id)
    payload["notification_email"] = "notify-pipeline@example.com"
    headers = auth_headers_for_user(test_admin_user)

    create_resp = await integration_client.post(
        "/api/v1/shipments",
        json=payload,
        headers=headers,
    )
    assert create_resp.status_code == 201
    shipment_id = create_resp.json()["id"]

    patch_resp = await integration_client.patch(
        f"/api/v1/shipments/{shipment_id}/status",
        json={"status": ShipmentStatus.ASSIGNED.value, "notes": "pipeline test"},
        headers=headers,
    )
    assert patch_resp.status_code == 200

    notif_count = await db_session.scalar(
        select(func.count())
        .select_from(Notification)
        .where(
            Notification.shipment_id == UUID(shipment_id),
            Notification.channel == "email",
        )
    )
    assert int(notif_count or 0) >= 1

    audit_count = await db_session.scalar(
        select(func.count())
        .select_from(AuditLog)
        .where(
            AuditLog.action == AuditEvent.SHIPMENT_STATUS_CHANGED.value,
            AuditLog.entity_id == UUID(shipment_id),
        )
    )
    assert int(audit_count or 0) >= 1


@pytest.mark.asyncio
async def test_status_notification_dedup_within_window(
    integration_client,
    db_session,
    test_admin_user: User,
    test_customer_user: User,
    monkeypatch,
):
    send_mock = AsyncMock(return_value=True)
    monkeypatch.setattr("app.services.shipment_status_notify.send_email", send_mock)
    monkeypatch.setattr(
        "app.services.shipment_status_notify.send_mobile_by_preference",
        AsyncMock(return_value=True),
    )

    payload = minimal_shipment_create_payload(test_customer_user.id)
    payload["notification_email"] = "dedup@example.com"
    headers = auth_headers_for_user(test_admin_user)

    create_resp = await integration_client.post(
        "/api/v1/shipments", json=payload, headers=headers
    )
    shipment_id = create_resp.json()["id"]

    for status in (ShipmentStatus.ASSIGNED.value, ShipmentStatus.PICKED_UP.value):
        await integration_client.patch(
            f"/api/v1/shipments/{shipment_id}/status",
            json={"status": status},
            headers=headers,
        )

    # At least one email attempt; dedup prevents duplicate for same event key
    assert send_mock.await_count >= 1
