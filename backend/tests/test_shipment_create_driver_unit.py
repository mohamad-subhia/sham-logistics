"""Shipment create: driver_id sets ASSIGNED + history (mocked DB)."""

from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest

from app.models.shipment import ShipmentStatus
from app.models.user import User, UserRole
from app.services.shipment_service import ShipmentService


def _origin_dest():
    o = {"lat": 1.0, "lng": 2.0, "address": "A"}
    d = {"lat": 3.0, "lng": 4.0, "address": "B"}
    return o, d


@pytest.mark.asyncio
async def test_create_shipment_without_driver_is_created():
    db = MagicMock()
    db.add = MagicMock()
    tenant = MagicMock()
    tenant.ai_enabled = False
    db.get = AsyncMock(return_value=tenant)

    sub_result = MagicMock()
    sub_result.scalar_one_or_none = MagicMock(return_value=None)

    db.execute = AsyncMock(return_value=sub_result)
    db.flush = AsyncMock()
    db.commit = AsyncMock()
    db.refresh = AsyncMock()

    with patch("app.services.shipment_service.Shipment") as MSh:
        ship = MagicMock()
        ship.id = uuid4()
        MSh.return_value = ship

        svc = ShipmentService(db)
        out = await svc.create_shipment(
            tenant_id=uuid4(),
            customer_id=uuid4(),
            origin=_origin_dest()[0],
            destination=_origin_dest()[1],
            estimated_delivery=datetime.now(timezone.utc),
            weight_kg=1.0,
            package_type="box",
            description="x",
            base_price=1.0,
            total_price=2.0,
            driver_id=None,
        )

    assert out is ship
    kw = MSh.call_args.kwargs
    assert kw["status"] == ShipmentStatus.CREATED
    assert kw["driver_id"] is None
    db.execute.assert_awaited_once()


@pytest.mark.asyncio
async def test_create_shipment_with_driver_is_assigned():
    db = MagicMock()
    db.add = MagicMock()
    tenant = MagicMock()
    tenant.ai_enabled = False
    db.get = AsyncMock(return_value=tenant)

    driver_row = MagicMock(spec=User)
    driver_row.role = UserRole.DRIVER

    driver_exec = MagicMock()
    driver_exec.scalar_one_or_none = MagicMock(return_value=driver_row)

    sub_result = MagicMock()
    sub_result.scalar_one_or_none = MagicMock(return_value=None)

    db.execute = AsyncMock(side_effect=[driver_exec, sub_result])
    db.flush = AsyncMock()
    db.commit = AsyncMock()
    db.refresh = AsyncMock()

    did = uuid4()
    with patch("app.services.shipment_service.Shipment") as MSh:
        ship = MagicMock()
        ship.id = uuid4()
        MSh.return_value = ship

        svc = ShipmentService(db)
        out = await svc.create_shipment(
            tenant_id=uuid4(),
            customer_id=uuid4(),
            origin=_origin_dest()[0],
            destination=_origin_dest()[1],
            estimated_delivery=datetime.now(timezone.utc),
            weight_kg=1.0,
            package_type="box",
            description="x",
            base_price=1.0,
            total_price=2.0,
            driver_id=did,
        )

    assert out is ship
    kw = MSh.call_args.kwargs
    assert kw["status"] == ShipmentStatus.ASSIGNED
    assert kw["driver_id"] == did
    assert db.execute.await_count == 2


@pytest.mark.asyncio
async def test_create_shipment_invalid_driver_returns_none():
    db = MagicMock()
    db.add = MagicMock()
    tenant = MagicMock()
    tenant.ai_enabled = False
    db.get = AsyncMock(return_value=tenant)

    driver_exec = MagicMock()
    driver_exec.scalar_one_or_none = MagicMock(return_value=None)

    db.execute = AsyncMock(return_value=driver_exec)
    db.flush = AsyncMock()
    with patch("app.services.shipment_service.Shipment") as MSh:
        svc = ShipmentService(db)
        out = await svc.create_shipment(
            tenant_id=uuid4(),
            customer_id=uuid4(),
            origin=_origin_dest()[0],
            destination=_origin_dest()[1],
            estimated_delivery=datetime.now(timezone.utc),
            weight_kg=1.0,
            package_type="box",
            description="x",
            base_price=1.0,
            total_price=2.0,
            driver_id=uuid4(),
        )

    assert out is None
    MSh.assert_not_called()


@pytest.mark.asyncio
async def test_create_shipment_non_driver_user_returns_none():
    db = MagicMock()
    db.add = MagicMock()
    tenant = MagicMock()
    tenant.ai_enabled = False
    db.get = AsyncMock(return_value=tenant)

    wrong = MagicMock()
    wrong.role = UserRole.ORG_ADMIN

    driver_exec = MagicMock()
    driver_exec.scalar_one_or_none = MagicMock(return_value=wrong)

    db.execute = AsyncMock(return_value=driver_exec)
    db.flush = AsyncMock()

    with patch("app.services.shipment_service.Shipment") as MSh:
        svc = ShipmentService(db)
        out = await svc.create_shipment(
            tenant_id=uuid4(),
            customer_id=uuid4(),
            origin=_origin_dest()[0],
            destination=_origin_dest()[1],
            estimated_delivery=datetime.now(timezone.utc),
            weight_kg=1.0,
            package_type="box",
            description="x",
            base_price=1.0,
            total_price=2.0,
            driver_id=uuid4(),
        )

    assert out is None
    MSh.assert_not_called()
