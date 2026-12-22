"""Pure dashboard KPI calculations (unit-testable, no DB)."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Iterable, Optional

from app.models.shipment import Shipment, ShipmentStatus

TERMINAL_STATUSES = frozenset({ShipmentStatus.DELIVERED, ShipmentStatus.CANCELLED})


def clamp_percent(value: float) -> float:
    """Clamp a percentage display value to [0, 100]."""
    try:
        n = float(value)
    except (TypeError, ValueError):
        return 0.0
    if n != n:  # NaN
        return 0.0
    return max(0.0, min(100.0, n))


def delivery_actual_at(shipment: Shipment) -> Optional[datetime]:
    return shipment.actual_delivery or shipment.delivered_at


def is_on_time_delivery(shipment: Shipment) -> bool:
    """True when a delivered shipment has proof it met estimated_delivery."""
    if shipment.status != ShipmentStatus.DELIVERED:
        return False
    actual = delivery_actual_at(shipment)
    if actual is None or shipment.estimated_delivery is None:
        return False
    return actual <= shipment.estimated_delivery


def compute_on_time_delivery_rate_percent(shipments: Iterable[Shipment]) -> float:
    """
    on_time_rate = (on_time_delivered / delivered_shipments) * 100
    Returns 0 when there are no delivered shipments.
    """
    delivered = [s for s in shipments if s.status == ShipmentStatus.DELIVERED]
    if not delivered:
        return 0.0
    on_time = sum(1 for s in delivered if is_on_time_delivery(s))
    return round(clamp_percent((on_time / len(delivered)) * 100.0), 2)


def compute_overview_metrics(shipments: list[Shipment]) -> dict[str, Any]:
    """Aggregate tenant or customer-scoped shipment list into dashboard overview fields."""
    if not shipments:
        return {
            "total_shipments": 0,
            "active_shipments": 0,
            "in_transit_shipments": 0,
            "delivered_shipments": 0,
            "delayed_shipments": 0,
            "on_time_delivery_rate": 0.0,
            "average_delivery_time_hours": 0.0,
            "average_ai_risk_score": 0.0,
            "average_delay_probability": 0.0,
            "status_breakdown": {},
        }

    total = len(shipments)
    delivered_count = sum(1 for s in shipments if s.status == ShipmentStatus.DELIVERED)
    delayed = sum(1 for s in shipments if s.status == ShipmentStatus.DELAYED)
    in_transit = sum(1 for s in shipments if s.status == ShipmentStatus.IN_TRANSIT)
    active = sum(1 for s in shipments if s.status not in TERMINAL_STATUSES)

    on_time_rate = compute_on_time_delivery_rate_percent(shipments)

    delivered_with_ts = [s for s in shipments if delivery_actual_at(s) is not None]
    avg_delivery_time = 0.0
    if delivered_with_ts:
        delivery_times = [
            (delivery_actual_at(s) - s.created_at).total_seconds() / 3600
            for s in delivered_with_ts
            if delivery_actual_at(s) is not None and s.created_at is not None
        ]
        if delivery_times:
            avg_delivery_time = sum(delivery_times) / len(delivery_times)

    status_breakdown: dict[str, int] = {}
    for shipment in shipments:
        key = shipment.status.value
        status_breakdown[key] = status_breakdown.get(key, 0) + 1

    avg_risk = sum(float(s.ai_risk_score or 0) for s in shipments) / total
    avg_delay_prob = sum(float(s.ai_delay_probability or 0) for s in shipments) / total

    return {
        "total_shipments": total,
        "active_shipments": active,
        "in_transit_shipments": in_transit,
        "delivered_shipments": delivered_count,
        "delayed_shipments": delayed,
        "on_time_delivery_rate": on_time_rate,
        "average_delivery_time_hours": round(avg_delivery_time, 2),
        "average_ai_risk_score": round(max(0.0, min(1.0, avg_risk)), 4),
        "average_delay_probability": round(max(0.0, min(1.0, avg_delay_prob)), 4),
        "status_breakdown": status_breakdown,
    }
