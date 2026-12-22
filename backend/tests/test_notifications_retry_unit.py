"""Notification retry/resend: roles, status rules, tenant isolation, dispatch."""

from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest
from fastapi import HTTPException

from app.api.deps import require_role
from app.api.notification_role_sets import NOTIFICATION_RETRY_ROLES
from app.api.notifications import retry_notification
from app.models.user import UserRole
from app.services.notification_service import (
    NotificationRetryError,
    NotificationService,
)
from tests.helpers.db_mock import make_async_db_mock


def _mock_http_request():
    req = MagicMock()
    req.client.host = "127.0.0.1"
    req.headers.get.return_value = "unit-test"
    return req


def test_notification_retry_roles_exclude_warehouse_staff():
    assert UserRole.ORG_ADMIN in NOTIFICATION_RETRY_ROLES
    assert UserRole.ADMIN in NOTIFICATION_RETRY_ROLES
    assert UserRole.LOGISTICS_MANAGER in NOTIFICATION_RETRY_ROLES
    assert UserRole.MANUFACTURER in NOTIFICATION_RETRY_ROLES
    assert UserRole.WAREHOUSE_STAFF not in NOTIFICATION_RETRY_ROLES
    assert UserRole.DRIVER not in NOTIFICATION_RETRY_ROLES
    assert UserRole.CUSTOMER not in NOTIFICATION_RETRY_ROLES
    assert UserRole.PLATFORM_ADMIN not in NOTIFICATION_RETRY_ROLES


@pytest.mark.asyncio
async def test_org_admin_passes_retry_role_gate():
    check = require_role(*NOTIFICATION_RETRY_ROLES)
    user = MagicMock()
    user.role = UserRole.ORG_ADMIN
    assert await check(current_user=user) is user


@pytest.mark.asyncio
async def test_warehouse_staff_denied_retry_role_gate():
    check = require_role(*NOTIFICATION_RETRY_ROLES)
    user = MagicMock()
    user.role = UserRole.WAREHOUSE_STAFF
    with pytest.raises(HTTPException) as exc:
        await check(current_user=user)
    assert exc.value.status_code == 403


@pytest.mark.asyncio
async def test_driver_denied_retry_role_gate():
    check = require_role(*NOTIFICATION_RETRY_ROLES)
    user = MagicMock()
    user.role = UserRole.DRIVER
    with pytest.raises(HTTPException) as exc:
        await check(current_user=user)
    assert exc.value.status_code == 403


def _failed_notification(*, tenant_id, channel="email", status="FAILED"):
    n = MagicMock()
    n.id = uuid4()
    n.tenant_id = tenant_id
    n.shipment_id = uuid4()
    n.user_id = uuid4()
    n.channel = channel
    n.recipient = "user@example.com" if channel == "email" else "+963900000001"
    n.subject = "Subject"
    n.body = "Body text"
    n.status = status
    n.error_message = "SMTP failed"
    n.sent_at = None
    n.created_at = datetime.now(timezone.utc)
    return n


@pytest.mark.asyncio
async def test_cannot_retry_sent_notification():
    tenant_id = uuid4()
    n = _failed_notification(tenant_id=tenant_id, status="SENT")
    db = AsyncMock()
    svc = NotificationService(db)
    svc.get_notification = AsyncMock(return_value=(n, "TRK-1"))

    with pytest.raises(NotificationRetryError) as exc:
        await svc.retry_failed_notification(tenant_id, n.id)
    assert exc.value.status_code == 409
    assert "Only failed" in exc.value.detail


@pytest.mark.asyncio
async def test_cannot_retry_mock_sent_notification():
    tenant_id = uuid4()
    n = _failed_notification(tenant_id=tenant_id, status="MOCK_SENT")
    db = AsyncMock()
    svc = NotificationService(db)
    svc.get_notification = AsyncMock(return_value=(n, "TRK-1"))

    with pytest.raises(NotificationRetryError) as exc:
        await svc.retry_failed_notification(tenant_id, n.id)
    assert exc.value.status_code == 409


@pytest.mark.asyncio
async def test_wrong_tenant_returns_404():
    tenant_id = uuid4()
    db = AsyncMock()
    svc = NotificationService(db)
    svc.get_notification = AsyncMock(return_value=None)

    with pytest.raises(NotificationRetryError) as exc:
        await svc.retry_failed_notification(tenant_id, uuid4())
    assert exc.value.status_code == 404


@pytest.mark.asyncio
async def test_unsupported_channel_returns_400():
    tenant_id = uuid4()
    n = _failed_notification(tenant_id=tenant_id, channel="push")
    db = AsyncMock()
    svc = NotificationService(db)
    svc.get_notification = AsyncMock(return_value=(n, None))
    svc._recent_duplicate_retry = AsyncMock(return_value=False)

    with pytest.raises(NotificationRetryError) as exc:
        await svc.retry_failed_notification(tenant_id, n.id)
    assert exc.value.status_code == 400


@pytest.mark.asyncio
async def test_recent_duplicate_retry_returns_429():
    tenant_id = uuid4()
    n = _failed_notification(tenant_id=tenant_id)
    db = AsyncMock()
    svc = NotificationService(db)
    svc.get_notification = AsyncMock(return_value=(n, "TRK-1"))
    svc._recent_duplicate_retry = AsyncMock(return_value=True)

    with pytest.raises(NotificationRetryError) as exc:
        await svc.retry_failed_notification(tenant_id, n.id)
    assert exc.value.status_code == 429


@pytest.mark.asyncio
async def test_retry_failed_email_creates_new_row():
    tenant_id = uuid4()
    n = _failed_notification(tenant_id=tenant_id)
    new_row = MagicMock()
    new_row.id = uuid4()

    db = AsyncMock()
    db.commit = AsyncMock()
    db.refresh = AsyncMock()

    svc = NotificationService(db)
    svc.get_notification = AsyncMock(return_value=(n, "TRK-99"))
    svc._recent_duplicate_retry = AsyncMock(return_value=False)
    svc._shipment_mobile_preference = AsyncMock(return_value=None)
    svc._dispatch_retry_send = AsyncMock(
        return_value=(True, "SENT", "email", None)
    )
    svc.record_notification = AsyncMock(return_value=new_row)

    result, tracking = await svc.retry_failed_notification(tenant_id, n.id)

    assert result is new_row
    assert tracking == "TRK-99"
    svc.record_notification.assert_awaited_once()
    kwargs = svc.record_notification.await_args.kwargs
    assert kwargs["status"] == "SENT"
    assert kwargs["tenant_id"] == tenant_id
    assert kwargs["channel"] == "email"
    db.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_retry_provider_failure_creates_failed_row():
    tenant_id = uuid4()
    n = _failed_notification(tenant_id=tenant_id)
    new_row = MagicMock()

    db = AsyncMock()
    db.commit = AsyncMock()
    db.refresh = AsyncMock()

    svc = NotificationService(db)
    svc.get_notification = AsyncMock(return_value=(n, None))
    svc._recent_duplicate_retry = AsyncMock(return_value=False)
    svc._shipment_mobile_preference = AsyncMock(return_value=None)
    svc._dispatch_retry_send = AsyncMock(
        return_value=(False, "FAILED", "email", "Email transport returned failure")
    )
    svc.record_notification = AsyncMock(return_value=new_row)

    await svc.retry_failed_notification(tenant_id, n.id)

    kwargs = svc.record_notification.await_args.kwargs
    assert kwargs["status"] == "FAILED"
    assert kwargs["error_message"] == "Email transport returned failure"
    assert kwargs["sent_at"] is None


@pytest.mark.asyncio
async def test_retry_endpoint_returns_new_notification():
    tenant_id = uuid4()
    notification_id = uuid4()
    n = _failed_notification(tenant_id=tenant_id)
    n.id = notification_id

    db = make_async_db_mock()
    user = MagicMock()
    user.role = UserRole.ORG_ADMIN

    with patch("app.api.notifications.NotificationService") as MockSvc:
        MockSvc.return_value.retry_failed_notification = AsyncMock(
            return_value=(n, "TRK-42")
        )
        result = await retry_notification(
            notification_id=notification_id,
            http_request=_mock_http_request(),
            db=db,
            current_user=user,
            tenant_id=tenant_id,
        )

    assert result.ok is True
    assert result.notification.tracking_number == "TRK-42"
    assert "tenant_id" not in result.notification.model_dump()


@pytest.mark.asyncio
async def test_retry_endpoint_maps_service_errors():
    tenant_id = uuid4()
    db = AsyncMock()
    user = MagicMock()

    with patch("app.api.notifications.NotificationService") as MockSvc:
        MockSvc.return_value.retry_failed_notification = AsyncMock(
            side_effect=NotificationRetryError(409, "Only failed notifications can be retried.")
        )
        with pytest.raises(HTTPException) as exc:
            await retry_notification(
                notification_id=uuid4(),
                http_request=_mock_http_request(),
            db=db,
                current_user=user,
                tenant_id=tenant_id,
            )
    assert exc.value.status_code == 409
