"""Tenant settings and member invite role permissions (org_admin alignment)."""

from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest
from fastapi import HTTPException
from pydantic import ValidationError

from app.api.deps import require_role
from app.api.tenants import (
    TenantMemberInviteRequest,
    TenantUpdateRequest,
    _INVITABLE_MEMBER_ROLES,
    _TENANT_MEMBER_INVITE_ROLES,
    _TENANT_SETTINGS_EDIT_ROLES,
    invite_tenant_member,
    update_my_tenant,
)
from app.models.user import UserRole
from app.rbac.hierarchy import TENANT_ASSIGNABLE_ROLES


def test_invitable_roles_match_tenant_assignable_roles():
    assert _INVITABLE_MEMBER_ROLES == TENANT_ASSIGNABLE_ROLES


def test_invite_request_rejects_platform_admin():
    with pytest.raises(ValidationError):
        TenantMemberInviteRequest(
            email="x@example.com",
            full_name="Test User",
            password="Secret1pass",
            role=UserRole.PLATFORM_ADMIN,
        )


def test_invite_request_rejects_super_admin():
    with pytest.raises(ValidationError):
        TenantMemberInviteRequest(
            email="x@example.com",
            full_name="Test User",
            password="Secret1pass",
            role=UserRole.SUPER_ADMIN,
        )


def test_invite_request_accepts_customer():
    body = TenantMemberInviteRequest(
        email="cust@example.com",
        full_name="Customer One",
        password="Secret1pass",
        role=UserRole.CUSTOMER,
    )
    assert body.role == UserRole.CUSTOMER


@pytest.mark.asyncio
async def test_org_admin_passes_tenant_settings_edit_role_gate():
    check = require_role(*_TENANT_SETTINGS_EDIT_ROLES)
    user = MagicMock()
    user.role = UserRole.ORG_ADMIN
    out = await check(current_user=user)
    assert out is user


@pytest.mark.asyncio
async def test_driver_denied_tenant_settings_edit_role_gate():
    check = require_role(*_TENANT_SETTINGS_EDIT_ROLES)
    user = MagicMock()
    user.role = UserRole.DRIVER
    with pytest.raises(HTTPException) as exc:
        await check(current_user=user)
    assert exc.value.status_code == 403


@pytest.mark.asyncio
async def test_customer_denied_tenant_settings_edit_role_gate():
    check = require_role(*_TENANT_SETTINGS_EDIT_ROLES)
    user = MagicMock()
    user.role = UserRole.CUSTOMER
    with pytest.raises(HTTPException) as exc:
        await check(current_user=user)
    assert exc.value.status_code == 403


@pytest.mark.asyncio
async def test_org_admin_passes_member_invite_role_gate():
    check = require_role(*_TENANT_MEMBER_INVITE_ROLES)
    user = MagicMock()
    user.role = UserRole.ORG_ADMIN
    out = await check(current_user=user)
    assert out is user


@pytest.mark.asyncio
async def test_driver_denied_member_invite_role_gate():
    check = require_role(*_TENANT_MEMBER_INVITE_ROLES)
    user = MagicMock()
    user.role = UserRole.DRIVER
    with pytest.raises(HTTPException) as exc:
        await check(current_user=user)
    assert exc.value.status_code == 403


@pytest.mark.asyncio
async def test_org_admin_can_update_own_tenant_profile():
    tenant = MagicMock()
    tenant.id = uuid4()
    tenant.name = "Before"

    db = AsyncMock()
    db.commit = AsyncMock()
    db.refresh = AsyncMock()

    org_admin = MagicMock()
    org_admin.role = UserRole.ORG_ADMIN
    org_admin.tenant_id = tenant.id

    with patch(
        "app.api.tenants._serialize_tenant", new_callable=AsyncMock
    ) as ser:
        ser.return_value = {"id": str(tenant.id), "name": "After"}
        result = await update_my_tenant(
            request=TenantUpdateRequest(name="After"),
            db=db,
            current_user=org_admin,
            tenant=tenant,
        )

    assert tenant.name == "After"
    db.commit.assert_awaited_once()
    assert result == {"id": str(tenant.id), "name": "After"}


@pytest.mark.asyncio
async def test_org_admin_invite_scoped_to_own_tenant():
    tenant_uuid = uuid4()
    body = TenantMemberInviteRequest(
        email="driver@example.com",
        full_name="Driver One",
        password="Secret1pass",
        role=UserRole.DRIVER,
    )

    db = AsyncMock()
    db.scalar = AsyncMock(return_value=None)
    db.add = MagicMock()
    db.flush = AsyncMock()
    db.commit = AsyncMock()
    db.refresh = AsyncMock()

    org_admin = MagicMock()
    org_admin.role = UserRole.ORG_ADMIN
    org_admin.tenant_id = tenant_uuid

    created_member = MagicMock()
    created_member.email = body.email
    with patch(
        "app.api.tenants.UserManagementService.create_tenant_user",
        new=AsyncMock(return_value=created_member),
    ) as create_user:
        with patch(
            "app.api.tenants.UserResponse.model_validate",
            return_value={"email": body.email},
        ):
            req = MagicMock()
            req.client.host = "127.0.0.1"
            req.headers.get.return_value = "unit-test"
            out = await invite_tenant_member(
                body=body,
                http_request=req,
                db=db,
                current_user=org_admin,
                tenant_uuid=tenant_uuid,
            )

    create_user.assert_awaited_once()
    kwargs = create_user.await_args.kwargs
    assert kwargs["tenant_id"] == tenant_uuid
    assert kwargs["role"] == UserRole.DRIVER
    assert kwargs["email"] == str(body.email)
    assert out == {"email": body.email}
