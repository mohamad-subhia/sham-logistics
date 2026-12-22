"""HTTP integration tests for auth refresh and logout."""

from __future__ import annotations

import pytest

from app.models.user import User
from tests.integration.helpers import INTEGRATION_TEST_PASSWORD, login_via_http

pytestmark = pytest.mark.integration


@pytest.mark.asyncio
async def test_refresh_returns_new_access_token(integration_client, test_admin_user: User):
    login_data = await login_via_http(integration_client, test_admin_user.email)
    refresh_token = login_data["refresh_token"]

    response = await integration_client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": refresh_token},
    )

    assert response.status_code == 200
    data = response.json()
    assert data.get("access_token")
    assert data.get("refresh_token")
    assert data["user"]["email"] == test_admin_user.email

    me_resp = await integration_client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {data['access_token']}"},
    )
    assert me_resp.status_code == 200

    body_str = response.text.lower()
    assert "hashed_password" not in body_str
    assert INTEGRATION_TEST_PASSWORD not in response.text


@pytest.mark.asyncio
async def test_logout_invalidates_refresh_session(integration_client, test_admin_user: User):
    login_data = await login_via_http(integration_client, test_admin_user.email)
    access_token = login_data["access_token"]
    refresh_token = login_data["refresh_token"]
    headers = {"Authorization": f"Bearer {access_token}"}

    logout_resp = await integration_client.post("/api/v1/auth/logout", headers=headers)
    assert logout_resp.status_code == 204

    refresh_resp = await integration_client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": refresh_token},
    )
    assert refresh_resp.status_code == 401
    assert "revoked" in refresh_resp.json()["detail"].lower()


@pytest.mark.asyncio
async def test_refresh_with_invalid_token_returns_401(integration_client):
    response = await integration_client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": "not-a-valid-refresh-token"},
    )

    assert response.status_code == 401
