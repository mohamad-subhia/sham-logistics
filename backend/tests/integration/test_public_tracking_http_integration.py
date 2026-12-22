"""HTTP integration tests for public tracking endpoint safety."""

from __future__ import annotations

import re
from uuid import uuid4

import pytest

from app.models.user import UserRole
from tests.integration.helpers import create_shipment_via_service, create_user

pytestmark = pytest.mark.integration

INTERNAL_FIELDS = frozenset(
    {
        "id",
        "tenant_id",
        "driver_id",
        "customer_id",
        "warehouse_id",
        "created_by",
        "updated_by",
        "hashed_password",
        "refresh_token",
    }
)

UUID_PATTERN = re.compile(
    r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$",
    re.I,
)


@pytest.mark.asyncio
async def test_public_tracking_by_tracking_number_returns_safe_data(
    integration_client, db_session, test_tenant
):
    customer = await create_user(db_session, tenant_id=test_tenant.id, role=UserRole.CUSTOMER)
    shipment = await create_shipment_via_service(
        db_session, tenant_id=test_tenant.id, customer_id=customer.id
    )

    response = await integration_client.get(
        f"/api/v1/public/track/{shipment.tracking_number}"
    )

    assert response.status_code == 200
    data = response.json()

    assert data["tracking_number"] == shipment.tracking_number
    assert data["status"]
    assert INTERNAL_FIELDS.isdisjoint(data.keys())
    assert str(shipment.id) not in str(data)


@pytest.mark.asyncio
async def test_public_tracking_unknown_number_returns_404(integration_client):
    response = await integration_client.get(
        "/api/v1/public/track/DOES-NOT-EXIST-00000000"
    )
    assert response.status_code == 404
    assert response.json()["detail"] == "Shipment not found"


@pytest.mark.asyncio
async def test_public_tracking_does_not_accept_random_uuid_as_tracking_number(
    integration_client,
):
    random_uuid = str(uuid4())
    response = await integration_client.get(f"/api/v1/public/track/{random_uuid}")
    assert response.status_code == 404


@pytest.mark.asyncio
async def test_public_tracking_should_not_expose_internal_shipment_uuid(
    integration_client, db_session, test_tenant
):
    customer = await create_user(db_session, tenant_id=test_tenant.id, role=UserRole.CUSTOMER)
    shipment = await create_shipment_via_service(
        db_session, tenant_id=test_tenant.id, customer_id=customer.id
    )

    response = await integration_client.get(
        f"/api/v1/public/track/{shipment.tracking_number}"
    )
    assert response.status_code == 200
    data = response.json()
    assert "id" not in data
    assert str(shipment.id) not in str(data)
