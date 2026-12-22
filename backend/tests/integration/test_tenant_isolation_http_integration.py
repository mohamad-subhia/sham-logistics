"""HTTP integration tests for cross-tenant and role-based shipment access."""

from __future__ import annotations

from uuid import UUID, uuid4

import pytest
from sqlalchemy import select

from app.models.shipment import Shipment
from app.models.user import User, UserRole
from tests.integration.helpers import (
    auth_headers_for_user,
    create_shipment_via_service,
    create_tenant,
    create_user,
    create_warehouse,
    minimal_shipment_create_payload,
)

pytestmark = pytest.mark.integration


@pytest.mark.asyncio
async def test_admin_cannot_get_other_tenant_shipment(
    integration_client, db_session, test_tenant, test_admin_user
):
    tenant_b = await create_tenant(db_session, name="Tenant B")
    customer_b = await create_user(db_session, tenant_id=tenant_b.id, role=UserRole.CUSTOMER)
    shipment_b = await create_shipment_via_service(
        db_session, tenant_id=tenant_b.id, customer_id=customer_b.id
    )

    headers = auth_headers_for_user(test_admin_user)
    response = await integration_client.get(
        f"/api/v1/shipments/{shipment_b.id}",
        headers=headers,
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Shipment not found"
    assert test_admin_user.tenant_id != tenant_b.id


@pytest.mark.asyncio
async def test_customer_cannot_get_other_customer_shipment(
    integration_client, db_session, test_tenant
):
    customer_one = await create_user(
        db_session, tenant_id=test_tenant.id, role=UserRole.CUSTOMER
    )
    customer_two = await create_user(
        db_session, tenant_id=test_tenant.id, role=UserRole.CUSTOMER
    )
    shipment = await create_shipment_via_service(
        db_session, tenant_id=test_tenant.id, customer_id=customer_one.id
    )

    headers = auth_headers_for_user(customer_two)
    response = await integration_client.get(
        f"/api/v1/shipments/{shipment.id}",
        headers=headers,
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Shipment not found"


@pytest.mark.asyncio
async def test_driver_cannot_get_unassigned_shipment(
    integration_client, db_session, test_tenant
):
    customer = await create_user(db_session, tenant_id=test_tenant.id, role=UserRole.CUSTOMER)
    driver_a = await create_user(db_session, tenant_id=test_tenant.id, role=UserRole.DRIVER)
    driver_b = await create_user(db_session, tenant_id=test_tenant.id, role=UserRole.DRIVER)

    shipment = await create_shipment_via_service(
        db_session,
        tenant_id=test_tenant.id,
        customer_id=customer.id,
        driver_id=driver_b.id,
    )

    headers = auth_headers_for_user(driver_a)
    response = await integration_client.get(
        f"/api/v1/shipments/{shipment.id}",
        headers=headers,
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Shipment not found"


@pytest.mark.asyncio
async def test_warehouse_wrong_tenant_rejected_on_shipment_create(
    integration_client, db_session, test_tenant, test_admin_user, test_customer_user
):
    tenant_b = await create_tenant(db_session, name="Tenant B WH")
    warehouse_b = await create_warehouse(db_session, tenant_b.id, name="Foreign WH")

    payload = minimal_shipment_create_payload(test_customer_user.id)
    payload["warehouse_id"] = str(warehouse_b.id)

    headers = auth_headers_for_user(test_admin_user)
    response = await integration_client.post(
        "/api/v1/shipments",
        json=payload,
        headers=headers,
    )

    assert response.status_code == 400
    assert "warehouse_id" in response.json()["detail"].lower()

    result = await db_session.execute(
        select(Shipment).where(Shipment.tracking_number == payload["tracking_number"])
    )
    assert result.scalar_one_or_none() is None
