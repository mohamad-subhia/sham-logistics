"""Automatic shipment-created notifications (DB rows + channel flags)."""

from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest

from app.models.shipment import ShipmentStatus
from app.models.user import User, UserRole
from app.services.notification_service import NotificationService
from app.services.shipment_created_notify import notify_shipment_created_contacts


def _customer():
    u = MagicMock(spec=User)
    u.id = uuid4()
    u.full_name = "Test Customer"
    u.email = "cust@example.com"
    u.role = UserRole.CUSTOMER
    return u


def _shipment(**contact):
    s = MagicMock()
    s.tenant_id = uuid4()
    s.id = uuid4()
    s.tracking_number = "SHIP-TEST-1"
    s.status = ShipmentStatus.CREATED
    s.origin = {"city": "Damascus", "address": "O1"}
    s.destination = {"city": "Aleppo", "address": "D1"}
    s.notification_email = contact.get("notification_email")
    s.notification_phone_e164 = contact.get("notification_phone_e164")
    s.mobile_notify_preference = contact.get("mobile_notify_preference")
    return s


@pytest.mark.asyncio
async def test_no_contact_fields_no_notification_rows(monkeypatch):
    recorded = []

    async def capture(self, **kwargs):
        recorded.append(kwargs)

    monkeypatch.setattr(NotificationService, "record_notification", capture)

    db = MagicMock()
    db.commit = AsyncMock()
    db.rollback = AsyncMock()

    await notify_shipment_created_contacts(
        db,
        shipment=_shipment(),
        customer=_customer(),
    )
    assert recorded == []


@pytest.mark.asyncio
async def test_email_present_records_row_and_sends(monkeypatch):
    recorded = []

    async def capture(self, **kwargs):
        recorded.append(kwargs)

    monkeypatch.setattr(NotificationService, "record_notification", capture)

    monkeypatch.setattr(
        "app.services.shipment_created_notify.settings",
        MagicMock(
            EMAIL_ENABLED=True,
            SMTP_HOST="smtp.example.com",
            EMAIL_FROM="noreply@example.com",
            WHATSAPP_ENABLED=False,
            SMS_ENABLED=False,
            NOTIFICATION_MOBILE_DEV_MOCK=False,
            ENVIRONMENT="development",
        ),
    )

    with patch(
        "app.services.shipment_created_notify.send_email",
        new_callable=AsyncMock,
        return_value=True,
    ):
        db = MagicMock()
        db.commit = AsyncMock()
        db.rollback = AsyncMock()

        await notify_shipment_created_contacts(
            db,
            shipment=_shipment(notification_email="  who@example.com  "),
            customer=_customer(),
        )

    assert len(recorded) == 1
    assert recorded[0]["channel"] == "email"
    assert recorded[0]["status"] == "SENT"
    assert recorded[0]["error_message"] is None
    assert "SHIP-TEST-1" in recorded[0]["body"]
    assert "Damascus" in recorded[0]["body"]
    assert "Aleppo" in recorded[0]["body"]
    assert "From Syria to the world" in recorded[0]["body"]
    assert str(recorded[0]["tenant_id"]) not in recorded[0]["body"]
    db.commit.assert_awaited()


@pytest.mark.asyncio
async def test_email_disabled_records_failed(monkeypatch):
    recorded = []

    async def capture(self, **kwargs):
        recorded.append(kwargs)

    monkeypatch.setattr(NotificationService, "record_notification", capture)

    monkeypatch.setattr(
        "app.services.shipment_created_notify.settings",
        MagicMock(
            EMAIL_ENABLED=False,
            SMTP_HOST="",
            EMAIL_FROM="",
            WHATSAPP_ENABLED=False,
            SMS_ENABLED=False,
            NOTIFICATION_MOBILE_DEV_MOCK=False,
            ENVIRONMENT="development",
        ),
    )

    db = MagicMock()
    db.commit = AsyncMock()
    db.rollback = AsyncMock()

    await notify_shipment_created_contacts(
        db,
        shipment=_shipment(notification_email="who@example.com"),
        customer=_customer(),
    )

    assert recorded[0]["status"] == "FAILED"
    assert recorded[0]["error_message"] is not None


@pytest.mark.asyncio
async def test_mobile_dev_mock_records_mock_sent(monkeypatch):
    recorded = []

    async def capture(self, **kwargs):
        recorded.append(kwargs)

    monkeypatch.setattr(NotificationService, "record_notification", capture)

    monkeypatch.setattr(
        "app.services.shipment_created_notify.settings",
        MagicMock(
            EMAIL_ENABLED=False,
            SMTP_HOST="",
            EMAIL_FROM="",
            WHATSAPP_ENABLED=False,
            SMS_ENABLED=False,
            NOTIFICATION_MOBILE_DEV_MOCK=True,
            ENVIRONMENT="development",
        ),
    )

    db = MagicMock()
    db.commit = AsyncMock()
    db.rollback = AsyncMock()

    await notify_shipment_created_contacts(
        db,
        shipment=_shipment(
            notification_phone_e164="+15551234567",
            mobile_notify_preference="auto",
        ),
        customer=_customer(),
    )

    assert len(recorded) == 1
    assert recorded[0]["status"] == "MOCK_SENT"
    assert recorded[0]["channel"] in ("whatsapp", "sms")


@pytest.mark.asyncio
async def test_mobile_channels_disabled_records_failed(monkeypatch):
    recorded = []

    async def capture(self, **kwargs):
        recorded.append(kwargs)

    monkeypatch.setattr(NotificationService, "record_notification", capture)

    monkeypatch.setattr(
        "app.services.shipment_created_notify.settings",
        MagicMock(
            EMAIL_ENABLED=False,
            SMTP_HOST="",
            EMAIL_FROM="",
            WHATSAPP_ENABLED=False,
            SMS_ENABLED=False,
            NOTIFICATION_MOBILE_DEV_MOCK=False,
            ENVIRONMENT="production",
        ),
    )

    db = MagicMock()
    db.commit = AsyncMock()
    db.rollback = AsyncMock()

    await notify_shipment_created_contacts(
        db,
        shipment=_shipment(notification_phone_e164="+15551234567"),
        customer=_customer(),
    )

    assert recorded[0]["status"] == "FAILED"


@pytest.mark.asyncio
async def test_record_failure_does_not_raise(monkeypatch):
    async def boom(self, **kwargs):
        raise RuntimeError("db write failed")

    monkeypatch.setattr(NotificationService, "record_notification", boom)

    monkeypatch.setattr(
        "app.services.shipment_created_notify.settings",
        MagicMock(
            EMAIL_ENABLED=True,
            SMTP_HOST="smtp.example.com",
            EMAIL_FROM="noreply@example.com",
            WHATSAPP_ENABLED=False,
            SMS_ENABLED=False,
            NOTIFICATION_MOBILE_DEV_MOCK=False,
            ENVIRONMENT="development",
        ),
    )

    with patch(
        "app.services.shipment_created_notify.send_email",
        new_callable=AsyncMock,
        return_value=True,
    ):
        db = MagicMock()
        db.commit = AsyncMock()
        db.rollback = AsyncMock()

        await notify_shipment_created_contacts(
            db,
            shipment=_shipment(notification_email="who@example.com"),
            customer=_customer(),
        )

