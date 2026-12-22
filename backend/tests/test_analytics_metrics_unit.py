"""Dashboard KPI math: on-time rate bounds and overview aggregates."""

from datetime import datetime, timezone, timedelta
from uuid import uuid4

from app.models.shipment import Shipment, ShipmentStatus
from app.services.analytics_metrics import (
    clamp_percent,
    compute_on_time_delivery_rate_percent,
    compute_overview_metrics,
    is_on_time_delivery,
)


def _shipment(
    *,
    status=ShipmentStatus.DELIVERED,
    estimated=None,
    actual=None,
    ai_risk=0.2,
):
    now = datetime.now(timezone.utc)
    return Shipment(
        tenant_id=uuid4(),
        tracking_number=f"T-{uuid4().hex[:8]}",
        status=status,
        origin={"lat": 0, "lng": 0, "address": "a"},
        destination={"lat": 1, "lng": 1, "address": "b"},
        estimated_delivery=estimated or now + timedelta(days=1),
        actual_delivery=actual,
        weight_kg=1.0,
        description="x",
        package_type="box",
        base_price=0.0,
        total_price=0.0,
        ai_risk_score=ai_risk,
        ai_delay_probability=0.1,
    )


def test_on_time_rate_zero_when_no_delivered():
    shipments = [
        _shipment(status=ShipmentStatus.IN_TRANSIT),
        _shipment(status=ShipmentStatus.CREATED, estimated=datetime.now(timezone.utc)),
    ]
    assert compute_on_time_delivery_rate_percent(shipments) == 0.0


def test_on_time_rate_never_exceeds_100():
    now = datetime.now(timezone.utc)
    shipments = [
        _shipment(status=ShipmentStatus.DELIVERED, estimated=now + timedelta(hours=2), actual=now),
        _shipment(status=ShipmentStatus.DELIVERED, estimated=now + timedelta(hours=2), actual=now),
    ]
    rate = compute_on_time_delivery_rate_percent(shipments)
    assert rate == 100.0
    assert rate <= 100.0


def test_on_time_rate_uses_delivered_denominator_not_total():
    now = datetime.now(timezone.utc)
    on_time = _shipment(
        status=ShipmentStatus.DELIVERED,
        estimated=now + timedelta(hours=5),
        actual=now,
    )
    late = _shipment(
        status=ShipmentStatus.DELIVERED,
        estimated=now - timedelta(hours=1),
        actual=now,
    )
    in_transit = _shipment(status=ShipmentStatus.IN_TRANSIT)
    rate = compute_on_time_delivery_rate_percent([on_time, late, in_transit])
    assert rate == 50.0


def test_is_on_time_requires_delivery_timestamps():
    now = datetime.now(timezone.utc)
    missing_actual = _shipment(
        status=ShipmentStatus.DELIVERED,
        estimated=now + timedelta(hours=1),
        actual=None,
    )
    assert is_on_time_delivery(missing_actual) is False


def test_clamp_percent_bounds():
    assert clamp_percent(-5) == 0.0
    assert clamp_percent(1852) == 100.0
    assert clamp_percent(36.7) == 36.7


def test_overview_metrics_sane_counts():
    now = datetime.now(timezone.utc)
    rows = [
        _shipment(status=ShipmentStatus.IN_TRANSIT),
        _shipment(status=ShipmentStatus.DELAYED),
        _shipment(
            status=ShipmentStatus.DELIVERED,
            estimated=now + timedelta(hours=2),
            actual=now,
        ),
    ]
    m = compute_overview_metrics(rows)
    assert m["total_shipments"] == 3
    assert m["in_transit_shipments"] == 1
    assert m["delayed_shipments"] == 1
    assert m["delivered_shipments"] == 1
    assert m["on_time_delivery_rate"] <= 100.0
    assert m["average_ai_risk_score"] <= 1.0
