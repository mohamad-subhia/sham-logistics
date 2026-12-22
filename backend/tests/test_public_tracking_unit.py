"""Public tracking API: safe response shape and 404 handling (no DB)."""

from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest
from fastapi import HTTPException

from app.api.public import public_get_shipment
from app.models.shipment import Shipment, ShipmentStatus
from app.schemas.public_tracking import (
    PublicDeliveryInsight,
    PublicTrackingEventItem,
    PublicTrackingHistoryResponse,
)


def test_public_delivery_insight_excludes_sensitive_fields():
    fields = set(PublicDeliveryInsight.model_fields.keys())
    assert "provider" not in fields
    assert "cost_usd" not in fields
    assert "shipment_id" not in fields
    assert "tenant_id" not in fields


def test_public_tracking_event_schema_excludes_internal_ids():
    """Public history rows must not expose shipment_id, tenant_id, or user_id."""
    fields = set(PublicTrackingEventItem.model_fields.keys())
    assert "shipment_id" not in fields
    assert "tenant_id" not in fields
    assert "user_id" not in fields
    assert "driver_id" not in fields
    assert "customer_id" not in fields
    assert "id" not in fields
    assert "sequence" in fields


def test_public_tracking_history_response_is_safe_summary():
    item = PublicTrackingEventItem(
        sequence=1,
        status="in_transit",
        created_at=datetime.now(timezone.utc).isoformat(),
        latitude=33.5,
        longitude=36.3,
    )
    payload = PublicTrackingHistoryResponse(
        tracking_number="TRK-001",
        current_status="in_transit",
        events=[item],
        total_events=1,
    )
    dumped = payload.model_dump()
    assert dumped["total_events"] == 1
    assert dumped["tracking_number"] == "TRK-001"
    assert "tenant_id" not in dumped
    assert "user_id" not in dumped
    assert "id" not in dumped


@pytest.mark.asyncio
async def test_public_get_shipment_404_when_unknown_tracking():
    db = AsyncMock()
    svc = MagicMock()
    svc.get_shipment_by_tracking_number = AsyncMock(return_value=None)
    with patch("app.api.public.ShipmentService", return_value=svc):
        with pytest.raises(HTTPException) as exc:
            await public_get_shipment("UNKNOWN-TRACK", db=db)
        assert exc.value.status_code == 404
        assert exc.value.detail == "Shipment not found"


@pytest.mark.asyncio
async def test_public_get_shipment_returns_minimal_fields_only():
    tenant_id = uuid4()
    shipment_id = uuid4()
    db = AsyncMock()
    shipment = Shipment(
        tenant_id=tenant_id,
        tracking_number="TRK-001",
        status=ShipmentStatus.IN_TRANSIT,
        origin={"lat": 0, "lng": 0, "address": "A"},
        destination={"lat": 1, "lng": 1, "address": "B"},
        estimated_delivery=datetime.now(timezone.utc),
        weight_kg=1.0,
        description="pkg",
        package_type="box",
        base_price=0.0,
        total_price=0.0,
        customer_id=uuid4(),
        driver_id=uuid4(),
    )
    shipment.id = shipment_id

    svc = MagicMock()
    svc.get_shipment_by_tracking_number = AsyncMock(return_value=shipment)
    with patch("app.api.public.ShipmentService", return_value=svc):
        result = await public_get_shipment("TRK-001", db=db)

    dumped = result.model_dump()
    assert dumped["tracking_number"] == "TRK-001"
    assert dumped["status"] == "in_transit"
    assert "id" not in dumped
    assert "tenant_id" not in dumped
    assert "customer_id" not in dumped
    assert "driver_id" not in dumped
    assert "total_price" not in dumped
