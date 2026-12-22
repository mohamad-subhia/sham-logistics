"""WebSocket and Redis realtime event routing tests (Phase 14)."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest

from app.websocket.events import (
    create_dispatch_assignment_event,
    create_dispatch_escalation_event,
    create_dispatch_queue_update_event,
    create_driver_availability_event,
    create_route_conflict_event,
)
from app.websocket.manager import ConnectionManager


def test_dispatch_assignment_event_shape():
    event = create_dispatch_assignment_event("s1", "d1", "t1", action="reassign", old_driver_id="d0")
    assert event["type"] == "dispatch_assignment_change"
    assert event["payload"]["shipment_id"] == "s1"
    assert event["payload"]["old_driver_id"] == "d0"


def test_dispatch_escalation_event_shape():
    event = create_dispatch_escalation_event("e1", "s1", "t1", "created", "high", "open")
    assert event["type"] == "dispatch_escalation"
    assert event["payload"]["priority"] == "high"


def test_dispatch_queue_update_event_shape():
    event = create_dispatch_queue_update_event("t1", 3, preview=[{"id": "s1"}])
    assert event["type"] == "dispatch_queue_update"
    assert event["payload"]["queue_size"] == 3


def test_route_conflict_event_shape():
    event = create_route_conflict_event(
        "t1",
        {"driver_id": "d1", "conflict_type": "overload", "severity": "high"},
    )
    assert event["type"] == "route_conflict"
    assert event["payload"]["driver_id"] == "d1"


def test_driver_availability_event_shape():
    event = create_driver_availability_event("d1", "t1", False, active_shipments=4)
    assert event["type"] == "driver_availability_update"
    assert event["payload"]["is_available"] is False


@pytest.mark.asyncio
async def test_handle_redis_event_broadcasts_dispatch_events():
    mgr = ConnectionManager()
    mgr.broadcast_to_tenant = AsyncMock(return_value=1)

    await mgr._handle_redis_event(
        create_dispatch_assignment_event("s1", "d1", "tenant-1")
    )
    mgr.broadcast_to_tenant.assert_awaited_once()
    assert mgr.broadcast_to_tenant.await_args.args[0] == "tenant-1"


@pytest.mark.asyncio
async def test_handle_redis_event_broadcasts_driver_availability():
    mgr = ConnectionManager()
    mgr.broadcast_to_tenant = AsyncMock(return_value=1)

    event = create_driver_availability_event("d1", "tenant-2", True, active_shipments=1)
    await mgr._handle_redis_event(event)
    mgr.broadcast_to_tenant.assert_awaited_once()
    tenant_id, payload = mgr.broadcast_to_tenant.await_args.args
    assert tenant_id == "tenant-2"
    assert payload["type"] == "driver_availability_update"
    assert payload["payload"]["driver_id"] == "d1"
    assert "timestamp" in payload


@pytest.mark.asyncio
async def test_publish_event_calls_redis_publish(monkeypatch):
    mgr = ConnectionManager()
    redis = AsyncMock()
    redis.publish = AsyncMock()
    monkeypatch.setattr(
        "app.websocket.manager.RedisManager.get_instance",
        AsyncMock(return_value=redis),
    )

    event = create_dispatch_queue_update_event("t1", 2)
    await mgr.publish_event("logistics_events", event)

    redis.publish.assert_awaited_once()
    channel, payload = redis.publish.await_args.args
    assert channel == "logistics_events"
    assert "dispatch_queue_update" in payload


@pytest.mark.asyncio
async def test_send_to_shipment_subscribers_respects_tenant():
    mgr = ConnectionManager()
    ws_match = AsyncMock()
    ws_other = AsyncMock()
    mgr.shipment_subscriptions = {"s1": {ws_match, ws_other}}
    mgr.connection_metadata = {
        ws_match: {"tenant_id": "t1"},
        ws_other: {"tenant_id": "t2"},
    }

    sent = await mgr.send_to_shipment_subscribers(
        "s1",
        {"type": "shipment_status_update", "payload": {"shipment_id": "s1"}},
        tenant_id="t1",
    )

    assert sent == 1
    ws_match.send_json.assert_awaited_once()
    ws_other.send_json.assert_not_awaited()
