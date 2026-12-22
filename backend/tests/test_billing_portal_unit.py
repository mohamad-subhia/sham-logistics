"""Billing portal route, role gates, and checkout redirect URLs."""

from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest
from fastapi import HTTPException

from app.api.billing import (
    _BILLING_MANAGE_ROLES,
    _billing_dashboard_url,
    create_billing_portal_session,
)
from app.api.deps import require_role
from app.core.config import settings
from app.models.user import UserRole
from app.services.billing_service import (
    BillingPortalUnavailableError,
    StripeNotConfiguredError,
    billing_service,
)


def test_billing_manage_roles_are_tenant_admins_only():
    assert UserRole.ORG_ADMIN in _BILLING_MANAGE_ROLES
    assert UserRole.ADMIN in _BILLING_MANAGE_ROLES
    assert UserRole.SUPER_ADMIN in _BILLING_MANAGE_ROLES
    assert UserRole.DRIVER not in _BILLING_MANAGE_ROLES
    assert UserRole.CUSTOMER not in _BILLING_MANAGE_ROLES
    assert UserRole.WAREHOUSE_STAFF not in _BILLING_MANAGE_ROLES
    assert UserRole.LOGISTICS_MANAGER not in _BILLING_MANAGE_ROLES
    assert UserRole.PLATFORM_ADMIN not in _BILLING_MANAGE_ROLES


@pytest.mark.asyncio
async def test_org_admin_passes_billing_manage_role_gate():
    check = require_role(*_BILLING_MANAGE_ROLES)
    user = MagicMock()
    user.role = UserRole.ORG_ADMIN
    assert await check(current_user=user) is user


@pytest.mark.asyncio
async def test_admin_passes_billing_manage_role_gate():
    check = require_role(*_BILLING_MANAGE_ROLES)
    user = MagicMock()
    user.role = UserRole.ADMIN
    assert await check(current_user=user) is user


@pytest.mark.asyncio
async def test_driver_denied_billing_manage_role_gate():
    check = require_role(*_BILLING_MANAGE_ROLES)
    user = MagicMock()
    user.role = UserRole.DRIVER
    with pytest.raises(HTTPException) as exc:
        await check(current_user=user)
    assert exc.value.status_code == 403


@pytest.mark.asyncio
async def test_customer_denied_billing_manage_role_gate():
    check = require_role(*_BILLING_MANAGE_ROLES)
    user = MagicMock()
    user.role = UserRole.CUSTOMER
    with pytest.raises(HTTPException) as exc:
        await check(current_user=user)
    assert exc.value.status_code == 403


def test_checkout_success_and_cancel_urls_use_dashboard_billing():
    with patch.object(settings, "PUBLIC_FRONTEND_URL", "https://app.example.com"):
        assert _billing_dashboard_url("?success=1") == (
            "https://app.example.com/dashboard/billing?success=1"
        )
        assert _billing_dashboard_url("?cancelled=1") == (
            "https://app.example.com/dashboard/billing?cancelled=1"
        )
        assert _billing_dashboard_url() == (
            "https://app.example.com/dashboard/billing"
        )


def test_checkout_session_appends_session_id_with_ampersand():
    with patch.object(settings, "PUBLIC_FRONTEND_URL", "https://app.example.com"):
        success_url = _billing_dashboard_url("?success=1")
    sep = "&" if "?" in success_url else "?"
    stripe_placeholder = "{CHECKOUT_SESSION_ID}"
    final = f"{success_url}{sep}session_id={stripe_placeholder}"
    assert final == (
        "https://app.example.com/dashboard/billing?success=1"
        "&session_id={CHECKOUT_SESSION_ID}"
    )


@pytest.mark.asyncio
async def test_portal_route_returns_url_when_stripe_customer_exists():
    tenant_id = uuid4()
    db = AsyncMock()
    user = MagicMock()
    user.role = UserRole.ORG_ADMIN

    with patch.object(
        billing_service,
        "create_billing_portal_session",
        new=AsyncMock(return_value={"url": "https://billing.stripe.com/p/session_test"}),
    ) as mock_portal:
        result = await create_billing_portal_session(
            db=db,
            current_user=user,
            tenant_id=tenant_id,
        )

    assert result.url == "https://billing.stripe.com/p/session_test"
    mock_portal.assert_awaited_once()
    call_args = mock_portal.await_args
    assert call_args.args[1] == tenant_id
    assert call_args.args[2].endswith("/dashboard/billing")


@pytest.mark.asyncio
async def test_portal_route_missing_stripe_customer_returns_404():
    tenant_id = uuid4()
    db = AsyncMock()
    user = MagicMock()

    with patch.object(
        billing_service,
        "create_billing_portal_session",
        new=AsyncMock(
            side_effect=BillingPortalUnavailableError(
                "Billing portal is not available for this subscription."
            )
        ),
    ):
        with pytest.raises(HTTPException) as exc:
            await create_billing_portal_session(
                db=db,
                current_user=user,
                tenant_id=tenant_id,
            )

    assert exc.value.status_code == 404
    assert "not available" in exc.value.detail.lower()


@pytest.mark.asyncio
async def test_portal_route_missing_stripe_config_returns_503():
    tenant_id = uuid4()
    db = AsyncMock()
    user = MagicMock()

    with patch.object(
        billing_service,
        "create_billing_portal_session",
        new=AsyncMock(side_effect=StripeNotConfiguredError("Stripe is not configured.")),
    ):
        with pytest.raises(HTTPException) as exc:
            await create_billing_portal_session(
                db=db,
                current_user=user,
                tenant_id=tenant_id,
            )

    assert exc.value.status_code == 503
    assert exc.value.detail == "Stripe is not configured."


@pytest.mark.asyncio
async def test_billing_service_portal_missing_customer_raises():
    db = AsyncMock()
    tenant_id = uuid4()
    sub_result = MagicMock()
    sub_result.scalar_one_or_none.return_value = MagicMock(stripe_customer_id=None)
    db.execute = AsyncMock(return_value=sub_result)

    with patch.object(settings, "STRIPE_SECRET_KEY", "sk_test_xxx"):
        with pytest.raises(BillingPortalUnavailableError):
            await billing_service.create_billing_portal_session(
                db, tenant_id, "https://app.example.com/dashboard/billing"
            )


@pytest.mark.asyncio
async def test_billing_service_portal_missing_stripe_key_raises():
    db = AsyncMock()
    with patch.object(settings, "STRIPE_SECRET_KEY", ""):
        with pytest.raises(StripeNotConfiguredError):
            await billing_service.create_billing_portal_session(
                db, uuid4(), "https://app.example.com/dashboard/billing"
            )
