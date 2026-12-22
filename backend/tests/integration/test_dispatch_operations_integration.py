"""Phase 14 dispatch operations integration tests."""

from __future__ import annotations

import pytest
from sqlalchemy import select

from app.models.dispatch_operations import DispatchEscalation, DispatchNote
from app.models.shipment import ShipmentStatus
from app.models.user import User, UserRole
from tests.integration.helpers import (
    auth_headers_for_user,
    create_shipment_via_service,
    create_user,
)

pytestmark = pytest.mark.integration


@pytest.mark.asyncio
async def test_dispatcher_dashboard_requires_auth(integration_client):
    response = await integration_client.get("/api/v1/dispatch-ops/dashboard/dispatcher")
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_dispatcher_can_view_dashboard(
    integration_client,
    dispatcher_headers,
):
    response = await integration_client.get(
        "/api/v1/dispatch-ops/dashboard/dispatcher",
        headers=dispatcher_headers,
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert "queue_size" in body
    assert "active_drivers" in body


@pytest.mark.asyncio
async def test_dispatcher_cannot_view_manager_dashboard(
    integration_client,
    dispatcher_headers,
):
    response = await integration_client.get(
        "/api/v1/dispatch-ops/dashboard/manager",
        headers=dispatcher_headers,
    )
    assert response.status_code == 403


@pytest.mark.asyncio
async def test_dispatch_manager_can_view_manager_dashboard(
    integration_client,
    dispatch_manager_headers,
):
    response = await integration_client.get(
        "/api/v1/dispatch-ops/dashboard/manager",
        headers=dispatch_manager_headers,
    )
    assert response.status_code == 200, response.text


@pytest.mark.asyncio
async def test_bulk_assign_and_dispatch_note(
    integration_client,
    db_session,
    test_tenant,
    test_dispatcher_user: User,
    test_driver_user: User,
):
    customer = await create_user(db_session, tenant_id=test_tenant.id, role=UserRole.CUSTOMER)
    shipment = await create_shipment_via_service(
        db_session,
        tenant_id=test_tenant.id,
        customer_id=customer.id,
    )
    shipment.status = ShipmentStatus.CREATED
    await db_session.flush()

    headers = auth_headers_for_user(test_dispatcher_user)
    assign_resp = await integration_client.post(
        "/api/v1/dispatch-ops/assign/bulk",
        json={
            "assignments": [
                {"shipment_id": str(shipment.id), "driver_id": str(test_driver_user.id)}
            ]
        },
        headers=headers,
    )
    assert assign_resp.status_code == 200, assign_resp.text
    assert assign_resp.json()["succeeded"] == 1

    note_resp = await integration_client.post(
        f"/api/v1/dispatch-ops/shipments/{shipment.id}/notes",
        json={"body": "Dispatch note from integration test", "is_internal": True},
        headers=headers,
    )
    assert note_resp.status_code == 201, note_resp.text

    note = await db_session.scalar(
        select(DispatchNote).where(DispatchNote.shipment_id == shipment.id).limit(1)
    )
    assert note is not None


@pytest.mark.asyncio
async def test_create_escalation_workflow(
    integration_client,
    db_session,
    test_tenant,
    test_dispatcher_user: User,
):
    customer = await create_user(db_session, tenant_id=test_tenant.id, role=UserRole.CUSTOMER)
    shipment = await create_shipment_via_service(
        db_session,
        tenant_id=test_tenant.id,
        customer_id=customer.id,
    )
    shipment.status = ShipmentStatus.DELAYED
    await db_session.flush()

    headers = auth_headers_for_user(test_dispatcher_user)
    response = await integration_client.post(
        "/api/v1/dispatch-ops/escalations",
        json={
            "shipment_id": str(shipment.id),
            "reason": "Severe delay on route",
            "priority": "high",
        },
        headers=headers,
    )
    assert response.status_code == 201, response.text

    esc = await db_session.scalar(
        select(DispatchEscalation).where(DispatchEscalation.shipment_id == shipment.id).limit(1)
    )
    assert esc is not None
    assert esc.priority.value == "high"


@pytest.mark.asyncio
async def test_warehouse_staff_denied_dispatch_ops(
    integration_client,
    warehouse_staff_headers,
):
    response = await integration_client.get(
        "/api/v1/dispatch-ops/dashboard/dispatcher",
        headers=warehouse_staff_headers,
    )
    assert response.status_code == 403


@pytest.mark.asyncio
async def test_dispatch_manager_can_create_update_delete_shipment_via_dispatch_ops(
    integration_client,
    db_session,
    test_tenant,
    dispatch_manager_headers,
    test_driver_user: User,
):
    customer = await create_user(db_session, tenant_id=test_tenant.id, role=UserRole.CUSTOMER)
    payload = {
        "customer_id": str(customer.id),
        "tracking_number": "SHIP-DISPATCH-TEST-001",
        "origin": {"lat": 33.5138, "lng": 36.2765, "address": "Damascus", "city": "Damascus"},
        "destination": {"lat": 31.9454, "lng": 35.9284, "address": "Amman", "city": "Amman"},
        "estimated_delivery": "2030-01-10T10:00:00Z",
        "weight_kg": 5.5,
        "package_type": "box",
        "description": "Dispatch-managed shipment",
        "base_price": 25,
        "total_price": 30,
        "driver_id": str(test_driver_user.id),
    }
    create_resp = await integration_client.post(
        "/api/v1/dispatch-ops/shipments",
        json=payload,
        headers=dispatch_manager_headers,
    )
    assert create_resp.status_code == 201, create_resp.text
    created = create_resp.json()
    shipment_id = created["id"]

    patch_resp = await integration_client.patch(
        f"/api/v1/dispatch-ops/shipments/{shipment_id}",
        json={"notes": "updated by dispatch manager", "is_urgent": True},
        headers=dispatch_manager_headers,
    )
    assert patch_resp.status_code == 200, patch_resp.text
    assert patch_resp.json()["is_urgent"] is True

    delete_resp = await integration_client.delete(
        f"/api/v1/dispatch-ops/shipments/{shipment_id}",
        headers=dispatch_manager_headers,
    )
    assert delete_resp.status_code == 204, delete_resp.text

    activity_resp = await integration_client.get(
        f"/api/v1/dispatch-ops/activity?shipment_id={shipment_id}",
        headers=dispatch_manager_headers,
    )
    assert activity_resp.status_code == 200, activity_resp.text
    assert activity_resp.json()["total"] >= 1


@pytest.mark.asyncio
async def test_dispatcher_cannot_delete_shipment_via_dispatch_ops(
    integration_client,
    db_session,
    test_tenant,
    test_dispatcher_user: User,
):
    customer = await create_user(db_session, tenant_id=test_tenant.id, role=UserRole.CUSTOMER)
    shipment = await create_shipment_via_service(
        db_session,
        tenant_id=test_tenant.id,
        customer_id=customer.id,
    )
    headers = auth_headers_for_user(test_dispatcher_user)
    response = await integration_client.delete(
        f"/api/v1/dispatch-ops/shipments/{shipment.id}",
        headers=headers,
    )
    assert response.status_code == 403


@pytest.mark.asyncio
async def test_dispatcher_can_retry_delayed_shipment_to_second_attempt(
    integration_client,
    db_session,
    test_tenant,
    test_dispatcher_user: User,
):
    customer = await create_user(db_session, tenant_id=test_tenant.id, role=UserRole.CUSTOMER)
    shipment = await create_shipment_via_service(
        db_session,
        tenant_id=test_tenant.id,
        customer_id=customer.id,
    )
    shipment.status = ShipmentStatus.DELAYED
    await db_session.flush()

    headers = auth_headers_for_user(test_dispatcher_user)
    response = await integration_client.post(
        f"/api/v1/dispatch-ops/shipments/{shipment.id}/handle-delay",
        json={"action": "retry", "note": "second attempt"},
        headers=headers,
    )
    assert response.status_code == 200, response.text

    await db_session.refresh(shipment)
    assert shipment.status == ShipmentStatus.IN_TRANSIT
