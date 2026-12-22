"""HTTP integration tests for OAuth provider/start/callback/ticket exchange."""

from __future__ import annotations

from urllib.parse import parse_qs, urlparse
from uuid import uuid4

import pytest

from app.models.user import User, UserRole
from app.services.oauth_service import (
    ProviderProfile,
    _pkce_verifier,
    create_exchange_ticket,
    create_oauth_state_token,
)
from tests.integration.helpers import create_user

pytestmark = pytest.mark.integration

SECRET_MARKERS = ("client_secret", "sk_live", "whsec_", "GOOGLE_CLIENT_SECRET")


def _google_settings(monkeypatch):
    monkeypatch.setattr("app.core.config.settings.GOOGLE_CLIENT_ID", "test-google-client-id")
    monkeypatch.setattr(
        "app.core.config.settings.GOOGLE_CLIENT_SECRET",
        "test-google-client-secret",
    )
    monkeypatch.setattr(
        "app.core.config.settings.GOOGLE_REDIRECT_URI",
        "http://testserver/api/v1/auth/oauth/google/callback",
    )


@pytest.mark.asyncio
async def test_oauth_providers_endpoint_safe(integration_client):
    response = await integration_client.get("/api/v1/auth/oauth/providers")

    assert response.status_code == 200
    data = response.json()
    assert "providers" in data
    assert len(data["providers"]) >= 2

    body_lower = response.text.lower()
    for marker in SECRET_MARKERS:
        assert marker.lower() not in body_lower

    for row in data["providers"]:
        assert "client_secret" not in row
        assert "secret" not in row


@pytest.mark.asyncio
async def test_oauth_start_missing_config_returns_safe_error(integration_client, monkeypatch):
    monkeypatch.setattr("app.core.config.settings.GOOGLE_CLIENT_ID", "")
    monkeypatch.setattr("app.core.config.settings.GOOGLE_CLIENT_SECRET", "")

    response = await integration_client.get(
        "/api/v1/auth/oauth/google/start",
        params={"redirect": "false"},
    )

    assert response.status_code == 503
    detail = response.json()["detail"].lower()
    assert "configured" in detail or "not configured" in detail
    assert "secret" not in response.text.lower()


@pytest.mark.asyncio
async def test_oauth_start_configured_returns_redirect_or_url(integration_client, monkeypatch):
    _google_settings(monkeypatch)

    response = await integration_client.get(
        "/api/v1/auth/oauth/google/start",
        params={"redirect": "false"},
    )

    assert response.status_code == 200
    data = response.json()
    url = data["authorization_url"]
    assert "client_id=test-google-client-id" in url
    assert "state=" in url
    assert "code_challenge=" in url
    assert "test-google-client-secret" not in url
    assert "client_secret" not in url


@pytest.mark.asyncio
async def test_oauth_callback_invalid_state_rejected(integration_client, monkeypatch):
    _google_settings(monkeypatch)

    response = await integration_client.get(
        "/api/v1/auth/oauth/google/callback",
        params={"code": "fake-code", "state": "tampered-state-token"},
        follow_redirects=False,
    )

    assert response.status_code == 302
    location = response.headers["location"]
    assert "error=invalid_state" in location


@pytest.mark.asyncio
async def test_oauth_ticket_exchange_one_time(integration_client, test_admin_user: User):
    ticket = create_exchange_ticket(test_admin_user.id)

    first = await integration_client.post(
        "/api/v1/auth/oauth/exchange",
        json={"ticket": ticket},
    )
    assert first.status_code == 200
    data = first.json()
    assert data.get("access_token")
    assert data.get("refresh_token")
    assert data["user"]["email"] == test_admin_user.email

    second = await integration_client.post(
        "/api/v1/auth/oauth/exchange",
        json={"ticket": ticket},
    )
    assert second.status_code == 400
    assert "ticket" in second.json()["detail"].lower()


@pytest.mark.asyncio
async def test_oauth_does_not_escalate_role(
    integration_client,
    db_session,
    test_tenant,
    monkeypatch,
):
    driver_email = f"oauth-driver-{uuid4().hex[:8]}@example.com"
    driver = await create_user(
        db_session,
        tenant_id=test_tenant.id,
        role=UserRole.DRIVER,
        email=driver_email,
    )

    _google_settings(monkeypatch)
    cv = _pkce_verifier()
    state = create_oauth_state_token(provider="google", intent="login", code_verifier=cv)

    async def mock_exchange(_cfg, *, code, code_verifier):
        assert code == "auth-code-xyz"
        assert code_verifier == cv
        return {"access_token": "mock-access"}

    async def mock_profile(_cfg, _token_payload):
        return ProviderProfile(
            subject=f"google-sub-{uuid4().hex[:8]}",
            email=driver_email,
            email_verified=True,
            full_name="OAuth Driver",
        )

    monkeypatch.setattr("app.api.oauth._exchange_authorization_code", mock_exchange)
    monkeypatch.setattr("app.api.oauth.fetch_provider_profile", mock_profile)

    callback = await integration_client.get(
        "/api/v1/auth/oauth/google/callback",
        params={"code": "auth-code-xyz", "state": state},
        follow_redirects=False,
    )
    assert callback.status_code == 302
    parsed = urlparse(callback.headers["location"])
    ticket = parse_qs(parsed.query).get("ticket", [None])[0]
    assert ticket

    exchange = await integration_client.post(
        "/api/v1/auth/oauth/exchange",
        json={"ticket": ticket},
    )
    assert exchange.status_code == 200
    assert exchange.json()["user"]["role"] == UserRole.DRIVER.value
    assert exchange.json()["user"]["id"] == str(driver.id)
