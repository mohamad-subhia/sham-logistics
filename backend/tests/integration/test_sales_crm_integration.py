"""Sales CRM integration tests — platform operator access only."""

from __future__ import annotations

import pytest

from app.models.sales_crm import (
    SalesContactInquiry,
    SalesInquiryType,
    SalesLead,
    SalesLeadSource,
    SalesLeadStatus,
)
from app.models.tenant import BillingPlan, Tenant
from app.models.user import User

pytestmark = pytest.mark.integration


@pytest.mark.asyncio
async def test_public_contact_creates_inquiry(integration_client):
    response = await integration_client.post(
        "/api/v1/public/sales/contact",
        json={
            "inquiry_type": "contact_sales",
            "contact_name": "CRM Test User",
            "company_name": "Test Co",
            "phone": "+1234567890",
            "email": "crm-test@example.com",
            "requested_plan": "pro",
            "message": "Interested in Sham Logistics for our fleet",
        },
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["inquiry_type"] == "contact_sales"
    assert body["status"] == "new"


@pytest.mark.asyncio
async def test_super_admin_can_view_crm_dashboard(
    integration_client,
    super_admin_headers,
):
    response = await integration_client.get(
        "/api/v1/sales-ops/dashboard",
        headers=super_admin_headers,
    )
    assert response.status_code == 200, response.text
    assert "new_inquiries" in response.json()


@pytest.mark.asyncio
async def test_org_admin_denied_sales_dashboard(
    integration_client,
    admin_headers,
):
    response = await integration_client.get(
        "/api/v1/sales-ops/dashboard",
        headers=admin_headers,
    )
    assert response.status_code == 403


@pytest.mark.asyncio
async def test_sales_agent_denied_sales_dashboard(
    integration_client,
    sales_agent_headers,
):
    response = await integration_client.get(
        "/api/v1/sales-ops/dashboard",
        headers=sales_agent_headers,
    )
    assert response.status_code == 403


@pytest.mark.asyncio
async def test_dispatcher_denied_sales_dashboard(
    integration_client,
    dispatcher_headers,
):
    response = await integration_client.get(
        "/api/v1/sales-ops/dashboard",
        headers=dispatcher_headers,
    )
    assert response.status_code == 403


@pytest.mark.asyncio
async def test_super_admin_assign_lead_and_update_status(
    integration_client,
    db_session,
    test_tenant,
    test_super_admin_user: User,
):
    lead = SalesLead(
        owner_tenant_id=test_tenant.id,
        contact_name="Assign Test",
        email="assign@example.com",
        lead_source=SalesLeadSource.MANUAL,
        status=SalesLeadStatus.NEW,
    )
    db_session.add(lead)
    await db_session.flush()

    from tests.integration.helpers import auth_headers_for_user

    headers = auth_headers_for_user(test_super_admin_user)
    assign = await integration_client.patch(
        f"/api/v1/sales-ops/leads/{lead.id}/assign",
        json={"assigned_to_user_id": str(test_super_admin_user.id)},
        headers=headers,
    )
    assert assign.status_code == 200, assign.text

    status_resp = await integration_client.patch(
        f"/api/v1/sales-ops/leads/{lead.id}/status",
        json={"status": "qualified"},
        headers=headers,
    )
    assert status_resp.status_code == 200
    assert status_resp.json()["status"] == "qualified"


@pytest.mark.asyncio
async def test_super_admin_respond_to_inquiry(
    integration_client,
    db_session,
    test_tenant,
    test_super_admin_user: User,
):
    inquiry = SalesContactInquiry(
        owner_tenant_id=test_tenant.id,
        inquiry_type=SalesInquiryType.PRICING_INQUIRY,
        contact_name="Pricing Lead",
        email="pricing@example.com",
        message="Need pricing for 50 trucks",
        lead_source=SalesLeadSource.PRICING_INQUIRY,
    )
    db_session.add(inquiry)
    await db_session.flush()

    from tests.integration.helpers import auth_headers_for_user

    headers = auth_headers_for_user(test_super_admin_user)
    response = await integration_client.post(
        f"/api/v1/sales-ops/inquiries/{inquiry.id}/respond",
        json={"response_message": "Thank you — we will send a quote shortly.", "send_email": False},
        headers=headers,
    )
    assert response.status_code == 200, response.text
    assert response.json()["status"] == "responded"


@pytest.mark.asyncio
async def test_super_admin_approves_registration_lead(
    integration_client,
    db_session,
    test_tenant,
    test_super_admin_user: User,
):
    pending = Tenant(
        name="Pending Co",
        slug=f"pending-{test_tenant.slug[:8]}",
        plan=BillingPlan.FREE,
        is_active=False,
        features={"pending_activation": True},
    )
    db_session.add(pending)
    await db_session.flush()

    lead = SalesLead(
        owner_tenant_id=test_tenant.id,
        contact_name="Pending Admin",
        email="pending@example.com",
        lead_source=SalesLeadSource.REGISTRATION,
        status=SalesLeadStatus.QUALIFIED,
        registration_tenant_id=pending.id,
    )
    db_session.add(lead)
    await db_session.flush()

    from tests.integration.helpers import auth_headers_for_user

    headers = auth_headers_for_user(test_super_admin_user)
    response = await integration_client.post(
        f"/api/v1/sales-ops/leads/{lead.id}/approve-tenant",
        headers=headers,
    )
    assert response.status_code == 200, response.text
    assert response.json()["status"] == "converted"

    await db_session.refresh(pending)
    assert pending.is_active is True


@pytest.mark.asyncio
async def test_super_admin_approves_pricing_inquiry_lead_creates_tenant(
    integration_client,
    db_session,
    test_tenant,
    test_super_admin_user: User,
):
    lead = SalesLead(
        owner_tenant_id=test_tenant.id,
        contact_name="Pricing Lead",
        company_name="Pricing Co",
        email="pricing-co@example.com",
        lead_source=SalesLeadSource.PRICING_INQUIRY,
        status=SalesLeadStatus.QUALIFIED,
        message="Need enterprise pricing",
    )
    db_session.add(lead)
    await db_session.flush()

    from tests.integration.helpers import auth_headers_for_user

    headers = auth_headers_for_user(test_super_admin_user)
    response = await integration_client.post(
        f"/api/v1/sales-ops/leads/{lead.id}/approve-tenant",
        headers=headers,
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["status"] == "converted"
    assert body["converted_tenant_id"]

    tenant = await db_session.get(Tenant, body["converted_tenant_id"])
    assert tenant is not None
    assert tenant.is_active is True
    assert tenant.name == "Pricing Co"
