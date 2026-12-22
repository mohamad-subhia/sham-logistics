"""Warehouse REST API: role gates, tenant isolation, CRUD, metrics."""

from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest
from fastapi import HTTPException

from app.api.deps import require_role
from app.api.warehouse_role_sets import WAREHOUSE_MANAGE_ROLES, WAREHOUSE_VIEW_ROLES
from app.api.warehouses import (
    create_warehouse,
    deactivate_warehouse,
    get_warehouse,
    list_warehouses,
    update_warehouse,
)
from app.api.shipments import create_shipment
from app.models.user import UserRole
from app.schemas.shipment import ShipmentCreate, LocationSchema
from app.schemas.warehouse import WarehouseResponse
from app.services.warehouse_service import WarehouseHasActiveShipmentsError
from tests.helpers.db_mock import make_async_db_mock


def _mock_http_request():
    req = MagicMock()
    req.client.host = "127.0.0.1"
    req.headers.get.return_value = "unit-test"
    return req


def test_warehouse_view_roles_match_frontend_policy():
    assert UserRole.ORG_ADMIN in WAREHOUSE_VIEW_ROLES
    assert UserRole.WAREHOUSE_STAFF in WAREHOUSE_VIEW_ROLES
    assert UserRole.DRIVER not in WAREHOUSE_VIEW_ROLES
    assert UserRole.CUSTOMER not in WAREHOUSE_VIEW_ROLES
    assert UserRole.PLATFORM_ADMIN not in WAREHOUSE_VIEW_ROLES


def test_warehouse_manage_roles_exclude_warehouse_staff():
    assert UserRole.WAREHOUSE_STAFF not in WAREHOUSE_MANAGE_ROLES
    assert UserRole.LOGISTICS_MANAGER in WAREHOUSE_MANAGE_ROLES
    assert UserRole.MANUFACTURER in WAREHOUSE_MANAGE_ROLES


@pytest.mark.asyncio
async def test_org_admin_passes_warehouse_view_role_gate():
    check = require_role(*WAREHOUSE_VIEW_ROLES)
    user = MagicMock()
    user.role = UserRole.ORG_ADMIN
    assert await check(current_user=user) is user


@pytest.mark.asyncio
async def test_warehouse_staff_passes_view_but_not_manage():
    view = require_role(*WAREHOUSE_VIEW_ROLES)
    manage = require_role(*WAREHOUSE_MANAGE_ROLES)
    user = MagicMock()
    user.role = UserRole.WAREHOUSE_STAFF
    assert await view(current_user=user) is user
    with pytest.raises(HTTPException) as exc:
        await manage(current_user=user)
    assert exc.value.status_code == 403


@pytest.mark.asyncio
async def test_driver_denied_warehouse_view():
    check = require_role(*WAREHOUSE_VIEW_ROLES)
    user = MagicMock()
    user.role = UserRole.DRIVER
    with pytest.raises(HTTPException) as exc:
        await check(current_user=user)
    assert exc.value.status_code == 403


@pytest.mark.asyncio
async def test_customer_denied_warehouse_view():
    check = require_role(*WAREHOUSE_VIEW_ROLES)
    user = MagicMock()
    user.role = UserRole.CUSTOMER
    with pytest.raises(HTTPException) as exc:
        await check(current_user=user)
    assert exc.value.status_code == 403


def _warehouse_row(*, tenant_id, name="Main WH"):
    return {
        "id": uuid4(),
        "name": name,
        "address": "123 St",
        "city": "Damascus",
        "country": "SY",
        "latitude": 33.5,
        "longitude": 36.3,
        "capacity": 100,
        "is_active": True,
        "notes": None,
        "created_at": datetime.now(timezone.utc),
        "updated_at": datetime.now(timezone.utc),
        "shipment_count": 2,
        "active_shipments": 1,
        "inbound_count": 1,
        "outbound_count": 1,
    }


@pytest.mark.asyncio
async def test_list_warehouses_returns_tenant_items():
    tenant_id = uuid4()
    row = _warehouse_row(tenant_id=tenant_id)
    db = AsyncMock()
    user = MagicMock()

    with patch("app.api.warehouses.WarehouseService") as MockSvc:
        MockSvc.return_value.list_warehouses = AsyncMock(return_value=([row], 1))
        result = await list_warehouses(
            db=db,
            current_user=user,
            tenant_id=tenant_id,
            skip=0,
            limit=50,
            active_only=False,
        )

    assert result.total == 1
    assert len(result.items) == 1
    assert result.items[0].name == "Main WH"
    assert "tenant_id" not in result.items[0].model_dump()


@pytest.mark.asyncio
async def test_create_warehouse_uses_tenant_from_context():
    tenant_id = uuid4()
    row = _warehouse_row(tenant_id=tenant_id)
    db = make_async_db_mock()
    db.commit = AsyncMock()
    user = MagicMock()
    user.role = UserRole.ORG_ADMIN

    from app.schemas.warehouse import WarehouseCreate

    body = WarehouseCreate(name="North Hub", city="Aleppo")

    with patch("app.api.warehouses.WarehouseService") as MockSvc:
        MockSvc.return_value.create_warehouse = AsyncMock(return_value=row)
        result = await create_warehouse(
            request=body,
            http_request=_mock_http_request(),
            db=db,
            current_user=user,
            tenant_id=tenant_id,
        )

    MockSvc.return_value.create_warehouse.assert_awaited_once()
    call_args = MockSvc.return_value.create_warehouse.await_args
    assert call_args.args[0] == tenant_id
    assert call_args.args[1]["name"] == "North Hub"
    assert isinstance(result, WarehouseResponse)


@pytest.mark.asyncio
async def test_get_warehouse_404_outside_tenant():
    tenant_id = uuid4()
    db = AsyncMock()
    user = MagicMock()

    with patch("app.api.warehouses.WarehouseService") as MockSvc:
        MockSvc.return_value.get_warehouse = AsyncMock(return_value=None)
        with pytest.raises(HTTPException) as exc:
            await get_warehouse(
                warehouse_id=uuid4(),
                db=db,
                current_user=user,
                tenant_id=tenant_id,
            )
    assert exc.value.status_code == 404


@pytest.mark.asyncio
async def test_update_warehouse_wrong_tenant_404():
    tenant_id = uuid4()
    db = AsyncMock()
    user = MagicMock()

    from app.schemas.warehouse import WarehouseUpdate

    with patch("app.api.warehouses.WarehouseService") as MockSvc:
        MockSvc.return_value.get_warehouse = AsyncMock(return_value={"name": "Before"})
        MockSvc.return_value.update_warehouse = AsyncMock(return_value=None)
        with pytest.raises(HTTPException) as exc:
            await update_warehouse(
                warehouse_id=uuid4(),
                request=WarehouseUpdate(name="X"),
                http_request=_mock_http_request(),
                db=db,
                current_user=user,
                tenant_id=tenant_id,
            )
    assert exc.value.status_code == 404


@pytest.mark.asyncio
async def test_deactivate_warehouse_conflict_on_active_shipments():
    tenant_id = uuid4()
    db = AsyncMock()
    user = MagicMock()

    with patch("app.api.warehouses.WarehouseService") as MockSvc:
        MockSvc.return_value.deactivate_warehouse = AsyncMock(
            side_effect=WarehouseHasActiveShipmentsError(3)
        )
        with pytest.raises(HTTPException) as exc:
            await deactivate_warehouse(
                warehouse_id=uuid4(),
                http_request=_mock_http_request(),
                db=db,
                current_user=user,
                tenant_id=tenant_id,
            )
    assert exc.value.status_code == 409


@pytest.mark.asyncio
async def test_create_shipment_rejects_wrong_tenant_warehouse():
    tenant_id = uuid4()
    customer_id = uuid4()
    db = AsyncMock()
    user = MagicMock()
    user.role = UserRole.ORG_ADMIN

    cust = MagicMock()
    cust.tenant_id = tenant_id
    cust.role = UserRole.CUSTOMER
    db.get = AsyncMock(return_value=cust)

    wh_id = uuid4()
    request = ShipmentCreate(
        tracking_number="TRK-1",
        customer_id=customer_id,
        warehouse_id=wh_id,
        origin=LocationSchema(lat=1.0, lng=2.0, address="A"),
        destination=LocationSchema(lat=3.0, lng=4.0, address="B"),
        estimated_delivery=datetime.now(timezone.utc),
        weight_kg=1.0,
        description="Test",
        base_price=10.0,
        total_price=12.0,
    )

    with patch("app.api.shipments.WarehouseService") as MockWh:
        MockWh.return_value.get_active_warehouse = AsyncMock(return_value=None)
        with pytest.raises(HTTPException) as exc:
            await create_shipment(
                request=request,
                http_request=_mock_http_request(),
                db=db,
                current_user=user,
                tenant_id=tenant_id,
            )
    assert exc.value.status_code == 400


@pytest.mark.asyncio
async def test_create_shipment_with_valid_warehouse_passes_id():
    tenant_id = uuid4()
    customer_id = uuid4()
    wh_id = uuid4()
    db = AsyncMock()
    user = MagicMock()
    user.role = UserRole.ORG_ADMIN
    user.id = uuid4()

    cust = MagicMock()
    cust.tenant_id = tenant_id
    cust.role = UserRole.CUSTOMER
    db.get = AsyncMock(return_value=cust)

    wh = MagicMock()
    wh.id = wh_id
    wh.name = "North Hub"

    shipment = MagicMock()
    shipment.warehouse_name = None
    shipment.warehouse = wh
    shipment.warehouse_id = wh_id
    shipment.tracking_number = "TRK-1"
    shipment.origin = {"lat": 1, "lng": 2, "address": "A"}
    shipment.destination = {"lat": 3, "lng": 4, "address": "B"}
    shipment.estimated_delivery = datetime.now(timezone.utc)
    shipment.weight_kg = 1.0
    shipment.package_type = "box"
    shipment.description = "Test"
    shipment.base_price = 10.0
    shipment.total_price = 12.0
    shipment.notes = None
    shipment.is_urgent = False
    shipment.id = uuid4()
    shipment.tenant_id = tenant_id
    shipment.status = "created"
    shipment.customer_id = customer_id
    shipment.driver_id = None
    shipment.notification_email = None
    shipment.notification_phone_e164 = None
    shipment.mobile_notify_preference = None
    shipment.notify_on_location_updates = True
    shipment.current_location = None
    shipment.actual_delivery = None
    shipment.pickup_time = None
    shipment.ai_risk_score = 0.1
    shipment.ai_delay_probability = 0.1
    shipment.ai_risk_factors = None
    shipment.created_at = datetime.now(timezone.utc)
    shipment.updated_at = datetime.now(timezone.utc)

    request = ShipmentCreate(
        tracking_number="TRK-1",
        customer_id=customer_id,
        warehouse_id=wh_id,
        origin=LocationSchema(lat=1.0, lng=2.0, address="A"),
        destination=LocationSchema(lat=3.0, lng=4.0, address="B"),
        estimated_delivery=datetime.now(timezone.utc),
        weight_kg=1.0,
        description="Test",
        base_price=10.0,
        total_price=12.0,
    )

    with patch("app.api.shipments.WarehouseService") as MockWh, patch(
        "app.api.shipments.ShipmentService"
    ) as MockShip, patch(
        "app.api.shipments.notify_shipment_created_contacts", new_callable=AsyncMock
    ):
        MockWh.return_value.get_active_warehouse = AsyncMock(return_value=wh)
        MockShip.return_value.create_shipment = AsyncMock(return_value=shipment)
        MockShip.return_value.get_shipment = AsyncMock(return_value=shipment)
        result = await create_shipment(
            request=request,
            http_request=_mock_http_request(),
            db=db,
            current_user=user,
            tenant_id=tenant_id,
        )

    MockShip.return_value.create_shipment.assert_awaited_once()
    assert MockShip.return_value.create_shipment.await_args.kwargs["warehouse_id"] == wh_id
    assert result.warehouse_id == wh_id
    assert result.warehouse_name == "North Hub"
