"""HTTP integration tests for customer shipment visibility and portal."""

from __future__ import annotations

import pytest

from app.models.user import User, UserRole
from tests.integration.helpers import (
    auth_headers_for_user,
    create_portal_user,
    create_shipment_via_service,
    create_user,
    link_portal_membership,
)

pytestmark = pytest.mark.integration


@pytest.mark.asyncio
async def test_customer_sees_own_shipments(
    integration_client,
    db_session,
    test_tenant,
    test_customer_user: User,
    customer_headers,
):
    shipment = await create_shipment_via_service(
        db_session,
        tenant_id=test_tenant.id,
        customer_id=test_customer_user.id,
    )

    response = await integration_client.get(
        "/api/v1/shipments",
        headers=customer_headers,
    )

    assert response.status_code == 200
    data = response.json()
    ids = {item["id"] for item in data["items"]}
    assert str(shipment.id) in ids


@pytest.mark.asyncio
async def test_customer_does_not_see_other_customer_shipments(
    integration_client,
    db_session,
    test_tenant,
):
    owner = await create_user(
        db_session, tenant_id=test_tenant.id, role=UserRole.CUSTOMER
    )
    viewer = await create_user(
        db_session, tenant_id=test_tenant.id, role=UserRole.CUSTOMER
    )
    shipment = await create_shipment_via_service(
        db_session,
        tenant_id=test_tenant.id,
        customer_id=owner.id,
    )

    list_resp = await integration_client.get(
        "/api/v1/shipments",
        headers=auth_headers_for_user(viewer),
    )
    assert list_resp.status_code == 200
    list_ids = {item["id"] for item in list_resp.json()["items"]}
    assert str(shipment.id) not in list_ids

    detail_resp = await integration_client.get(
        f"/api/v1/shipments/{shipment.id}",
        headers=auth_headers_for_user(viewer),
    )
    assert detail_resp.status_code == 404


@pytest.mark.asyncio
async def test_customer_dashboard_or_summary_safe_if_endpoint_exists(
    integration_client,
    db_session,
    test_tenant,
    test_customer_user: User,
):
    """
    Recipient portal dashboard: GET /api/v1/customer/shipments.
    Tenant-bound customers use GET /api/v1/shipments (customer-scoped list).
    No tenant-wide analytics endpoint exists for customers in this phase.
    """
    portal_email = f"portal-dash-{test_customer_user.id.hex[:8]}@example.com"
    portal_user = await create_portal_user(db_session, email=portal_email)
    await link_portal_membership(
        db_session,
        portal_user=portal_user,
        tenant_customer_user=test_customer_user,
        tenant_id=test_tenant.id,
    )
    await create_shipment_via_service(
        db_session,
        tenant_id=test_tenant.id,
        customer_id=test_customer_user.id,
    )
    other_customer = await create_user(
        db_session, tenant_id=test_tenant.id, role=UserRole.CUSTOMER
    )
    await create_shipment_via_service(
        db_session,
        tenant_id=test_tenant.id,
        customer_id=other_customer.id,
    )

    portal_resp = await integration_client.get(
        "/api/v1/customer/shipments",
        headers=auth_headers_for_user(portal_user),
    )
    assert portal_resp.status_code == 200
    portal_data = portal_resp.json()
    assert portal_data["total"] == 1
    assert portal_data["items"][0]["customer_id"] == str(test_customer_user.id)
    assert portal_data["items"][0]["tenant_id"] == str(test_tenant.id)

    tenant_customer_resp = await integration_client.get(
        "/api/v1/customer/shipments",
        headers=auth_headers_for_user(test_customer_user),
    )
    assert tenant_customer_resp.status_code == 403


@pytest.mark.asyncio
async def test_customer_cannot_access_admin_shipments_list(
    integration_client,
    db_session,
    test_tenant,
    test_customer_user: User,
    test_admin_user: User,
    customer_headers,
):
    """
    Current policy: CUSTOMER role may call GET /api/v1/shipments but results
    are scoped to customer_id == current user (not tenant-wide admin list).
    """
    own = await create_shipment_via_service(
        db_session,
        tenant_id=test_tenant.id,
        customer_id=test_customer_user.id,
    )
    other = await create_user(
        db_session, tenant_id=test_tenant.id, role=UserRole.CUSTOMER
    )
    foreign = await create_shipment_via_service(
        db_session,
        tenant_id=test_tenant.id,
        customer_id=other.id,
    )

    customer_resp = await integration_client.get(
        "/api/v1/shipments",
        headers=customer_headers,
    )
    assert customer_resp.status_code == 200
    customer_ids = {item["id"] for item in customer_resp.json()["items"]}
    assert str(own.id) in customer_ids
    assert str(foreign.id) not in customer_ids

    admin_resp = await integration_client.get(
        "/api/v1/shipments",
        headers=auth_headers_for_user(test_admin_user),
    )
    assert admin_resp.status_code == 200
    admin_ids = {item["id"] for item in admin_resp.json()["items"]}
    assert str(own.id) in admin_ids
    assert str(foreign.id) in admin_ids
