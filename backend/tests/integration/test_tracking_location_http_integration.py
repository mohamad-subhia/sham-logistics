"""HTTP integration tests for driver GPS location POST /api/v1/tracking/location."""

from __future__ import annotations

from uuid import UUID

import pytest
from sqlalchemy import func, select

from app.models.shipment import Shipment, ShipmentStatus
from app.models.tracking import TrackingEvent
from app.models.user import User, UserRole
from tests.integration.helpers import (
    assign_driver_via_service,
    auth_headers_for_user,
    create_shipment_via_service,
    create_user,
    tracking_location_payload,
)

pytestmark = pytest.mark.integration


@pytest.mark.asyncio
async def test_assigned_driver_can_post_location(
    integration_client,
    db_session,
    test_tenant,
    test_customer_user: User,
    test_driver_user: User,
    driver_headers,
):
    shipment = await create_shipment_via_service(
        db_session,
        tenant_id=test_tenant.id,
        customer_id=test_customer_user.id,
    )
    await assign_driver_via_service(
        db_session,
        shipment_id=shipment.id,
        tenant_id=test_tenant.id,
        driver_id=test_driver_user.id,
    )

    payload = tracking_location_payload(shipment.id)
    response = await integration_client.post(
        "/api/v1/tracking/location",
        json=payload,
        headers=driver_headers,
    )

    assert response.status_code == 201
    data = response.json()
    assert data["shipment_id"] == str(shipment.id)
    assert data["tenant_id"] == str(test_tenant.id)
    assert data["latitude"] == payload["latitude"]
    assert data["longitude"] == payload["longitude"]

    event_count = await db_session.scalar(
        select(func.count())
        .select_from(TrackingEvent)
        .where(
            TrackingEvent.shipment_id == shipment.id,
            TrackingEvent.tenant_id == test_tenant.id,
        )
    )
    assert event_count == 1

    row = await db_session.get(Shipment, shipment.id)
    assert row is not None
    assert row.current_latitude == payload["latitude"]
    assert row.current_longitude == payload["longitude"]
    assert row.status == ShipmentStatus.IN_TRANSIT


@pytest.mark.asyncio
async def test_wrong_driver_cannot_post_location(
    integration_client,
    db_session,
    test_tenant,
    test_customer_user: User,
    test_driver_user: User,
    driver_headers,
):
    other_driver = await create_user(
        db_session, tenant_id=test_tenant.id, role=UserRole.DRIVER
    )
    shipment = await create_shipment_via_service(
        db_session,
        tenant_id=test_tenant.id,
        customer_id=test_customer_user.id,
        driver_id=other_driver.id,
    )

    payload = tracking_location_payload(shipment.id)
    response = await integration_client.post(
        "/api/v1/tracking/location",
        json=payload,
        headers=driver_headers,
    )

    assert response.status_code == 403
    assert "another driver" in response.json()["detail"].lower()


@pytest.mark.asyncio
async def test_customer_cannot_post_tracking_location(
    integration_client,
    db_session,
    test_tenant,
    test_customer_user: User,
    test_driver_user: User,
    customer_headers,
):
    shipment = await create_shipment_via_service(
        db_session,
        tenant_id=test_tenant.id,
        customer_id=test_customer_user.id,
        driver_id=test_driver_user.id,
    )

    payload = tracking_location_payload(shipment.id)
    response = await integration_client.post(
        "/api/v1/tracking/location",
        json=payload,
        headers=customer_headers,
    )

    assert response.status_code == 403


@pytest.mark.asyncio
async def test_invalid_coordinates_rejected(
    integration_client,
    db_session,
    test_tenant,
    test_customer_user: User,
    test_driver_user: User,
    driver_headers,
):
    shipment = await create_shipment_via_service(
        db_session,
        tenant_id=test_tenant.id,
        customer_id=test_customer_user.id,
        driver_id=test_driver_user.id,
    )

    payload = tracking_location_payload(shipment.id, latitude=91.0, longitude=36.0)
    response = await integration_client.post(
        "/api/v1/tracking/location",
        json=payload,
        headers=driver_headers,
    )

    assert response.status_code == 422
