"""HTTP integration tests for forgot/reset/change password and sessions."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import select

from app.audit.events import AuditEvent
from app.models.audit_log import AuditLog
from app.models.password_reset_token import PasswordResetToken
from app.models.user import User
from app.models.user_session import UserSession
from app.services.password_reset_service import _hash_reset_token
from tests.integration.helpers import INTEGRATION_TEST_PASSWORD, login_via_http

pytestmark = pytest.mark.integration


@pytest.mark.asyncio
async def test_forgot_password_always_204(integration_client):
    r = await integration_client.post(
        "/api/v1/auth/forgot-password",
        json={"email": "missing-user@example.com"},
    )
    assert r.status_code == 204

    r2 = await integration_client.post(
        "/api/v1/auth/forgot-password",
        json={"email": "not-an-email"},
    )
    assert r2.status_code == 422


@pytest.mark.asyncio
async def test_reset_password_flow(integration_client, db_session, test_admin_user: User):
    plain = "integration-reset-token-abcdef1234567890"
    db_session.add(
        PasswordResetToken(
            user_id=test_admin_user.id,
            token_hash=_hash_reset_token(plain),
            expires_at=datetime.now(timezone.utc) + timedelta(minutes=30),
        )
    )
    await db_session.commit()

    resp = await integration_client.post(
        "/api/v1/auth/reset-password",
        json={
            "token": plain,
            "new_password": "ResetPass123!",
            "confirm_password": "ResetPass123!",
        },
    )
    assert resp.status_code == 204

    audit = await db_session.scalar(
        select(AuditLog).where(
            AuditLog.action == AuditEvent.PASSWORD_RESET_COMPLETED.value,
            AuditLog.entity_id == test_admin_user.id,
        )
    )
    assert audit is not None

    login = await integration_client.post(
        "/api/v1/auth/login",
        json={"email": test_admin_user.email, "password": "ResetPass123!"},
    )
    assert login.status_code == 200


@pytest.mark.asyncio
async def test_change_password_revokes_sessions(integration_client, db_session, test_admin_user: User):
    login_data = await login_via_http(integration_client, test_admin_user.email)
    headers = {"Authorization": f"Bearer {login_data['access_token']}"}

    before = (
        await db_session.scalars(
            select(UserSession).where(UserSession.user_id == test_admin_user.id)
        )
    ).all()
    assert len(before) >= 1

    resp = await integration_client.post(
        "/api/v1/auth/change-password",
        headers=headers,
        json={
            "old_password": INTEGRATION_TEST_PASSWORD,
            "new_password": "ChangedPass123!",
            "confirm_password": "ChangedPass123!",
        },
    )
    assert resp.status_code == 204

    active = (
        await db_session.scalars(
            select(UserSession).where(
                UserSession.user_id == test_admin_user.id,
                UserSession.revoked_at.is_(None),
            )
        )
    ).all()
    assert active == []


@pytest.mark.asyncio
async def test_list_sessions(integration_client, test_admin_user: User):
    login_data = await login_via_http(integration_client, test_admin_user.email)
    headers = {"Authorization": f"Bearer {login_data['access_token']}"}
    resp = await integration_client.get("/api/v1/auth/sessions", headers=headers)
    assert resp.status_code == 200
    data = resp.json()
    assert isinstance(data, list)
    assert len(data) >= 1
    assert any(s.get("is_current") for s in data)
