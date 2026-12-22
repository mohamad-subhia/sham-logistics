"""Phase 16 onboarding, pricing signup, and activation workflow tests."""

from __future__ import annotations

import io

import pytest

from app.models.sales_crm import SalesLead, SalesLeadSource, SalesLeadStatus
from app.models.tenant import BillingPlan, Tenant
from app.models.user import User

pytestmark = pytest.mark.integration


@pytest.mark.asyncio
async def test_register_with_requested_plan(integration_client):
    from uuid import uuid4

    email = f"phase16-pro-{uuid4().hex[:8]}@example.com"
    response = await integration_client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "SecurePass1",
            "full_name": "Phase16 Pro User",
            "company_name": "Phase16 Pro Co",
            "phone": "+963111222333",
            "requested_plan": "pro",
            "billing_cycle": "yearly",
            "message": "Need pro plan for fleet rollout",
        },
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert body.get("pending_activation") is True
    assert body["user"]["email"] == email


@pytest.mark.asyncio
async def test_activation_status_for_pending_tenant(
    integration_client,
    db_session,
    test_tenant,
    test_super_admin_user: User,
):
    pending = Tenant(
        name="Act Status Co",
        slug=f"act-status-{test_tenant.slug[:6]}",
        plan=BillingPlan.FREE,
        is_active=False,
        features={
            "pending_activation": True,
            "requested_plan": "pro",
            "billing_cycle": "monthly",
            "activation_status": "submitted",
        },
    )
    db_session.add(pending)
    await db_session.flush()

    from app.models.user import UserRole
    from app.core.security import get_password_hash
    from uuid import uuid4

    admin = User(
        id=uuid4(),
        email=f"act-admin-{pending.slug}@example.com",
        hashed_password=get_password_hash("SecurePass1"),
        full_name="Act Admin",
        role=UserRole.ADMIN,
        tenant_id=pending.id,
        is_active=True,
    )
    db_session.add(admin)

    lead = SalesLead(
        owner_tenant_id=test_tenant.id,
        contact_name="Act Admin",
        email=admin.email,
        requested_plan="pro",
        billing_cycle="monthly",
        lead_source=SalesLeadSource.REGISTRATION,
        status=SalesLeadStatus.NEW,
        registration_tenant_id=pending.id,
    )
    db_session.add(lead)
    await db_session.commit()

    from tests.integration.helpers import auth_headers_for_user

    headers = auth_headers_for_user(admin)
    response = await integration_client.get(
        "/api/v1/auth/activation-status",
        headers=headers,
    )
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["pending_activation"] is True
    assert data["requested_plan"] == "pro"
    assert data["billing_cycle"] == "monthly"


@pytest.mark.asyncio
async def test_upload_onboarding_document(
    integration_client,
    db_session,
    test_tenant,
):
    pending = Tenant(
        name="Doc Upload Co",
        slug=f"doc-up-{test_tenant.slug[:6]}",
        plan=BillingPlan.FREE,
        is_active=False,
        features={"pending_activation": True},
    )
    db_session.add(pending)
    await db_session.flush()

    from app.models.user import UserRole
    from app.core.security import get_password_hash
    from uuid import uuid4

    admin = User(
        id=uuid4(),
        email=f"doc-admin-{pending.slug}@example.com",
        hashed_password=get_password_hash("SecurePass1"),
        full_name="Doc Admin",
        role=UserRole.ADMIN,
        tenant_id=pending.id,
        is_active=True,
    )
    db_session.add(admin)

    lead = SalesLead(
        owner_tenant_id=test_tenant.id,
        contact_name="Doc Admin",
        email=admin.email,
        lead_source=SalesLeadSource.REGISTRATION,
        status=SalesLeadStatus.NEW,
        registration_tenant_id=pending.id,
    )
    db_session.add(lead)
    await db_session.commit()

    from tests.integration.helpers import auth_headers_for_user

    headers = auth_headers_for_user(admin)
    pdf_bytes = b"%PDF-1.4 phase16 test document"
    response = await integration_client.post(
        "/api/v1/auth/onboarding/documents",
        headers=headers,
        files={"file": ("license.pdf", io.BytesIO(pdf_bytes), "application/pdf")},
    )
    assert response.status_code == 201, response.text
    assert response.json()["file_name"] == "license.pdf"

    status = await integration_client.get(
        "/api/v1/auth/activation-status",
        headers=headers,
    )
    assert status.status_code == 200
    assert status.json()["documents_count"] >= 1


@pytest.mark.asyncio
async def test_sales_submit_for_admin_and_super_admin_approve_pro_plan(
    integration_client,
    db_session,
    test_tenant,
    test_super_admin_user: User,
):
    pending = Tenant(
        name="Approve Pro Co",
        slug=f"approve-pro-{test_tenant.slug[:6]}",
        plan=BillingPlan.FREE,
        is_active=False,
        features={"pending_activation": True, "requested_plan": "pro"},
    )
    db_session.add(pending)
    await db_session.flush()

    lead = SalesLead(
        owner_tenant_id=test_tenant.id,
        contact_name="Approve Pro",
        email="approve-pro@example.com",
        requested_plan="pro",
        billing_cycle="yearly",
        lead_source=SalesLeadSource.REGISTRATION,
        status=SalesLeadStatus.NEW,
        registration_tenant_id=pending.id,
    )
    db_session.add(lead)
    await db_session.commit()

    from tests.integration.helpers import auth_headers_for_user

    headers = auth_headers_for_user(test_super_admin_user)

    submit = await integration_client.post(
        f"/api/v1/sales-ops/leads/{lead.id}/submit-for-admin",
        headers=headers,
    )
    assert submit.status_code == 200, submit.text
    assert submit.json()["activation_status"] == "pending_admin"

    approve = await integration_client.post(
        f"/api/v1/sales-ops/leads/{lead.id}/approve-tenant",
        headers=headers,
    )
    assert approve.status_code == 200, approve.text
    assert approve.json()["status"] == "converted"
    assert approve.json()["activation_status"] == "approved"

    await db_session.refresh(pending)
    assert pending.is_active is True
    assert pending.plan == BillingPlan.PRO


@pytest.mark.asyncio
async def test_super_admin_rejects_registration_lead(
    integration_client,
    db_session,
    test_tenant,
    test_super_admin_user: User,
):
    pending = Tenant(
        name="Reject Co",
        slug=f"reject-{test_tenant.slug[:6]}",
        plan=BillingPlan.FREE,
        is_active=False,
        features={"pending_activation": True},
    )
    db_session.add(pending)
    await db_session.flush()

    lead = SalesLead(
        owner_tenant_id=test_tenant.id,
        contact_name="Reject Me",
        email="reject@example.com",
        lead_source=SalesLeadSource.REGISTRATION,
        status=SalesLeadStatus.NEW,
        registration_tenant_id=pending.id,
    )
    db_session.add(lead)
    await db_session.commit()

    from tests.integration.helpers import auth_headers_for_user

    headers = auth_headers_for_user(test_super_admin_user)
    response = await integration_client.post(
        f"/api/v1/sales-ops/leads/{lead.id}/reject",
        headers=headers,
        json={"reason": "Incomplete documentation provided"},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["status"] == "rejected"
    assert body["activation_status"] == "rejected"
    assert "Incomplete" in body["rejection_reason"]


@pytest.mark.asyncio
async def test_org_admin_denied_crm_reject(
    integration_client,
    db_session,
    test_tenant,
    admin_headers,
):
    lead = SalesLead(
        owner_tenant_id=test_tenant.id,
        contact_name="RBAC Reject",
        email="rbac-reject@example.com",
        lead_source=SalesLeadSource.REGISTRATION,
        status=SalesLeadStatus.NEW,
    )
    db_session.add(lead)
    await db_session.flush()

    response = await integration_client.post(
        f"/api/v1/sales-ops/leads/{lead.id}/reject",
        headers=admin_headers,
        json={"reason": "Should not work"},
    )
    assert response.status_code == 403
