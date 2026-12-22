"""HTTP integration tests for shipment create / assign / status lifecycle."""

from __future__ import annotations

import pytest
from uuid import UUID
from sqlalchemy import select, func

from app.models.shipment import Shipment, ShipmentStatus
from app.models.shipment_status_history import ShipmentStatusHistory
from app.models.user import User, UserRole
from tests.integration.helpers import (
    assign_driver_via_service,
    auth_headers_for_user,
    create_user,
    minimal_shipment_create_payload,
)

pytestmark = pytest.mark.integration


@pytest.mark.asyncio
async def test_admin_can_create_shipment(
    integration_client,
    db_session,
    test_tenant,
    test_admin_user: User,
    test_customer_user: User,
):
    payload = minimal_shipment_create_payload(test_customer_user.id)
    headers = auth_headers_for_user(test_admin_user)

    response = await integration_client.post(
        "/api/v1/shipments",
        json=payload,
        headers=headers,
    )

    assert response.status_code == 201
    data = response.json()
    assert data["tracking_number"]
    assert data["tenant_id"] == str(test_tenant.id)
    assert data["customer_id"] == str(test_customer_user.id)
    assert data["status"] == ShipmentStatus.CREATED.value

    row = await db_session.get(Shipment, UUID(data["id"]))
    assert row is not None
    assert row.tenant_id == test_tenant.id


@pytest.mark.asyncio
async def test_admin_can_assign_driver(
    integration_client,
    db_session,
    test_tenant,
    test_admin_user: User,
    test_customer_user: User,
    test_driver_user: User,
):
    payload = minimal_shipment_create_payload(test_customer_user.id)
    headers = auth_headers_for_user(test_admin_user)

    create_resp = await integration_client.post(
        "/api/v1/shipments",
        json=payload,
        headers=headers,
    )
    assert create_resp.status_code == 201
    shipment_id = create_resp.json()["id"]

    assign_resp = await integration_client.post(
        f"/api/v1/shipments/{shipment_id}/assign-driver",
        params={"driver_id": str(test_driver_user.id)},
        headers=headers,
    )

    assert assign_resp.status_code == 200
    data = assign_resp.json()
    assert data["driver_id"] == str(test_driver_user.id)
    assert data["status"] == ShipmentStatus.ASSIGNED.value


@pytest.mark.asyncio
async def test_driver_can_update_assigned_shipment_status(
    integration_client,
    db_session,
    test_tenant,
    test_admin_user: User,
    test_customer_user: User,
    test_driver_user: User,
):
    payload = minimal_shipment_create_payload(test_customer_user.id)
    admin_headers = auth_headers_for_user(test_admin_user)

    create_resp = await integration_client.post(
        "/api/v1/shipments",
        json=payload,
        headers=admin_headers,
    )
    shipment_id = UUID(create_resp.json()["id"])

    await assign_driver_via_service(
        db_session,
        shipment_id=shipment_id,
        tenant_id=test_tenant.id,
        driver_id=test_driver_user.id,
    )

    driver_headers = auth_headers_for_user(test_driver_user)
    response = await integration_client.patch(
        f"/api/v1/shipments/{shipment_id}/status",
        json={"status": ShipmentStatus.PICKED_UP.value},
        headers=driver_headers,
    )

    assert response.status_code == 200
    assert response.json()["status"] == ShipmentStatus.PICKED_UP.value


@pytest.mark.asyncio
async def test_driver_cannot_update_unassigned_shipment_status(
    integration_client,
    db_session,
    test_tenant,
    test_admin_user: User,
    test_customer_user: User,
    test_driver_user: User,
):
    other_driver = await create_user(
        db_session, tenant_id=test_tenant.id, role=UserRole.DRIVER
    )

    payload = minimal_shipment_create_payload(test_customer_user.id)
    admin_headers = auth_headers_for_user(test_admin_user)
    create_resp = await integration_client.post(
        "/api/v1/shipments",
        json=payload,
        headers=admin_headers,
    )
    shipment_id = UUID(create_resp.json()["id"])

    await assign_driver_via_service(
        db_session,
        shipment_id=shipment_id,
        tenant_id=test_tenant.id,
        driver_id=other_driver.id,
    )

    driver_headers = auth_headers_for_user(test_driver_user)
    response = await integration_client.patch(
        f"/api/v1/shipments/{shipment_id}/status",
        json={"status": ShipmentStatus.PICKED_UP.value},
        headers=driver_headers,
    )

    assert response.status_code == 403
    assert "Cannot update shipment status" in response.json()["detail"]


@pytest.mark.asyncio
async def test_invalid_status_transition_rejected(
    integration_client,
    test_admin_user: User,
    test_customer_user: User,
):
    payload = minimal_shipment_create_payload(test_customer_user.id)
    headers = auth_headers_for_user(test_admin_user)

    create_resp = await integration_client.post(
        "/api/v1/shipments",
        json=payload,
        headers=headers,
    )
    shipment_id = create_resp.json()["id"]

    response = await integration_client.patch(
        f"/api/v1/shipments/{shipment_id}/status",
        json={"status": ShipmentStatus.DELIVERED.value},
        headers=headers,
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Invalid status transition"


@pytest.mark.asyncio
async def test_status_history_created_when_status_changes(
    integration_client,
    db_session,
    test_tenant,
    test_admin_user: User,
    test_customer_user: User,
    test_driver_user: User,
):
    payload = minimal_shipment_create_payload(test_customer_user.id)
    admin_headers = auth_headers_for_user(test_admin_user)

    create_resp = await integration_client.post(
        "/api/v1/shipments",
        json=payload,
        headers=admin_headers,
    )
    shipment_id = UUID(create_resp.json()["id"])

    await assign_driver_via_service(
        db_session,
        shipment_id=shipment_id,
        tenant_id=test_tenant.id,
        driver_id=test_driver_user.id,
    )

    before = await db_session.scalar(
        select(func.count())
        .select_from(ShipmentStatusHistory)
        .where(ShipmentStatusHistory.shipment_id == shipment_id)
    )

    driver_headers = auth_headers_for_user(test_driver_user)
    response = await integration_client.patch(
        f"/api/v1/shipments/{shipment_id}/status",
        json={"status": ShipmentStatus.PICKED_UP.value},
        headers=driver_headers,
    )
    assert response.status_code == 200

    after = await db_session.scalar(
        select(func.count())
        .select_from(ShipmentStatusHistory)
        .where(ShipmentStatusHistory.shipment_id == shipment_id)
    )
    assert after > before

    latest = await db_session.execute(
        select(ShipmentStatusHistory)
        .where(ShipmentStatusHistory.shipment_id == shipment_id)
        .order_by(ShipmentStatusHistory.changed_at.desc())
        .limit(1)
    )
    hist = latest.scalar_one()
    assert hist.new_status == ShipmentStatus.PICKED_UP
