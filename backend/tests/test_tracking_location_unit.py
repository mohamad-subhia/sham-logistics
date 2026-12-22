"""Tracking location API wiring (GPS save vs customer notify)."""

from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest

from app.models.shipment import ShipmentStatus
from app.models.user import UserRole
from app.schemas.tracking import LocationSchema, TrackingEventCreate
from app.services.customer_location_notify import try_notify_customer_location_update


def test_tracking_module_reexports_notify_helper():
    """Regression: POST /tracking/location must bind the real notify helper (not NameError)."""
    import app.api.tracking as tracking_mod

    assert tracking_mod.try_notify_customer_location_update is try_notify_customer_location_update


@pytest.mark.asyncio
async def test_receive_location_update_survives_notify_side_effect_exception():
    """If notify raises outside its own guards, the route still returns after GPS save."""
    from app.api.tracking import receive_location_update

    tenant_id = uuid4()
    shipment_id = uuid4()
    driver_id = uuid4()

    mock_shipment = MagicMock()
    mock_shipment.driver_id = driver_id

    mock_user = MagicMock()
    mock_user.id = driver_id
    mock_user.role = UserRole.DRIVER

    req = TrackingEventCreate(
        shipment_id=shipment_id,
        status=ShipmentStatus.IN_TRANSIT,
        latitude=33.0,
        longitude=36.0,
        location=LocationSchema(lat=33.0, lng=36.0, address="here"),
        source="gps",
    )

    mock_event = MagicMock()
    mock_db = AsyncMock()

    with (
        patch("app.api.tracking.ShipmentService") as m_ss,
        patch("app.api.tracking.TrackingService") as m_ts,
        patch(
            "app.api.tracking.try_notify_customer_location_update",
            new_callable=AsyncMock,
            side_effect=RuntimeError("notify exploded"),
        ),
        patch("app.api.tracking.TrackingEventResponse") as m_resp,
    ):
        m_ss.return_value.get_shipment = AsyncMock(
            return_value=mock_shipment
        )
        m_ts.return_value.process_location_update = AsyncMock(
            return_value=mock_event
        )
        m_resp.model_validate.return_value = {"ok": True}

        out = await receive_location_update(
            request=req,
            db=mock_db,
            current_user=mock_user,
            tenant_id=tenant_id,
        )

    assert out == {"ok": True}
