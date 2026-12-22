"""HTTP integration tests for notification center and retry."""

from __future__ import annotations

from uuid import UUID

import pytest
from sqlalchemy import func, select

from app.models.notification import Notification
from app.models.user import User
from tests.integration.helpers import (
    auth_headers_for_user,
    create_notification,
    create_tenant,
)

pytestmark = pytest.mark.integration


def _enable_email_retry(monkeypatch):
    async def mock_send_email(*_args, **_kwargs):
        return True

    monkeypatch.setattr(
        "app.services.notification_service.send_email",
        mock_send_email,
    )
    monkeypatch.setattr("app.core.config.settings.EMAIL_ENABLED", True)
    monkeypatch.setattr("app.core.config.settings.SMTP_HOST", "localhost")
    monkeypatch.setattr("app.core.config.settings.EMAIL_FROM", "noreply@example.com")


@pytest.mark.asyncio
async def test_admin_can_list_notifications(
    integration_client,
    db_session,
    test_tenant,
    admin_headers,
):
    await create_notification(
        db_session,
        tenant_id=test_tenant.id,
        status="FAILED",
        recipient="list-test@example.com",
    )
    await create_notification(
        db_session,
        tenant_id=test_tenant.id,
        status="SENT",
        recipient="sent-test@example.com",
    )

    response = await integration_client.get(
        "/api/v1/notifications",
        headers=admin_headers,
    )

    assert response.status_code == 200
    data = response.json()
    assert data["total"] >= 2
    assert len(data["items"]) >= 2
    for item in data["items"]:
        assert "tenant_id" not in item


@pytest.mark.asyncio
async def test_notification_stats(
    integration_client,
    db_session,
    test_tenant,
    admin_headers,
):
    await create_notification(db_session, tenant_id=test_tenant.id, status="SENT")
    await create_notification(db_session, tenant_id=test_tenant.id, status="FAILED")
    await create_notification(db_session, tenant_id=test_tenant.id, status="MOCK_SENT")

    response = await integration_client.get(
        "/api/v1/notifications/stats",
        headers=admin_headers,
    )

    assert response.status_code == 200
    stats = response.json()
    assert stats["total"] >= 3
    assert stats["sent"] >= 1
    assert stats["failed"] >= 1
    assert stats["mock_sent"] >= 1


@pytest.mark.asyncio
async def test_wrong_tenant_notification_detail_returns_404(
    integration_client,
    db_session,
    test_tenant,
    test_admin_user: User,
):
    tenant_b = await create_tenant(db_session, name="Tenant B Notifications")
    foreign = await create_notification(
        db_session,
        tenant_id=tenant_b.id,
        status="FAILED",
    )

    headers = auth_headers_for_user(test_admin_user)
    response = await integration_client.get(
        f"/api/v1/notifications/{foreign.id}",
        headers=headers,
    )

    assert response.status_code == 404


@pytest.mark.asyncio
async def test_retry_failed_notification_creates_new_row(
    integration_client,
    db_session,
    test_tenant,
    admin_headers,
    monkeypatch,
):
    failed = await create_notification(
        db_session,
        tenant_id=test_tenant.id,
        status="FAILED",
        body="Retry me once",
        error_message="SMTP timeout",
    )
    original_status = failed.status
    original_error = failed.error_message

    _enable_email_retry(monkeypatch)

    response = await integration_client.post(
        f"/api/v1/notifications/{failed.id}/retry",
        headers=admin_headers,
    )

    assert response.status_code == 200
    retry_data = response.json()
    assert retry_data["ok"] is True
    new_id = retry_data["notification"]["id"]
    assert UUID(new_id) != failed.id
    assert retry_data["notification"]["status"] in ("SENT", "MOCK_SENT")

    await db_session.refresh(failed)
    assert failed.status == original_status
    assert failed.error_message == original_error

    total = await db_session.scalar(
        select(func.count())
        .select_from(Notification)
        .where(Notification.tenant_id == test_tenant.id)
    )
    assert total >= 2


@pytest.mark.asyncio
async def test_retry_sent_notification_rejected(
    integration_client,
    db_session,
    test_tenant,
    admin_headers,
):
    sent = await create_notification(
        db_session,
        tenant_id=test_tenant.id,
        status="SENT",
    )

    response = await integration_client.post(
        f"/api/v1/notifications/{sent.id}/retry",
        headers=admin_headers,
    )

    assert response.status_code == 409
    assert "failed" in response.json()["detail"].lower()


@pytest.mark.asyncio
async def test_retry_dedup_returns_429(
    integration_client,
    db_session,
    test_tenant,
    admin_headers,
    monkeypatch,
):
    failed = await create_notification(
        db_session,
        tenant_id=test_tenant.id,
        status="FAILED",
        body="Dedup retry body",
        recipient="dedup@example.com",
    )

    _enable_email_retry(monkeypatch)

    first = await integration_client.post(
        f"/api/v1/notifications/{failed.id}/retry",
        headers=admin_headers,
    )
    assert first.status_code == 200

    second = await integration_client.post(
        f"/api/v1/notifications/{failed.id}/retry",
        headers=admin_headers,
    )
    assert second.status_code == 429
    assert "recently" in second.json()["detail"].lower()
