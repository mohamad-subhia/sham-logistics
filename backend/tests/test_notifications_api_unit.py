"""Notifications REST API: role gates, tenant isolation, pagination, sanitization."""

from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest
from fastapi import HTTPException

from app.api.deps import require_role
from app.api.notification_role_sets import NOTIFICATION_VIEW_ROLES
from app.api.notifications import (
    _to_response,
    get_notification,
    list_notifications,
    notification_stats,
)
from app.models.user import UserRole
from app.schemas.notification import (
    NotificationResponse,
    sanitize_notification_error,
)


def test_notification_view_roles_match_frontend_policy():
    assert UserRole.ORG_ADMIN in NOTIFICATION_VIEW_ROLES
    assert UserRole.ADMIN in NOTIFICATION_VIEW_ROLES
    assert UserRole.LOGISTICS_MANAGER in NOTIFICATION_VIEW_ROLES
    assert UserRole.WAREHOUSE_STAFF in NOTIFICATION_VIEW_ROLES
    assert UserRole.MANUFACTURER in NOTIFICATION_VIEW_ROLES
    assert UserRole.SUPER_ADMIN in NOTIFICATION_VIEW_ROLES
    assert UserRole.DRIVER not in NOTIFICATION_VIEW_ROLES
    assert UserRole.CUSTOMER not in NOTIFICATION_VIEW_ROLES
    assert UserRole.PLATFORM_ADMIN not in NOTIFICATION_VIEW_ROLES


@pytest.mark.asyncio
async def test_org_admin_passes_notification_view_role_gate():
    check = require_role(*NOTIFICATION_VIEW_ROLES)
    user = MagicMock()
    user.role = UserRole.ORG_ADMIN
    assert await check(current_user=user) is user


@pytest.mark.asyncio
async def test_warehouse_staff_passes_notification_view_role_gate():
    check = require_role(*NOTIFICATION_VIEW_ROLES)
    user = MagicMock()
    user.role = UserRole.WAREHOUSE_STAFF
    assert await check(current_user=user) is user


@pytest.mark.asyncio
async def test_driver_denied_notification_view_role_gate():
    check = require_role(*NOTIFICATION_VIEW_ROLES)
    user = MagicMock()
    user.role = UserRole.DRIVER
    with pytest.raises(HTTPException) as exc:
        await check(current_user=user)
    assert exc.value.status_code == 403


@pytest.mark.asyncio
async def test_customer_denied_notification_view_role_gate():
    check = require_role(*NOTIFICATION_VIEW_ROLES)
    user = MagicMock()
    user.role = UserRole.CUSTOMER
    with pytest.raises(HTTPException) as exc:
        await check(current_user=user)
    assert exc.value.status_code == 403


@pytest.mark.asyncio
async def test_platform_admin_denied_notification_view_role_gate():
    check = require_role(*NOTIFICATION_VIEW_ROLES)
    user = MagicMock()
    user.role = UserRole.PLATFORM_ADMIN
    with pytest.raises(HTTPException) as exc:
        await check(current_user=user)
    assert exc.value.status_code == 403


def test_sanitize_notification_error_redacts_secrets_and_traces():
    assert sanitize_notification_error("SMTP password invalid") == (
        "Delivery failed. Check provider configuration."
    )
    assert sanitize_notification_error("Traceback (most recent call last):") == (
        "Traceback (most recent call last):"
    )
    long_msg = "x" * 600
    sanitized = sanitize_notification_error(long_msg)
    assert sanitized is not None
    assert len(sanitized) <= 203


def _sample_notification(*, tenant_id, shipment_id=None, tracking_join=None):
    n = MagicMock()
    n.id = uuid4()
    n.tenant_id = tenant_id
    n.shipment_id = shipment_id
    n.channel = "email"
    n.recipient = "user@example.com"
    n.subject = "Shipment update"
    n.body = "Your package is on the way."
    n.status = "SENT"
    n.error_message = None
    n.sent_at = datetime.now(timezone.utc)
    n.created_at = datetime.now(timezone.utc)
    return n


def test_to_response_excludes_tenant_id():
    tenant_id = uuid4()
    n = _sample_notification(tenant_id=tenant_id)
    resp = _to_response(n, "TRK-001")
    dumped = resp.model_dump()
    assert "tenant_id" not in dumped
    assert dumped["tracking_number"] == "TRK-001"
    assert dumped["body_preview"] == "Your package is on the way."


@pytest.mark.asyncio
async def test_list_notifications_returns_paginated_tenant_rows():
    tenant_id = uuid4()
    n = _sample_notification(tenant_id=tenant_id, shipment_id=uuid4())

    db = AsyncMock()
    user = MagicMock()
    user.role = UserRole.ORG_ADMIN

    with patch("app.api.notifications.NotificationService") as MockSvc:
        svc = MockSvc.return_value
        svc.list_notifications = AsyncMock(return_value=([(n, "TRK-99")], 1))

        result = await list_notifications(
            db=db,
            current_user=user,
            tenant_id=tenant_id,
            skip=0,
            limit=50,
            status=None,
            channel=None,
            shipment_id=None,
            tracking_number=None,
        )

    svc.list_notifications.assert_awaited_once_with(
        tenant_id,
        skip=0,
        limit=50,
        status=None,
        channel=None,
        shipment_id=None,
        tracking_number=None,
    )
    assert result.total == 1
    assert result.skip == 0
    assert result.limit == 50
    assert len(result.items) == 1
    assert result.items[0].tracking_number == "TRK-99"
    assert "tenant_id" not in result.items[0].model_dump()


@pytest.mark.asyncio
async def test_list_notifications_passes_filters():
    tenant_id = uuid4()
    shipment_id = uuid4()
    db = AsyncMock()
    user = MagicMock()

    with patch("app.api.notifications.NotificationService") as MockSvc:
        svc = MockSvc.return_value
        svc.list_notifications = AsyncMock(return_value=([], 0))

        await list_notifications(
            db=db,
            current_user=user,
            tenant_id=tenant_id,
            skip=10,
            limit=25,
            status="FAILED",
            channel="email",
            shipment_id=shipment_id,
            tracking_number="TRK",
        )

    svc.list_notifications.assert_awaited_once_with(
        tenant_id,
        skip=10,
        limit=25,
        status="FAILED",
        channel="email",
        shipment_id=shipment_id,
        tracking_number="TRK",
    )


@pytest.mark.asyncio
async def test_get_notification_404_outside_tenant():
    tenant_id = uuid4()
    db = AsyncMock()
    user = MagicMock()

    with patch("app.api.notifications.NotificationService") as MockSvc:
        MockSvc.return_value.get_notification = AsyncMock(return_value=None)
        with pytest.raises(HTTPException) as exc:
            await get_notification(
                notification_id=uuid4(),
                db=db,
                current_user=user,
                tenant_id=tenant_id,
            )
    assert exc.value.status_code == 404


@pytest.mark.asyncio
async def test_get_notification_returns_detail_with_body():
    tenant_id = uuid4()
    n = _sample_notification(tenant_id=tenant_id)
    db = AsyncMock()
    user = MagicMock()

    with patch("app.api.notifications.NotificationService") as MockSvc:
        MockSvc.return_value.get_notification = AsyncMock(return_value=(n, "TRK-1"))
        result = await get_notification(
            notification_id=n.id,
            db=db,
            current_user=user,
            tenant_id=tenant_id,
        )

    assert isinstance(result, NotificationResponse)
    assert result.body == "Your package is on the way."
    assert result.tracking_number == "TRK-1"


@pytest.mark.asyncio
async def test_notification_stats_endpoint():
    tenant_id = uuid4()
    db = AsyncMock()
    user = MagicMock()

    with patch("app.api.notifications.NotificationService") as MockSvc:
        MockSvc.return_value.notification_stats = AsyncMock(
            return_value={"total": 10, "failed": 2, "sent": 7, "mock_sent": 1}
        )
        result = await notification_stats(
            db=db,
            current_user=user,
            tenant_id=tenant_id,
        )

    assert result.total == 10
    assert result.failed == 2
    assert result.sent == 7
    assert result.mock_sent == 1
