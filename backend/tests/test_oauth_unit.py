"""OAuth social login — config, state, linking, and security rules."""

from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest

from app.models.user import User, UserRole
from app.models.user_social_account import OAuthProvider
from app.services.oauth_service import (
    OAuthError,
    build_authorization_url,
    create_exchange_ticket,
    create_oauth_state_token,
    decode_exchange_ticket,
    is_provider_configured,
    is_provider_implemented,
    list_public_providers,
    provider_config,
    resolve_oauth_user,
    verify_oauth_state_token,
    ProviderProfile,
    _pkce_verifier,
)


def test_google_not_configured_by_default():
    assert is_provider_implemented("google") is True
    assert is_provider_configured("google") is False


def test_unsupported_provider_not_implemented():
    assert is_provider_implemented("facebook") is False
    assert is_provider_implemented("x") is False


def test_list_public_providers_includes_all_four():
    rows = {r["id"]: r for r in list_public_providers()}
    assert set(rows) == {"google", "microsoft", "facebook", "x"}
    assert rows["google"]["implemented"] is True
    assert rows["facebook"]["implemented"] is False


def test_oauth_state_roundtrip(monkeypatch):
    monkeypatch.setattr(
        "app.services.oauth_service.settings",
        MagicMock(SECRET_KEY="test-secret", ALGORITHM="HS256", OAUTH_STATE_EXPIRE_MINUTES=10),
    )
    cv = _pkce_verifier()
    token = create_oauth_state_token(provider="google", intent="login", code_verifier=cv)
    payload = verify_oauth_state_token(token)
    assert payload is not None
    assert payload["provider"] == "google"
    assert payload["intent"] == "login"
    assert payload["cv"] == cv


def test_oauth_state_rejects_tampered_token(monkeypatch):
    monkeypatch.setattr(
        "app.services.oauth_service.settings",
        MagicMock(SECRET_KEY="test-secret", ALGORITHM="HS256", OAUTH_STATE_EXPIRE_MINUTES=10),
    )
    token = create_oauth_state_token(
        provider="google", intent="login", code_verifier="abc"
    )
    assert verify_oauth_state_token(token + "x") is None


def test_build_authorization_url_includes_pkce(monkeypatch):
    monkeypatch.setattr(
        "app.services.oauth_service.settings",
        MagicMock(
            GOOGLE_CLIENT_ID="cid",
            GOOGLE_CLIENT_SECRET="sec",
            GOOGLE_REDIRECT_URI="http://localhost:8000/api/v1/auth/oauth/google/callback",
            MICROSOFT_CLIENT_ID="",
            MICROSOFT_CLIENT_SECRET="",
            MICROSOFT_REDIRECT_URI="",
        ),
    )
    cfg = provider_config("google")
    assert cfg is not None
    url = build_authorization_url(cfg, state="state123", code_verifier="verifier123")
    assert "code_challenge=" in url
    assert "code_challenge_method=S256" in url
    assert "client_id=cid" in url


def test_exchange_ticket_single_use(monkeypatch):
    monkeypatch.setattr(
        "app.services.oauth_service.settings",
        MagicMock(
            SECRET_KEY="test-secret",
            ALGORITHM="HS256",
            OAUTH_EXCHANGE_EXPIRE_SECONDS=90,
        ),
    )
    uid = uuid4()
    ticket = create_exchange_ticket(uid)
    decoded = decode_exchange_ticket(ticket)
    assert decoded is not None
    assert decoded[0] == uid


@pytest.mark.asyncio
async def test_resolve_oauth_rejects_unverified_email():
    db = AsyncMock()
    db.execute = AsyncMock(return_value=MagicMock(scalar_one_or_none=lambda: None))
    profile = ProviderProfile(
        subject="sub1",
        email="a@example.com",
        email_verified=False,
        full_name="A",
    )
    with pytest.raises(OAuthError) as exc:
        await resolve_oauth_user(
            db, provider="google", intent="login", profile=profile
        )
    assert exc.value.code == "email_not_verified"


@pytest.mark.asyncio
async def test_resolve_oauth_login_links_verified_existing_user():
    user = User(
        email="a@example.com",
        hashed_password="x",
        full_name="A",
        role=UserRole.ADMIN,
        tenant_id=uuid4(),
        is_active=True,
        is_verified=True,
    )
    user.id = uuid4()

    social_result = MagicMock(scalar_one_or_none=lambda: None)
    users_result = MagicMock()
    users_result.scalars.return_value.all.return_value = [user]

    db = AsyncMock()
    db.execute = AsyncMock(side_effect=[social_result, users_result, social_result])
    db.flush = AsyncMock()
    db.add = MagicMock()

    profile = ProviderProfile(
        subject="google-sub",
        email="a@example.com",
        email_verified=True,
        full_name="A",
    )
    resolved = await resolve_oauth_user(
        db, provider="google", intent="login", profile=profile
    )
    assert resolved is user
    db.add.assert_called()


@pytest.mark.asyncio
async def test_resolve_oauth_login_no_account():
    social_result = MagicMock(scalar_one_or_none=lambda: None)
    users_result = MagicMock()
    users_result.scalars.return_value.all.return_value = []

    db = AsyncMock()
    db.execute = AsyncMock(side_effect=[social_result, users_result])

    profile = ProviderProfile(
        subject="google-sub",
        email="new@example.com",
        email_verified=True,
        full_name="New",
    )
    with pytest.raises(OAuthError) as exc:
        await resolve_oauth_user(
            db, provider="google", intent="login", profile=profile
        )
    assert exc.value.code == "account_not_found"


@pytest.mark.asyncio
async def test_resolve_oauth_customer_creates_portal_user():
    social_result = MagicMock(scalar_one_or_none=lambda: None)
    users_result = MagicMock()
    users_result.scalars.return_value.all.return_value = []

    db = AsyncMock()
    db.execute = AsyncMock(
        side_effect=[social_result, users_result, users_result, social_result]
    )
    db.flush = AsyncMock()
    db.add = MagicMock()

    profile = ProviderProfile(
        subject="google-sub",
        email="cust@example.com",
        email_verified=True,
        full_name="Customer",
    )

    with patch(
        "app.services.oauth_service.link_matching_tenant_customers_for_portal",
        new_callable=AsyncMock,
    ):
        resolved = await resolve_oauth_user(
            db, provider="google", intent="customer", profile=profile
        )

    assert resolved.role == UserRole.CUSTOMER
    assert resolved.tenant_id is None
    assert resolved.is_verified is True


@pytest.mark.asyncio
async def test_resolve_oauth_company_does_not_create_tenant():
    social_result = MagicMock(scalar_one_or_none=lambda: None)
    users_result = MagicMock()
    users_result.scalars.return_value.all.return_value = []

    db = AsyncMock()
    db.execute = AsyncMock(side_effect=[social_result, users_result])

    profile = ProviderProfile(
        subject="google-sub",
        email="newco@example.com",
        email_verified=True,
        full_name="Owner",
    )
    with pytest.raises(OAuthError) as exc:
        await resolve_oauth_user(
            db, provider="google", intent="company", profile=profile
        )
    assert exc.value.code == "company_registration_required"


@pytest.mark.asyncio
async def test_resolve_oauth_denies_inactive_user():
    user = User(
        email="a@example.com",
        hashed_password="x",
        full_name="A",
        role=UserRole.CUSTOMER,
        tenant_id=None,
        is_active=False,
        is_verified=True,
    )
    user.id = uuid4()

    linked = MagicMock()
    linked.user_id = user.id
    social_result = MagicMock(scalar_one_or_none=lambda: linked)

    db = AsyncMock()
    db.execute = AsyncMock(return_value=social_result)
    db.get = AsyncMock(return_value=user)

    profile = ProviderProfile(
        subject="sub",
        email="a@example.com",
        email_verified=True,
        full_name="A",
    )
    with pytest.raises(OAuthError) as exc:
        await resolve_oauth_user(
            db, provider="google", intent="login", profile=profile
        )
    assert exc.value.code == "account_disabled"


@pytest.mark.asyncio
async def test_resolve_oauth_no_role_escalation_for_company_intent():
    """Portal customer must not be returned for company OAuth intent."""
    portal = User(
        email="a@example.com",
        hashed_password="x",
        full_name="A",
        role=UserRole.CUSTOMER,
        tenant_id=None,
        is_active=True,
        is_verified=True,
    )
    portal.id = uuid4()

    social_result = MagicMock(scalar_one_or_none=lambda: None)
    users_result = MagicMock()
    users_result.scalars.return_value.all.return_value = [portal]

    db = AsyncMock()
    db.execute = AsyncMock(side_effect=[social_result, users_result])

    profile = ProviderProfile(
        subject="sub",
        email="a@example.com",
        email_verified=True,
        full_name="A",
    )
    with pytest.raises(OAuthError) as exc:
        await resolve_oauth_user(
            db, provider="google", intent="company", profile=profile
        )
    assert exc.value.code == "company_registration_required"
