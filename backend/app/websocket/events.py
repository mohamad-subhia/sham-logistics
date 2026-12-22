"""WebSocket event creation helpers for real-time updates."""

from datetime import datetime, timezone
from typing import Optional, List, Dict, Any
from app.models.shipment import ShipmentStatus


def create_location_update_event(
    shipment_id: str,
    lat: float,
    lng: float,
    status: ShipmentStatus,
    speed: Optional[float] = None,
    heading: Optional[float] = None,
    tenant_id: Optional[str] = None,
) -> dict:
    """
    Create a shipment location update event.

    Args:
        shipment_id: Shipment ID
        lat: Latitude
        lng: Longitude
        status: Current shipment status
        speed: Optional speed in km/h
        heading: Optional heading in degrees (0-360)

    Returns:
        Event dict ready to send via WebSocket
    """
    pl: Dict[str, Any] = {
            "shipment_id": shipment_id,
            "location": {
                "lat": lat,
                "lng": lng,
            },
            "status": status.value if isinstance(status, ShipmentStatus) else status,
            "speed": speed,
            "heading": heading,
        }
    if tenant_id:
        pl["tenant_id"] = tenant_id
    return {
        "type": "shipment_location_update",
        "payload": pl,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


def create_status_update_event(
    shipment_id: str,
    old_status: ShipmentStatus,
    new_status: ShipmentStatus,
    location: Optional[Dict[str, float]] = None,
    tenant_id: Optional[str] = None,
) -> dict:
    """
    Create a shipment status change event.

    Args:
        shipment_id: Shipment ID
        old_status: Previous status
        new_status: New status
        location: Optional location info

    Returns:
        Event dict ready to send via WebSocket
    """
    pl: Dict[str, Any] = {
            "shipment_id": shipment_id,
            "old_status": (
                old_status.value
                if isinstance(old_status, ShipmentStatus)
                else old_status
            ),
            "new_status": (
                new_status.value
                if isinstance(new_status, ShipmentStatus)
                else new_status
            ),
            "location": location,
        }
    if tenant_id:
        pl["tenant_id"] = tenant_id
    return {
        "type": "shipment_status_update",
        "payload": pl,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }



def create_ai_risk_event(
    shipment_id: str,
    risk_level: str,
    delay_probability: float,
    factors: Optional[List[Dict[str, Any]]] = None,
    tenant_id: Optional[str] = None,
) -> dict:
    """
    Create an AI risk assessment update event.

    Args:
        shipment_id: Shipment ID
        risk_level: Risk level ("low", "medium", "high")
        delay_probability: Probability of delay (0-1)
        factors: Optional list of risk factors

    Returns:
        Event dict ready to send via WebSocket
    """
    pl: Dict[str, Any] = {
            "shipment_id": shipment_id,
            "risk_level": risk_level,
            "delay_probability": delay_probability,
            "factors": factors or [],
        }
    if tenant_id:
        pl["tenant_id"] = tenant_id
    return {
        "type": "ai_risk_update",
        "payload": pl,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


def create_system_health_event(
    active_shipments: int,
    active_drivers: int,
    avg_delivery_time_hours: float,
    on_time_delivery_rate: float,
    total_connections: int = 0,
) -> dict:
    """
    Create a system health status event.

    Args:
        active_shipments: Number of active shipments
        active_drivers: Number of active drivers
        avg_delivery_time_hours: Average delivery time
        on_time_delivery_rate: On-time delivery percentage (0-1)
        total_connections: Total WebSocket connections

    Returns:
        Event dict ready to send via WebSocket
    """
    return {
        "type": "system_health",
        "payload": {
            "active_shipments": active_shipments,
            "active_drivers": active_drivers,
            "avg_delivery_time_hours": avg_delivery_time_hours,
            "on_time_delivery_rate": on_time_delivery_rate,
            "total_connections": total_connections,
            "system_status": "healthy" if active_shipments > 0 else "idle",
        },
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


def create_tenant_broadcast_event(
    tenant_id: str,
    message_type: str,
    message: str,
    severity: str = "info",
) -> dict:
    """
    Create a tenant-wide broadcast event.

    Args:
        tenant_id: Tenant ID
        message_type: Type of message
        message: Message text
        severity: Severity level ("info", "warning", "error")

    Returns:
        Event dict ready to send via WebSocket
    """
    return {
        "type": "tenant_broadcast",
        "payload": {
            "tenant_id": tenant_id,
            "message_type": message_type,
            "message": message,
            "severity": severity,
        },
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


def create_driver_availability_event(
    driver_id: str,
    tenant_id: str,
    is_available: bool,
    current_location: Optional[Dict[str, float]] = None,
    active_shipments: int = 0,
) -> dict:
    """
    Create a driver availability change event.

    Args:
        driver_id: Driver ID
        tenant_id: Tenant ID
        is_available: Whether driver is available
        current_location: Driver's current location
        active_shipments: Number of active shipments

    Returns:
        Event dict ready to send via WebSocket
    """
    return {
        "type": "driver_availability_update",
        "payload": {
            "driver_id": driver_id,
            "tenant_id": tenant_id,
            "is_available": is_available,
            "current_location": current_location,
            "active_shipments": active_shipments,
        },
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


def create_dispatch_assignment_event(
    shipment_id: str,
    driver_id: str,
    tenant_id: str,
    action: str = "assign",
    old_driver_id: Optional[str] = None,
) -> dict:
    pl: Dict[str, Any] = {
        "shipment_id": shipment_id,
        "driver_id": driver_id,
        "tenant_id": tenant_id,
        "action": action,
    }
    if old_driver_id:
        pl["old_driver_id"] = old_driver_id
    return {
        "type": "dispatch_assignment_change",
        "payload": pl,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


def create_dispatch_escalation_event(
    escalation_id: str,
    shipment_id: str,
    tenant_id: str,
    action: str,
    priority: str,
    status: str,
) -> dict:
    return {
        "type": "dispatch_escalation",
        "payload": {
            "escalation_id": escalation_id,
            "shipment_id": shipment_id,
            "tenant_id": tenant_id,
            "action": action,
            "priority": priority,
            "status": status,
        },
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


def create_dispatch_queue_update_event(
    tenant_id: str,
    queue_size: int,
    preview: Optional[List[Dict[str, Any]]] = None,
) -> dict:
    return {
        "type": "dispatch_queue_update",
        "payload": {
            "tenant_id": tenant_id,
            "queue_size": queue_size,
            "preview": preview or [],
        },
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


def create_route_conflict_event(
    tenant_id: str,
    conflict: Dict[str, Any],
) -> dict:
    return {
        "type": "route_conflict",
        "payload": {
            "tenant_id": tenant_id,
            **conflict,
        },
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


def create_sales_crm_event(
    event_type: str,
    tenant_id: str,
    payload: dict,
) -> dict:
    return {
        "type": event_type,
        "payload": {"tenant_id": tenant_id, **payload},
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


def create_route_optimization_event(
    tenant_id: str,
    optimization_type: str,
    affected_shipments: int,
    estimated_savings: Dict[str, Any],
) -> dict:
    """
    Create a route optimization event.

    Args:
        tenant_id: Tenant ID
        optimization_type: Type of optimization applied
        affected_shipments: Number of shipments affected
        estimated_savings: Savings data (time, distance, cost)

    Returns:
        Event dict ready to send via WebSocket
    """
    return {
        "type": "route_optimization",
        "payload": {
            "tenant_id": tenant_id,
            "optimization_type": optimization_type,
            "affected_shipments": affected_shipments,
            "estimated_savings": estimated_savings,
        },
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
