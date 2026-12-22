"""Phase 12 RBAC integration tests — user management, tenant isolation, escalation."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import select

from app.models.audit_log import AuditLog
from app.models.user import User, UserRole
from app.models.user_session import UserSession
from tests.integration.helpers import auth_headers_for_user, create_user

pytestmark = pytest.mark.integration


@pytest.mark.asyncio
async def test_org_admin_creates_dispatcher_user(
    integration_client,
    db_session,
    test_tenant,
    test_admin_user: User,
):
    headers = auth_headers_for_user(test_admin_user)
    response = await integration_client.post(
        "/api/v1/tenants/me/users",
        json={
            "email": "dispatcher@example.com",
            "full_name": "Dispatch One",
            "password": "SecurePass1",
            "role": "dispatcher",
        },
        headers=headers,
    )
    assert response.status_code == 201, response.text
    data = response.json()
    assert data["role"] == "dispatcher"


@pytest.mark.asyncio
async def test_logistics_manager_cannot_create_org_admin(
    integration_client,
    db_session,
    test_tenant,
):
    manager = await create_user(
        db_session,
        tenant_id=test_tenant.id,
        role=UserRole.LOGISTICS_MANAGER,
    )
    await db_session.flush()
    headers = auth_headers_for_user(manager)

    response = await integration_client.post(
        "/api/v1/tenants/me/users",
        json={
            "email": "bad-admin@example.com",
            "full_name": "Bad Admin",
            "password": "SecurePass1",
            "role": "org_admin",
        },
        headers=headers,
    )
    assert response.status_code == 403


@pytest.mark.asyncio
async def test_password_reset_revokes_sessions(
    integration_client,
    db_session,
    test_tenant,
    test_admin_user: User,
):
    member = await create_user(
        db_session,
        tenant_id=test_tenant.id,
        role=UserRole.DRIVER,
    )
    sess = UserSession(
        user_id=member.id,
        tenant_id=test_tenant.id,
        token_hash="integration-test-hash",
        expires_at=datetime.now(timezone.utc) + timedelta(days=7),
    )
    db_session.add(sess)
    await db_session.flush()

    headers = auth_headers_for_user(test_admin_user)
    response = await integration_client.post(
        f"/api/v1/tenants/me/members/{member.id}/reset-password",
        json={"new_password": "NewSecure1"},
        headers=headers,
    )
    assert response.status_code == 200

    revoked = await db_session.scalar(
        select(UserSession.revoked_at).where(UserSession.id == sess.id)
    )
    assert revoked is not None

    audit = await db_session.scalar(
        select(AuditLog)
        .where(
            AuditLog.action == "user_password_reset",
            AuditLog.entity_id == member.id,
        )
        .limit(1)
    )
    assert audit is not None


@pytest.mark.asyncio
async def test_role_change_revokes_sessions(
    integration_client,
    db_session,
    test_tenant,
    test_admin_user: User,
):
    member = await create_user(
        db_session,
        tenant_id=test_tenant.id,
        role=UserRole.CUSTOMER,
    )
    sess = UserSession(
        user_id=member.id,
        tenant_id=test_tenant.id,
        token_hash="role-change-hash",
        expires_at=datetime.now(timezone.utc) + timedelta(days=7),
    )
    db_session.add(sess)
    await db_session.flush()

    headers = auth_headers_for_user(test_admin_user)
    response = await integration_client.patch(
        f"/api/v1/tenants/me/members/{member.id}/role",
        json={"role": "driver"},
        headers=headers,
    )
    assert response.status_code == 200

    revoked = await db_session.scalar(
        select(UserSession.revoked_at).where(UserSession.id == sess.id)
    )
    assert revoked is not None


@pytest.mark.asyncio
async def test_tenant_isolation_on_user_edit(
    integration_client,
    db_session,
    test_tenant,
    test_admin_user: User,
):
    from tests.integration.helpers import create_tenant

    other_tenant = await create_tenant(db_session)
    other_user = await create_user(
        db_session,
        tenant_id=other_tenant.id,
        role=UserRole.DRIVER,
    )
    await db_session.flush()

    headers = auth_headers_for_user(test_admin_user)
    response = await integration_client.patch(
        f"/api/v1/tenants/me/members/{other_user.id}",
        json={"full_name": "Hacked Name"},
        headers=headers,
    )
    assert response.status_code == 404


@pytest.mark.asyncio
async def test_rbac_matrix_endpoint(
    integration_client,
    test_admin_user: User,
):
    headers = auth_headers_for_user(test_admin_user)
    response = await integration_client.get(
        "/api/v1/rbac/matrix",
        headers=headers,
    )
    assert response.status_code == 200
    body = response.json()
    assert "matrix" in body
    assert "dispatcher" in body["matrix"]
    assert "shipments:assign_driver" in body["matrix"]["dispatcher"]


@pytest.mark.asyncio
async def test_sales_agent_cannot_list_users(
    integration_client,
    db_session,
    test_tenant,
):
    agent = await create_user(
        db_session,
        tenant_id=test_tenant.id,
        role=UserRole.SALES_AGENT,
    )
    await db_session.flush()
    headers = auth_headers_for_user(agent)

    response = await integration_client.get(
        "/api/v1/tenants/me/members",
        headers=headers,
    )
    assert response.status_code == 403


@pytest.mark.asyncio
async def test_warehouse_manager_can_list_members_for_assignment(
    integration_client,
    db_session,
    test_tenant,
    test_admin_user: User,
):
    manager = await create_user(
        db_session,
        tenant_id=test_tenant.id,
        role=UserRole.WAREHOUSE_MANAGER,
    )
    await db_session.flush()
    headers = auth_headers_for_user(manager)

    response = await integration_client.get(
        "/api/v1/tenants/me/members",
        headers=headers,
    )
    assert response.status_code == 200, response.text
    emails = {row["email"] for row in response.json()}
    assert test_admin_user.email in emails


@pytest.mark.asyncio
async def test_dispatcher_can_list_driver_members(
    integration_client,
    db_session,
    test_tenant,
    test_admin_user: User,
):
    dispatcher = await create_user(
        db_session,
        tenant_id=test_tenant.id,
        role=UserRole.DISPATCHER,
    )
    await db_session.flush()
    headers = auth_headers_for_user(dispatcher)

    response = await integration_client.get(
        "/api/v1/tenants/me/members?role=driver",
        headers=headers,
    )
    assert response.status_code == 200, response.text
