import json
import asyncio
import logging
from typing import Dict, Set, Optional, List
from datetime import datetime, timezone
from fastapi import WebSocket, WebSocketDisconnect, Query, status
from app.core.redis import RedisManager
from app.core.security import verify_token
from sqlalchemy import select
from app.core.database import AsyncSessionLocal
from app.models.user import User
from uuid import UUID

logger = logging.getLogger(__name__)


class ConnectionManager:
    """
    Manages WebSocket connections with tenant and shipment-level subscriptions.
    Supports horizontal scaling via Redis Pub/Sub.
    """

    def __init__(self):
        self.active_connections: Dict[str, Set[WebSocket]] = {}
        self.shipment_subscriptions: Dict[str, Set[WebSocket]] = {}
        self.connection_metadata: Dict[WebSocket, Dict] = {}
        self._redis_listener_task = None
        self._pubsub_channel = "logistics_events"

    async def connect(
        self,
        websocket: WebSocket,
        tenant_id: str,
        user_id: str,
        shipment_ids: Optional[List[str]] = None,
    ) -> bool:
        """
        Accept and register a WebSocket connection.

        Args:
            websocket: WebSocket connection
            tenant_id: Tenant ID for isolation
            user_id: User ID who owns the connection
            shipment_ids: Optional list of shipment IDs to subscribe to

        Returns:
            True if connection accepted, False if rejected
        """
        try:
            await websocket.accept()

            if tenant_id not in self.active_connections:
                self.active_connections[tenant_id] = set()

            self.active_connections[tenant_id].add(websocket)

            self.connection_metadata[websocket] = {
                "tenant_id": tenant_id,
                "user_id": user_id,
                "shipment_ids": set(shipment_ids or []),
                "connected_at": datetime.now(timezone.utc).isoformat(),
            }

            if shipment_ids:
                for sid in shipment_ids:
                    if sid not in self.shipment_subscriptions:
                        self.shipment_subscriptions[sid] = set()
                    self.shipment_subscriptions[sid].add(websocket)

            await websocket.send_json(
                {
                    "type": "connection_established",
                    "payload": {
                        "tenant_id": tenant_id,
                        "user_id": user_id,
                        "subscribed_shipments": shipment_ids or [],
                    },
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                }
            )

            logger.info(
                f"WebSocket connected: tenant={tenant_id}, user={user_id}, "
                f"shipments={len(shipment_ids or [])}"
            )
            return True

        except Exception as e:
            logger.error(f"Error connecting WebSocket: {str(e)}")
            return False

    async def disconnect(self, websocket: WebSocket) -> None:
        """
        Remove a WebSocket connection and clean up subscriptions.

        Args:
            websocket: WebSocket connection to remove
        """
        metadata = self.connection_metadata.get(websocket)

        if metadata:
            tenant_id = metadata["tenant_id"]

            if tenant_id in self.active_connections:
                self.active_connections[tenant_id].discard(websocket)
                if not self.active_connections[tenant_id]:
                    del self.active_connections[tenant_id]

            for shipment_id in metadata["shipment_ids"]:
                if shipment_id in self.shipment_subscriptions:
                    self.shipment_subscriptions[shipment_id].discard(websocket)
                    if not self.shipment_subscriptions[shipment_id]:
                        del self.shipment_subscriptions[shipment_id]

            del self.connection_metadata[websocket]

            logger.info(
                f"WebSocket disconnected: tenant={tenant_id}, "
                f"user={metadata['user_id']}"
            )

    async def broadcast_to_tenant(self, tenant_id: str, message: dict) -> int:
        """
        Broadcast a message to all connections for a specific tenant.

        Args:
            tenant_id: Tenant ID to broadcast to
            message: Message dict to send

        Returns:
            Number of connections the message was sent to
        """
        message_str = json.dumps(message)
        connections = self.active_connections.get(tenant_id, set())
        sent_count = 0

        for connection in list(connections):
            try:
                await connection.send_json(message)
                sent_count += 1
            except Exception as e:
                logger.warning(
                    f"Error sending to connection in tenant {tenant_id}: {str(e)}"
                )
                await self.disconnect(connection)

        return sent_count

    async def send_to_shipment_subscribers(
        self,
        shipment_id: str,
        message: dict,
        tenant_id: Optional[str] = None,
    ) -> int:
        """
        Send a message to all subscribers of a specific shipment.

        Args:
            shipment_id: Shipment ID
            message: Message dict to send

        Returns:
            Number of connections the message was sent to
        """
        connections = self.shipment_subscriptions.get(shipment_id, set())
        sent_count = 0

        for connection in list(connections):
            try:
                if tenant_id:
                    meta = self.connection_metadata.get(connection) or {}
                    if meta.get("tenant_id") != tenant_id:
                        continue
                await connection.send_json(message)
                sent_count += 1
            except Exception as e:
                logger.warning(
                    f"Error sending to shipment {shipment_id} subscriber: {str(e)}"
                )
                await self.disconnect(connection)

        return sent_count

    async def publish_event(self, channel: str, message: dict) -> None:
        """
        Publish an event to Redis for cross-instance communication.

        Args:
            channel: Redis channel name
            message: Event message to publish
        """
        try:
            redis = await RedisManager.get_instance()
            message_str = json.dumps(message)
            await redis.publish(channel, message_str)
            logger.debug(f"Published event to Redis channel {channel}")
        except Exception as e:
            logger.error(f"Error publishing to Redis: {str(e)}")

    async def subscribe_to_shipment(
        self, websocket: WebSocket, shipment_id: str
    ) -> bool:
        """
        Subscribe an existing connection to a shipment.

        Args:
            websocket: WebSocket connection
            shipment_id: Shipment ID to subscribe to

        Returns:
            True if subscription successful
        """
        metadata = self.connection_metadata.get(websocket)
        if not metadata:
            return False

        if shipment_id not in self.shipment_subscriptions:
            self.shipment_subscriptions[shipment_id] = set()

        self.shipment_subscriptions[shipment_id].add(websocket)
        metadata["shipment_ids"].add(shipment_id)

        try:
            await websocket.send_json(
                {
                    "type": "subscribed_to_shipment",
                    "payload": {"shipment_id": shipment_id},
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                }
            )
            return True
        except Exception as e:
            logger.error(f"Error sending subscription confirmation: {str(e)}")
            return False

    async def unsubscribe_from_shipment(
        self, websocket: WebSocket, shipment_id: str
    ) -> bool:
        """
        Unsubscribe a connection from a shipment.

        Args:
            websocket: WebSocket connection
            shipment_id: Shipment ID to unsubscribe from

        Returns:
            True if unsubscription successful
        """
        metadata = self.connection_metadata.get(websocket)
        if not metadata:
            return False

        metadata["shipment_ids"].discard(shipment_id)

        if shipment_id in self.shipment_subscriptions:
            self.shipment_subscriptions[shipment_id].discard(websocket)
            if not self.shipment_subscriptions[shipment_id]:
                del self.shipment_subscriptions[shipment_id]

        try:
            await websocket.send_json(
                {
                    "type": "unsubscribed_from_shipment",
                    "payload": {"shipment_id": shipment_id},
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                }
            )
            return True
        except Exception as e:
            logger.error(f"Error sending unsubscription confirmation: {str(e)}")
            return False

    async def start_redis_listener(self) -> None:
        """
        Start listening to Redis Pub/Sub channel for events from other instances.
        Should be called on application startup.
        """
        try:
            redis = await RedisManager.get_instance()
            pubsub = redis.pubsub()
            await pubsub.subscribe(self._pubsub_channel)

            logger.info(f"Started Redis listener on channel: {self._pubsub_channel}")

            async for message in pubsub.listen():
                if message["type"] == "message":
                    try:
                        event_data = json.loads(message["data"])
                        await self._handle_redis_event(event_data)
                    except json.JSONDecodeError as e:
                        logger.error(f"Invalid JSON in Redis message: {str(e)}")
                    except Exception as e:
                        logger.error(f"Error handling Redis event: {str(e)}")

        except Exception as e:
            logger.error(f"Redis listener error: {str(e)}")
            await asyncio.sleep(5)
            asyncio.create_task(self.start_redis_listener())

    async def _handle_redis_event(self, event_data: dict) -> None:
        """
        Handle an event received from Redis Pub/Sub.

        Args:
            event_data: Event data from Redis
        """
        event_type = event_data.get("type")

        if event_type == "shipment_location_update":
            payload = event_data.get("payload") or {}
            shipment_id = payload.get("shipment_id")
            evt_tenant = payload.get("tenant_id")
            if shipment_id:
                await self.send_to_shipment_subscribers(
                    shipment_id, event_data, evt_tenant
                )

        elif event_type == "shipment_status_update":
            payload = event_data.get("payload") or {}
            shipment_id = payload.get("shipment_id")
            evt_tenant = payload.get("tenant_id")
            if shipment_id:
                await self.send_to_shipment_subscribers(
                    shipment_id, event_data, evt_tenant
                )

        elif event_type == "ai_risk_update":
            payload = event_data.get("payload") or {}
            shipment_id = payload.get("shipment_id")
            evt_tenant = payload.get("tenant_id")
            if shipment_id:
                await self.send_to_shipment_subscribers(
                    shipment_id, event_data, evt_tenant
                )

        elif event_type == "tenant_broadcast":
            tenant_id = event_data.get("payload", {}).get("tenant_id")
            if tenant_id:
                await self.broadcast_to_tenant(tenant_id, event_data)

        elif event_type in (
            "dispatch_assignment_change",
            "dispatch_escalation",
            "dispatch_queue_update",
            "route_conflict",
            "driver_availability_update",
            "route_optimization",
            "sales_inquiry_received",
            "sales_inquiry_responded",
            "sales_lead_created",
            "sales_lead_assigned",
            "sales_lead_status_changed",
            "sales_tenant_approved",
        ):
            tenant_id = (event_data.get("payload") or {}).get("tenant_id")
            if tenant_id:
                await self.broadcast_to_tenant(tenant_id, event_data)

    def get_connection_stats(self) -> dict:
        """
        Get statistics about current connections.

        Returns:
            Dict with connection statistics
        """
        total_connections = sum(
            len(conns) for conns in self.active_connections.values()
        )
        tenant_count = len(self.active_connections)
        shipment_count = len(self.shipment_subscriptions)

        return {
            "total_connections": total_connections,
            "total_tenants": tenant_count,
            "total_shipments_subscribed": shipment_count,
            "tenants": {
                tid: len(conns) for tid, conns in self.active_connections.items()
            },
        }


manager = ConnectionManager()


async def websocket_endpoint(
    websocket: WebSocket,
    token: str = Query(None),
    shipment_ids: str = Query(None),
) -> None:
    """
    FastAPI WebSocket endpoint for real-time logistics tracking.

    Args:
        websocket: WebSocket connection
        token: JWT authentication token
        shipment_ids: Comma-separated list of shipment IDs to subscribe to

    Connection Protocol:
        1. Client connects with JWT token
        2. Server validates token and extracts user/tenant info
        3. Client receives connection_established message
        4. Client can send messages:
           - {"action": "subscribe", "shipment_id": "..."}
           - {"action": "unsubscribe", "shipment_id": "..."}
           - {"action": "ping"} -> receives pong
        5. Server broadcasts events as they occur
        6. Connection closes on token expiration or explicit disconnect
    """
    if not token:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    payload = verify_token(token, token_type="access")
    if not payload:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    user_id = payload.get("sub")
    if not user_id:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    async with AsyncSessionLocal() as db:
        try:
            result = await db.execute(select(User).where(User.id == UUID(user_id)))
            user = result.scalar_one_or_none()

            if not user or not user.is_active:
                await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
                return

            if user.tenant_id is None:
                await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
                return

            tenant_id = str(user.tenant_id)
            parsed_shipment_ids = []
            if shipment_ids:
                parsed_shipment_ids = [s.strip() for s in shipment_ids.split(",")]

            connected = await manager.connect(
                websocket, tenant_id, user_id, parsed_shipment_ids
            )
            if not connected:
                await websocket.close(code=status.WS_1011_SERVER_ERROR)
                return

            try:
                while True:
                    data = await websocket.receive_json()
                    action = data.get("action")

                    if action == "subscribe":
                        shipment_id = data.get("shipment_id")
                        if shipment_id:
                            await manager.subscribe_to_shipment(
                                websocket, shipment_id
                            )

                    elif action == "unsubscribe":
                        shipment_id = data.get("shipment_id")
                        if shipment_id:
                            await manager.unsubscribe_from_shipment(
                                websocket, shipment_id
                            )

                    elif action == "ping":
                        await websocket.send_json({"type": "pong"})

                    else:
                        logger.warning(f"Unknown action: {action}")

            except WebSocketDisconnect:
                await manager.disconnect(websocket)
            except Exception as e:
                logger.error(f"WebSocket error: {str(e)}")
                await manager.disconnect(websocket)

        except Exception as e:
            logger.error(f"WebSocket authentication error: {str(e)}")
            try:
                await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
            except Exception:
                pass
