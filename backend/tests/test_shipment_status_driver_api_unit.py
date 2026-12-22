"""Driver PATCH /shipments/{id}/status — permission and transition rules (mocked DB service)."""

from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest
from fastapi import HTTPException

from app.api.shipments import update_shipment_status
from app.models.shipment import Shipment, ShipmentStatus
from app.models.user import User, UserRole
from app.schemas.shipment import ShipmentStatusUpdate
from tests.helpers.db_mock import make_async_db_mock


def _mock_http_request():
    req = MagicMock()
    req.client.host = "127.0.0.1"
    req.headers.get.return_value = "unit-test"
    return req


def _driver_user(tenant_id, uid):
    u = User(
        email="d@x.com",
        hashed_password="x",
        full_name="D",
        role=UserRole.DRIVER,
        tenant_id=tenant_id,
    )
    u.id = uid
    return u


def _shipment(tenant_id, sid, driver_id, st):
    now = datetime.now(timezone.utc)
    s = Shipment(
        tenant_id=tenant_id,
        tracking_number="T-UNIT",
        status=st,
        origin={"lat": 0, "lng": 0, "address": "a"},
        destination={"lat": 1, "lng": 1, "address": "b"},
        estimated_delivery=now,
        weight_kg=1.0,
        description="x",
        package_type="box",
        base_price=0.0,
        total_price=0.0,
        driver_id=driver_id,
        customer_id=uuid4(),
    )
    s.id = sid
    s.created_at = now
    s.updated_at = now
    s.is_urgent = False
    s.notify_on_location_updates = False
    s.ai_risk_score = 0.0
    s.ai_delay_probability = 0.0
    return s


@pytest.mark.asyncio
async def test_assigned_driver_picked_up_to_in_transit_200():
    tid, sid, did = uuid4(), uuid4(), uuid4()
    user = _driver_user(tid, did)
    ship = _shipment(tid, sid, did, ShipmentStatus.PICKED_UP)
    req = ShipmentStatusUpdate(status=ShipmentStatus.IN_TRANSIT)
    updated = _shipment(tid, sid, did, ShipmentStatus.IN_TRANSIT)

    with patch("app.api.shipments.ShipmentService") as msvc, patch(
        "app.api.shipments.notify_shipment_status_changed",
        new_callable=AsyncMock,
    ):
        inst = msvc.return_value
        inst.get_shipment = AsyncMock(return_value=ship)
        inst.update_shipment_status = AsyncMock(return_value=updated)
        out = await update_shipment_status(
            shipment_id=sid,
            request=req,
            http_request=_mock_http_request(),
            db=make_async_db_mock(),
            current_user=user,
            tenant_id=tid,
        )

    assert out.status == ShipmentStatus.IN_TRANSIT
    assert out.tracking_number == "T-UNIT"
    kw = inst.update_shipment_status.await_args.kwargs
    assert kw["transition_allowlist"] == [
        ShipmentStatus.IN_TRANSIT,
        ShipmentStatus.DELAYED,
    ]


@pytest.mark.asyncio
async def test_assigned_driver_in_transit_to_delivered_200():
    tid, sid, did = uuid4(), uuid4(), uuid4()
    user = _driver_user(tid, did)
    ship = _shipment(tid, sid, did, ShipmentStatus.IN_TRANSIT)
    req = ShipmentStatusUpdate(status=ShipmentStatus.DELIVERED)
    updated = _shipment(tid, sid, did, ShipmentStatus.DELIVERED)

    with patch("app.api.shipments.ShipmentService") as msvc, patch(
        "app.api.shipments.notify_shipment_status_changed",
        new_callable=AsyncMock,
    ):
        inst = msvc.return_value
        inst.get_shipment = AsyncMock(return_value=ship)
        inst.update_shipment_status = AsyncMock(return_value=updated)
        out = await update_shipment_status(
            shipment_id=sid,
            request=req,
            http_request=_mock_http_request(),
            db=make_async_db_mock(),
            current_user=user,
            tenant_id=tid,
        )

    assert out.status == ShipmentStatus.DELIVERED
    inst.update_shipment_status.assert_awaited_once()


@pytest.mark.asyncio
async def test_wrong_driver_gets_403():
    tid, sid, did_a, did_b = uuid4(), uuid4(), uuid4(), uuid4()
    user = _driver_user(tid, did_b)
    ship = _shipment(tid, sid, did_a, ShipmentStatus.IN_TRANSIT)
    req = ShipmentStatusUpdate(status=ShipmentStatus.DELIVERED)

    with patch("app.api.shipments.ShipmentService") as msvc:
        msvc.return_value.get_shipment = AsyncMock(return_value=ship)
        with pytest.raises(HTTPException) as ei:
            await update_shipment_status(
                shipment_id=sid,
                request=req,
                http_request=_mock_http_request(),
            db=AsyncMock(),
                current_user=user,
                tenant_id=tid,
            )
    assert ei.value.status_code == 403


@pytest.mark.asyncio
async def test_unassigned_shipment_driver_gets_403():
    tid, sid, did = uuid4(), uuid4(), uuid4()
    user = _driver_user(tid, did)
    ship = _shipment(tid, sid, None, ShipmentStatus.ASSIGNED)
    req = ShipmentStatusUpdate(status=ShipmentStatus.PICKED_UP)

    with patch("app.api.shipments.ShipmentService") as msvc:
        msvc.return_value.get_shipment = AsyncMock(return_value=ship)
        with pytest.raises(HTTPException) as ei:
            await update_shipment_status(
                shipment_id=sid,
                request=req,
                http_request=_mock_http_request(),
            db=AsyncMock(),
                current_user=user,
                tenant_id=tid,
            )
    assert ei.value.status_code == 403


@pytest.mark.asyncio
async def test_driver_invalid_transition_gets_400():
    tid, sid, did = uuid4(), uuid4(), uuid4()
    user = _driver_user(tid, did)
    ship = _shipment(tid, sid, did, ShipmentStatus.ASSIGNED)
    req = ShipmentStatusUpdate(status=ShipmentStatus.DELIVERED)

    with patch("app.api.shipments.ShipmentService") as msvc:
        msvc.return_value.get_shipment = AsyncMock(return_value=ship)
        with pytest.raises(HTTPException) as ei:
            await update_shipment_status(
                shipment_id=sid,
                request=req,
                http_request=_mock_http_request(),
            db=AsyncMock(),
                current_user=user,
                tenant_id=tid,
            )
    assert ei.value.status_code == 400


@pytest.mark.asyncio
async def test_shipment_missing_gets_404():
    tid, sid, did = uuid4(), uuid4(), uuid4()
    user = _driver_user(tid, did)
    req = ShipmentStatusUpdate(status=ShipmentStatus.PICKED_UP)

    with patch("app.api.shipments.ShipmentService") as msvc:
        msvc.return_value.get_shipment = AsyncMock(return_value=None)
        with pytest.raises(HTTPException) as ei:
            await update_shipment_status(
                shipment_id=sid,
                request=req,
                http_request=_mock_http_request(),
            db=AsyncMock(),
                current_user=user,
                tenant_id=tid,
            )
    assert ei.value.status_code == 404
