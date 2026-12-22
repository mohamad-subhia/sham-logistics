"""Tenant member directory excludes platform operators."""

from __future__ import annotations

import pytest

from app.models.user import User, UserRole

pytestmark = pytest.mark.integration


@pytest.mark.asyncio
async def test_tenant_members_excludes_platform_super_admin(
    integration_client,
    db_session,
    test_tenant,
    test_admin_user: User,
):
    from uuid import uuid4

    from app.core.security import get_password_hash

    stray = User(
        id=uuid4(),
        email=f"stray-super-{uuid4().hex[:6]}@example.com",
        hashed_password=get_password_hash("SecurePass1"),
        full_name="Stray Super Admin",
        role=UserRole.SUPER_ADMIN,
        tenant_id=test_tenant.id,
        is_active=True,
    )
    db_session.add(stray)
    await db_session.commit()

    from tests.integration.helpers import auth_headers_for_user

    headers = auth_headers_for_user(test_admin_user)
    response = await integration_client.get(
        "/api/v1/tenants/me/members",
        headers=headers,
    )
    assert response.status_code == 200, response.text
    emails = {row["email"] for row in response.json()}
    assert stray.email not in emails
    assert test_admin_user.email in emails
