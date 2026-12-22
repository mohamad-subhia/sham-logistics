"""HTTP integration tests for auth endpoints."""

from __future__ import annotations

import pytest
from uuid import uuid4

from app.models.user import User, UserRole
from tests.integration.helpers import INTEGRATION_TEST_PASSWORD, auth_headers_for_user, create_user

pytestmark = pytest.mark.integration


@pytest.mark.asyncio
async def test_auth_me_requires_token(integration_client):
    response = await integration_client.get("/api/v1/auth/me")
    assert response.status_code == 401
    assert "detail" in response.json()


@pytest.mark.asyncio
async def test_auth_me_returns_current_user(integration_client, test_admin_user: User):
    headers = auth_headers_for_user(test_admin_user)
    response = await integration_client.get("/api/v1/auth/me", headers=headers)

    assert response.status_code == 200
    data = response.json()
    assert data["email"] == test_admin_user.email
    assert data["id"] == str(test_admin_user.id)
    assert data["role"] == test_admin_user.role.value
    assert data["tenant_id"] == str(test_admin_user.tenant_id)

    forbidden = {
        "hashed_password",
        "refresh_token",
        "refresh_token_expires_at",
        "password",
    }
    assert forbidden.isdisjoint(data.keys())


@pytest.mark.asyncio
async def test_disabled_user_cannot_access_me(
    integration_client, db_session, test_tenant
):
    inactive = await create_user(
        db_session,
        tenant_id=test_tenant.id,
        role=UserRole.CUSTOMER,
        email=f"inactive-{uuid4().hex[:8]}@example.com",
        is_active=False,
    )
    headers = auth_headers_for_user(inactive)
    response = await integration_client.get("/api/v1/auth/me", headers=headers)

    assert response.status_code == 403
    assert response.json()["detail"] == "User account is inactive"


@pytest.mark.asyncio
async def test_login_success_returns_tokens(integration_client, test_admin_user: User):
    response = await integration_client.post(
        "/api/v1/auth/login",
        json={
            "email": test_admin_user.email,
            "password": INTEGRATION_TEST_PASSWORD,
        },
    )

    assert response.status_code == 200
    data = response.json()
    assert data.get("access_token")
    assert data.get("refresh_token")
    assert data["user"]["email"] == test_admin_user.email


@pytest.mark.asyncio
async def test_login_wrong_password_returns_401(integration_client, test_admin_user: User):
    response = await integration_client.post(
        "/api/v1/auth/login",
        json={"email": test_admin_user.email, "password": "wrong-password-xyz"},
    )

    assert response.status_code == 401
