"""Automatic shipment status / assignment notifications (Phase 17)."""

from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest

from app.models.shipment import ShipmentStatus
from app.models.user import User, UserRole
from app.services.notification_service import NotificationService
from app.services.shipment_status_notify import (
    notify_shipment_status_changed,
    notify_shipment_updated,
)
from app.services.tracking_notify import (
    build_shipment_status_update_email,
    build_shipment_status_update_mobile,
)


def _shipment(**kwargs):
    s = MagicMock()
    s.tenant_id = uuid4()
    s.id = uuid4()
    s.tracking_number = "SHIP-STATUS-1"
    s.status = kwargs.get("status", ShipmentStatus.IN_TRANSIT)
    s.customer_id = kwargs.get("customer_id")
    s.driver_id = kwargs.get("driver_id")
    s.notification_email = kwargs.get("notification_email", "notify@example.com")
    s.notification_phone_e164 = kwargs.get("notification_phone_e164")
    s.mobile_notify_preference = "sms"
    return s


def _customer():
    u = MagicMock(spec=User)
    u.id = uuid4()
    u.full_name = "Customer"
    u.email = "cust@example.com"
    u.role = UserRole.CUSTOMER
    u.preferred_language = "en"
    return u


@pytest.mark.asyncio
async def test_status_change_skipped_when_same_status():
    db = MagicMock()
    shipment = _shipment(status=ShipmentStatus.IN_TRANSIT)
    await notify_shipment_status_changed(
        db,
        shipment=shipment,
        old_status=ShipmentStatus.IN_TRANSIT,
        new_status=ShipmentStatus.IN_TRANSIT,
    )
    db.scalar.assert_not_called()


@pytest.mark.asyncio
async def test_status_change_sends_email(monkeypatch):
    recorded = []

    async def capture(self, **kwargs):
        recorded.append(kwargs)

    monkeypatch.setattr(NotificationService, "record_notification", capture)

    async def no_dup(*args, **kwargs):
        return False

    monkeypatch.setattr(
        "app.services.shipment_status_notify._recent_duplicate",
        no_dup,
    )
    monkeypatch.setattr(
        "app.services.shipment_status_notify._load_customer",
        AsyncMock(return_value=_customer()),
    )
    monkeypatch.setattr(
        "app.services.shipment_status_notify.load_tenant",
        AsyncMock(return_value=None),
    )
    monkeypatch.setattr(
        "app.services.shipment_status_notify._notify_staff_in_app",
        AsyncMock(),
    )
    monkeypatch.setattr(
        "app.services.shipment_status_notify._notify_driver",
        AsyncMock(),
    )

    db = MagicMock()
    db.commit = AsyncMock()
    db.refresh = AsyncMock()

    with patch(
        "app.services.shipment_status_notify.send_email",
        new_callable=AsyncMock,
    ) as send_email:
        await notify_shipment_status_changed(
            db,
            shipment=_shipment(status=ShipmentStatus.DELIVERED),
            old_status=ShipmentStatus.IN_TRANSIT,
            new_status=ShipmentStatus.DELIVERED,
        )
        send_email.assert_awaited_once()
        call_kwargs = send_email.await_args.kwargs
        assert call_kwargs.get("html_body")
        assert "html" not in call_kwargs or call_kwargs.get("html") is None
        assert any(r.get("channel") == "email" for r in recorded)


@pytest.mark.asyncio
async def test_dedup_blocks_second_email(monkeypatch):
    recorded = []

    async def capture(self, **kwargs):
        recorded.append(kwargs)

    monkeypatch.setattr(NotificationService, "record_notification", capture)

    async def is_dup(*args, **kwargs):
        return True

    monkeypatch.setattr(
        "app.services.shipment_status_notify._recent_duplicate",
        is_dup,
    )
    monkeypatch.setattr(
        "app.services.shipment_status_notify._load_customer",
        AsyncMock(return_value=_customer()),
    )
    monkeypatch.setattr(
        "app.services.shipment_status_notify.load_tenant",
        AsyncMock(return_value=None),
    )
    monkeypatch.setattr(
        "app.services.shipment_status_notify._notify_staff_in_app",
        AsyncMock(),
    )

    db = MagicMock()
    db.commit = AsyncMock()
    db.refresh = AsyncMock()

    with patch(
        "app.services.shipment_status_notify.send_email",
        new_callable=AsyncMock,
    ) as send_email:
        await notify_shipment_status_changed(
            db,
            shipment=_shipment(status=ShipmentStatus.DELAYED),
            old_status=ShipmentStatus.IN_TRANSIT,
            new_status=ShipmentStatus.DELAYED,
        )
        send_email.assert_not_awaited()
        assert recorded == []


@pytest.mark.asyncio
async def test_shipment_updated_noop_when_empty():
    db = MagicMock()
    await notify_shipment_updated(db, shipment=_shipment(), changed_fields={})
    db.scalar.assert_not_called()


def test_status_update_email_templates_bilingual():
    subj, text, html = build_shipment_status_update_email(
        "Ali",
        "TRK-1",
        "in_transit",
        "ETA updated",
        "https://example.com/track/TRK-1",
        language="ar",
    )
    assert "TRK-1" in subj
    assert "Ali" in text
    assert "TRK-1" in html

    body = build_shipment_status_update_mobile(
        "TRK-1",
        "delivered",
        "Driver assigned",
        "https://example.com/track/TRK-1",
        language="en",
    )
    assert "TRK-1" in body
