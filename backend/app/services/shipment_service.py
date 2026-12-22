"""Shipment business logic service with complete lifecycle management."""

import logging
import secrets
from typing import List, Optional, Dict, Any
from uuid import UUID
from datetime import datetime, timezone, timedelta
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, func
from sqlalchemy.orm import selectinload
from app.models.shipment import Shipment, ShipmentStatus
from app.models.tracking import TrackingEvent
from app.models.shipment_status_history import ShipmentStatusHistory
from app.models.user import User, UserRole
from app.models.tenant import Tenant
from app.models.billing import Subscription
from app.ai.services.ai_intelligence_service import AIIntelligenceService
from app.ai.types import IntelligenceInput
from app.ai.services.external_signals import ExternalSignalsService
from app.websocket.manager import manager as ws_manager
from app.websocket.events import (
    create_status_update_event,
    create_ai_risk_event,
    create_dispatch_assignment_event,
    create_driver_availability_event,
)
from app.audit.events import AuditEvent, ShipmentAuditEvent
from app.services.audit_logger_service import AuditLoggerService
from app.services.audit_service import AuditContext

logger = logging.getLogger(__name__)

VALID_STATUS_TRANSITIONS = {
    ShipmentStatus.CREATED: [
        ShipmentStatus.ASSIGNED,
        ShipmentStatus.PICKED_UP,
        ShipmentStatus.DELAYED,
        ShipmentStatus.CANCELLED,
    ],
    ShipmentStatus.ASSIGNED: [
        ShipmentStatus.PICKED_UP,
        ShipmentStatus.CANCELLED,
    ],
    ShipmentStatus.PICKED_UP: [
        ShipmentStatus.IN_TRANSIT,
        ShipmentStatus.DELAYED,
        ShipmentStatus.CANCELLED,
    ],
    ShipmentStatus.IN_TRANSIT: [
        ShipmentStatus.DELIVERED,
        ShipmentStatus.DELAYED,
    ],
    ShipmentStatus.DELIVERED: [],
    ShipmentStatus.DELAYED: [
        ShipmentStatus.IN_TRANSIT,
        ShipmentStatus.DELIVERED,
        ShipmentStatus.CANCELLED,
    ],
    ShipmentStatus.CANCELLED: [],
}

# Drivers may only advance along this subgraph (no cancel; CREATED handled by ops).
DRIVER_STATUS_TRANSITIONS = {
    ShipmentStatus.ASSIGNED: [ShipmentStatus.PICKED_UP],
    ShipmentStatus.PICKED_UP: [
        ShipmentStatus.IN_TRANSIT,
        ShipmentStatus.DELAYED,
    ],
    ShipmentStatus.IN_TRANSIT: [
        ShipmentStatus.DELIVERED,
        ShipmentStatus.DELAYED,
    ],
    ShipmentStatus.DELAYED: [
        ShipmentStatus.IN_TRANSIT,
        ShipmentStatus.DELIVERED,
    ],
}


class ShipmentService:
    """Service for complete shipment lifecycle management."""

    def __init__(self, db: AsyncSession):
        self.db = db
        self._signals = ExternalSignalsService()

    def _generate_tracking_number(self) -> str:
        """Generate a unique tracking number."""
        timestamp = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
        random_suffix = secrets.token_hex(4).upper()
        return f"SHIP-{timestamp}-{random_suffix}"

    def _calculate_distance_haversine(
        self, lat1: float, lon1: float, lat2: float, lon2: float
    ) -> float:
        """Calculate distance between two coordinates."""
        from math import radians, sin, cos, sqrt, atan2

        R = 6371
        lat1_rad = radians(lat1)
        lat2_rad = radians(lat2)
        delta_lat = radians(lat2 - lat1)
        delta_lon = radians(lon2 - lon1)

        a = (
            sin(delta_lat / 2) ** 2
            + cos(lat1_rad) * cos(lat2_rad) * sin(delta_lon / 2) ** 2
        )
        c = 2 * atan2(sqrt(a), sqrt(1 - a))

        return R * c

    async def create_shipment(
        self,
        tenant_id: UUID,
        customer_id: UUID,
        origin: Dict[str, Any],
        destination: Dict[str, Any],
        estimated_delivery: datetime,
        weight_kg: float,
        package_type: str,
        description: str,
        base_price: float,
        total_price: float,
        currency: str = "USD",
        notes: Optional[str] = None,
        is_urgent: bool = False,
        driver_id: Optional[UUID] = None,
        warehouse_id: Optional[UUID] = None,
        created_by: Optional[UUID] = None,
        notification_email: Optional[str] = None,
        notification_phone_e164: Optional[str] = None,
        mobile_notify_preference: Optional[str] = None,
        notify_on_location_updates: bool = True,
        audit_ctx: Optional[AuditContext] = None,
        actor_role: Optional[str] = None,
    ) -> Optional[Shipment]:
        """
        Create a new shipment with automatic AI risk assessment.

        Args:
            tenant_id: Tenant ID
            customer_id: Customer user ID
            origin: Origin location dict {lat, lng, address, city, country}
            destination: Destination location dict
            estimated_delivery: Expected delivery datetime
            weight_kg: Shipment weight
            package_type: Type of package
            description: Package description
            base_price: Base price
            total_price: Total price with fees
            currency: Currency code
            notes: Optional notes
            is_urgent: Whether shipment is urgent
            driver_id: Optional driver assignment — must be a DRIVER in the same
                tenant; when set, initial status is ASSIGNED (otherwise CREATED).

        Returns:
            Created Shipment object or None if error
        """
        try:
            tracking_number = self._generate_tracking_number()

            tenant_row = await self.db.get(Tenant, tenant_id)
            use_ai = bool(tenant_row and tenant_row.ai_enabled)

            distance_km = self._calculate_distance_haversine(
                origin["lat"],
                origin["lng"],
                destination["lat"],
                destination["lng"],
            )

            intelligence_input = None
            if use_ai:
                now_hour = datetime.now(timezone.utc).hour
                origin_ctx = {**origin, "tenant_id": str(tenant_id)}
                destination_ctx = {**destination, "tenant_id": str(tenant_id)}
                traffic_level = await self._signals.traffic_level(origin_ctx, destination_ctx)
                weather_score = await self._signals.weather_score(
                    origin["lat"], origin["lng"], tenant_id=str(tenant_id)
                )
                border_congestion = await self._signals.border_congestion(origin_ctx, destination_ctx)
                geopolitical_risk = await self._signals.geopolitical_risk(
                    destination["lat"], destination["lng"]
                )
                theft_risk = await self._signals.theft_risk(
                    destination["lat"], destination["lng"]
                )
                intelligence_input = IntelligenceInput(
                    tenant_id=str(tenant_id),
                    shipment_id="00000000-0000-0000-0000-000000000000",
                    distance_km=distance_km,
                    traffic_level=traffic_level,
                    weather_score=weather_score,
                    warehouse_load=0.5,
                    border_congestion=border_congestion,
                    geopolitical_risk=geopolitical_risk,
                    theft_risk=theft_risk,
                    context={
                        "time_of_day": now_hour,
                        "origin": origin,
                        "destination": destination,
                        "shipment_priority": 1.0 if is_urgent else 0.3,
                        "shipment_type_risk": 0.7 if package_type.lower() in {"fragile", "hazmat"} else 0.25,
                        "border_crossing_risk": 0.35
                        if str(origin.get("country", "")).upper()
                        != str(destination.get("country", "")).upper()
                        else 0.1,
                        "night_driving_risk": 0.55 if now_hour >= 20 or now_hour <= 5 else 0.15,
                        "customer_sla_risk": 0.7 if is_urgent else 0.25,
                    },
                )
                intelligence = await AIIntelligenceService(self.db).analyze_only(
                    intelligence_input
                )
                prediction = {
                    "risk_level": "high"
                    if intelligence.risk_score >= 0.66
                    else ("medium" if intelligence.risk_score >= 0.33 else "low"),
                    "delay_probability": intelligence.delay_probability,
                    "factors": intelligence.factors,
                }
            else:
                prediction = {
                    "risk_level": "low",
                    "delay_probability": 0.0,
                    "factors": [],
                }

            now = datetime.now(timezone.utc)

            validated_driver_id: Optional[UUID] = None
            initial_status = ShipmentStatus.CREATED

            if driver_id is not None:
                driver_result = await self.db.execute(
                    select(User).where(
                        and_(User.id == driver_id, User.tenant_id == tenant_id)
                    )
                )
                driver_row = driver_result.scalar_one_or_none()
                if not driver_row or driver_row.role != UserRole.DRIVER:
                    logger.warning(
                        "Invalid driver_id for shipment create: %s", driver_id
                    )
                    return None
                validated_driver_id = driver_id
                initial_status = ShipmentStatus.ASSIGNED

            validated_warehouse_id: Optional[UUID] = None
            if warehouse_id is not None:
                from app.models.warehouse import Warehouse

                wh_result = await self.db.execute(
                    select(Warehouse).where(
                        and_(
                            Warehouse.id == warehouse_id,
                            Warehouse.tenant_id == tenant_id,
                            Warehouse.is_active.is_(True),
                            Warehouse.deleted_at.is_(None),
                        )
                    )
                )
                if wh_result.scalar_one_or_none() is None:
                    logger.warning(
                        "Invalid warehouse_id for shipment create: %s", warehouse_id
                    )
                    return None
                validated_warehouse_id = warehouse_id

            shipment = Shipment(
                tenant_id=tenant_id,
                warehouse_id=validated_warehouse_id,
                tracking_number=tracking_number,
                status=initial_status,
                origin=origin,
                destination=destination,
                current_location=origin,
                origin_address=origin.get("address"),
                destination_address=destination.get("address"),
                origin_latitude=origin.get("lat"),
                origin_longitude=origin.get("lng"),
                destination_latitude=destination.get("lat"),
                destination_longitude=destination.get("lng"),
                current_latitude=origin.get("lat"),
                current_longitude=origin.get("lng"),
                customer_id=customer_id,
                driver_id=validated_driver_id,
                created_by=created_by,
                estimated_delivery=estimated_delivery,
                expected_delivery_at=estimated_delivery,
                weight_kg=weight_kg,
                package_type=package_type,
                description=description,
                base_price=base_price,
                total_price=total_price,
                currency=currency,
                notes=notes,
                is_urgent=is_urgent,
                ai_risk_score=self._score_to_risk_score(prediction["risk_level"]),
                ai_delay_probability=prediction["delay_probability"],
                ai_risk_factors=prediction.get("factors"),
                notification_email=notification_email,
                notification_phone_e164=notification_phone_e164,
                mobile_notify_preference=mobile_notify_preference,
                notify_on_location_updates=notify_on_location_updates,
            )

            self.db.add(shipment)
            await self.db.flush()
            if use_ai and intelligence_input:
                intelligence_input.shipment_id = str(shipment.id)
                await AIIntelligenceService(self.db).analyze_and_persist(intelligence_input)

            sub_r = await self.db.execute(
                select(Subscription).where(Subscription.tenant_id == tenant_id)
            )
            sub = sub_r.scalar_one_or_none()
            if sub:
                sub.shipment_usage = (sub.shipment_usage or 0) + 1
                sub.shipments_used = (sub.shipments_used or 0) + 1

            hist_reason = (
                "created"
                if initial_status == ShipmentStatus.CREATED
                else "created_with_driver"
            )
            hist_meta = (
                {"driver_id": str(validated_driver_id)}
                if validated_driver_id
                else None
            )
            hist = ShipmentStatusHistory(
                tenant_id=tenant_id,
                shipment_id=shipment.id,
                old_status=None,
                new_status=initial_status,
                reason=hist_reason,
                changed_by=created_by,
                changed_at=now,
                event_metadata=hist_meta,
            )
            self.db.add(hist)

            audit = AuditLoggerService(self.db)
            await audit.log_shipment_event(
                AuditEvent.SHIPMENT_CREATED,
                shipment_id=shipment.id,
                tenant_id=tenant_id,
                new_values={
                    "tracking_number": tracking_number,
                    "status": initial_status.value,
                    "customer_id": str(customer_id),
                    "warehouse_id": str(warehouse_id) if warehouse_id else None,
                },
                audit_ctx=audit_ctx,
                change_type=ShipmentAuditEvent.CREATE,
            )

            await self.db.commit()
            await self.db.refresh(shipment)

            logger.info(
                f"Created shipment {tracking_number} (id={shipment.id}) "
                f"with risk_level={prediction['risk_level']}"
            )

            return shipment

        except Exception as e:
            logger.error(f"Error creating shipment: {str(e)}")
            await self.db.rollback()
            return None

    async def get_shipment(
        self, shipment_id: UUID, tenant_id: UUID
    ) -> Optional[Shipment]:
        """
        Get shipment with tenant isolation.

        Args:
            shipment_id: Shipment ID
            tenant_id: Tenant ID for authorization

        Returns:
            Shipment object or None
        """
        try:
            result = await self.db.execute(
                select(Shipment)
                .options(selectinload(Shipment.warehouse))
                .where(
                    and_(
                        Shipment.id == shipment_id,
                        Shipment.tenant_id == tenant_id,
                    )
                )
            )
            return result.scalar_one_or_none()

        except Exception as e:
            logger.error(f"Error fetching shipment: {str(e)}")
            return None

    async def get_shipment_by_tracking_number(
        self, tracking_number: str
    ) -> Optional[Shipment]:
        """Lookup by public tracking number (unique across tenants)."""
        try:
            result = await self.db.execute(
                select(Shipment).where(Shipment.tracking_number == tracking_number)
            )
            return result.scalar_one_or_none()
        except Exception as e:
            logger.error("Error fetching shipment by tracking_number: %s", e)
            return None

    async def list_shipments(
        self,
        tenant_id: UUID,
        skip: int = 0,
        limit: int = 50,
        status_filter: Optional[ShipmentStatus] = None,
        is_urgent_filter: Optional[bool] = None,
        driver_id_filter: Optional[UUID] = None,
        actor_role: Optional[UserRole] = None,
        actor_user_id: Optional[UUID] = None,
    ) -> tuple[List[Shipment], int]:
        """
        List shipments with filtering and pagination.

        Args:
            tenant_id: Tenant ID
            skip: Pagination offset
            limit: Pagination limit
            status_filter: Filter by status
            is_urgent_filter: Filter by urgency
            driver_id_filter: Filter by driver

        Returns:
            Tuple of (shipments list, total count)
        """
        try:
            filters = [Shipment.tenant_id == tenant_id]
            if status_filter:
                filters.append(Shipment.status == status_filter)
            if is_urgent_filter is not None:
                filters.append(Shipment.is_urgent == is_urgent_filter)
            if driver_id_filter:
                filters.append(Shipment.driver_id == driver_id_filter)
            if actor_role == UserRole.DRIVER and actor_user_id:
                filters.append(Shipment.driver_id == actor_user_id)
            if actor_role == UserRole.CUSTOMER and actor_user_id:
                filters.append(Shipment.customer_id == actor_user_id)

            count_result = await self.db.execute(
                select(func.count()).select_from(Shipment).where(and_(*filters))
            )
            total = int(count_result.scalar_one())

            query = (
                select(Shipment)
                .options(selectinload(Shipment.warehouse))
                .where(and_(*filters))
                .order_by(Shipment.created_at.desc())
                .offset(skip)
                .limit(limit)
            )

            result = await self.db.execute(query)
            shipments = result.scalars().all()

            return list(shipments), total

        except Exception as e:
            logger.error(f"Error listing shipments: {str(e)}")
            return [], 0

    async def update_shipment_status(
        self,
        shipment_id: UUID,
        tenant_id: UUID,
        new_status: ShipmentStatus,
        location: Optional[Dict[str, Any]] = None,
        notes: Optional[str] = None,
        changed_by: Optional[UUID] = None,
        transition_allowlist: Optional[List[ShipmentStatus]] = None,
        audit_ctx: Optional[AuditContext] = None,
        actor_role: Optional[str] = None,
    ) -> Optional[Shipment]:
        """
        Update shipment status with state machine validation.

        Args:
            shipment_id: Shipment ID
            tenant_id: Tenant ID for authorization
            new_status: New status
            location: Optional new location
            notes: Optional status change notes

        Returns:
            Updated Shipment object or None
        """
        try:
            shipment = await self.get_shipment(shipment_id, tenant_id)
            if not shipment:
                logger.warning(
                    f"Shipment {shipment_id} not found or unauthorized"
                )
                return None

            allowed_next = (
                transition_allowlist
                if transition_allowlist is not None
                else VALID_STATUS_TRANSITIONS.get(shipment.status, [])
            )
            if new_status not in allowed_next:
                logger.warning(
                    f"Invalid status transition {shipment.status} -> {new_status}"
                )
                return None

            old_status = shipment.status
            shipment.status = new_status

            if location:
                shipment.current_location = location
                if "lat" in location and "lng" in location:
                    shipment.current_latitude = location.get("lat")
                    shipment.current_longitude = location.get("lng")

            if new_status == ShipmentStatus.DELIVERED:
                shipment.actual_delivery = datetime.now(timezone.utc)
                shipment.delivered_at = shipment.actual_delivery

            if new_status == ShipmentStatus.PICKED_UP and not shipment.pickup_time:
                shipment.pickup_time = datetime.now(timezone.utc)

            now = datetime.now(timezone.utc)
            ev_lat = location["lat"] if location else (shipment.current_location or {}).get("lat", 0)
            ev_lng = location["lng"] if location else (shipment.current_location or {}).get("lng", 0)

            tracking_event = TrackingEvent(
                shipment_id=shipment_id,
                tenant_id=tenant_id,
                status=new_status,
                location=location or shipment.current_location or {},
                latitude=ev_lat,
                longitude=ev_lng,
                event_type="status_change",
                notes=notes,
                source="system",
                event_time=now,
            )

            self.db.add(tracking_event)

            self.db.add(
                ShipmentStatusHistory(
                    tenant_id=tenant_id,
                    shipment_id=shipment_id,
                    old_status=old_status,
                    new_status=new_status,
                    reason=notes,
                    changed_by=changed_by,
                    changed_at=now,
                )
            )

            audit = AuditLoggerService(self.db)
            await audit.log_shipment_event(
                AuditEvent.SHIPMENT_STATUS_CHANGED,
                shipment_id=shipment_id,
                tenant_id=tenant_id,
                old_values={"status": old_status.value},
                new_values={"status": new_status.value, "notes": notes},
                audit_ctx=audit_ctx,
                change_type=ShipmentAuditEvent.STATUS_CHANGE,
                field_name="status",
            )

            await self.db.flush()

            await self.db.commit()
            await self.db.refresh(shipment)

            event = create_status_update_event(
                str(shipment_id),
                old_status,
                new_status,
                location,
                tenant_id=str(tenant_id),
            )
            await ws_manager.publish_event("logistics_events", event)

            logger.info(
                f"Updated shipment {shipment_id} status: {old_status} -> {new_status}"
            )

            return shipment

        except Exception as e:
            logger.error(f"Error updating shipment status: {str(e)}")
            await self.db.rollback()
            return None

    async def assign_driver(
        self,
        shipment_id: UUID,
        tenant_id: UUID,
        driver_id: UUID,
        changed_by: Optional[UUID] = None,
        audit_ctx: Optional[AuditContext] = None,
        actor_role: Optional[str] = None,
    ) -> Optional[Shipment]:
        """
        Assign a driver to shipment.

        Args:
            shipment_id: Shipment ID
            tenant_id: Tenant ID for authorization
            driver_id: Driver user ID

        Returns:
            Updated Shipment object or None
        """
        try:
            shipment = await self.get_shipment(shipment_id, tenant_id)
            if not shipment:
                return None

            driver_result = await self.db.execute(
                select(User).where(
                    and_(User.id == driver_id, User.tenant_id == tenant_id)
                )
            )
            driver = driver_result.scalar_one_or_none()
            if not driver or driver.role != UserRole.DRIVER:
                logger.warning(f"User {driver_id} is not a driver in tenant")
                return None

            shipment.driver_id = driver_id

            now = datetime.now(timezone.utc)
            prev = shipment.status
            if shipment.status == ShipmentStatus.CREATED:
                shipment.status = ShipmentStatus.ASSIGNED

            self.db.add(
                ShipmentStatusHistory(
                    tenant_id=tenant_id,
                    shipment_id=shipment_id,
                    old_status=prev,
                    new_status=shipment.status,
                    reason="driver_assigned",
                    changed_by=changed_by,
                    changed_at=now,
                    event_metadata={"driver_id": str(driver_id)},
                )
            )

            audit = AuditLoggerService(self.db)
            await audit.log_shipment_event(
                AuditEvent.SHIPMENT_DRIVER_ASSIGNED,
                shipment_id=shipment_id,
                tenant_id=tenant_id,
                old_values={"driver_id": None, "status": prev.value},
                new_values={
                    "driver_id": str(driver_id),
                    "status": shipment.status.value,
                },
                audit_ctx=audit_ctx,
                change_type=ShipmentAuditEvent.DRIVER_ASSIGNED,
                field_name="driver_id",
            )

            await self.db.commit()
            await self.db.refresh(shipment)

            assign_event = create_dispatch_assignment_event(
                str(shipment_id),
                str(driver_id),
                str(tenant_id),
                action="assign",
            )
            await ws_manager.publish_event("logistics_events", assign_event)

            if prev != shipment.status:
                status_event = create_status_update_event(
                    str(shipment_id),
                    prev,
                    shipment.status,
                    tenant_id=str(tenant_id),
                )
                await ws_manager.publish_event("logistics_events", status_event)

            active_count = int(
                (
                    await self.db.scalar(
                        select(func.count())
                        .select_from(Shipment)
                        .where(
                            and_(
                                Shipment.driver_id == driver_id,
                                Shipment.tenant_id == tenant_id,
                                Shipment.status.in_(
                                    (
                                        ShipmentStatus.ASSIGNED,
                                        ShipmentStatus.PICKED_UP,
                                        ShipmentStatus.IN_TRANSIT,
                                        ShipmentStatus.DELAYED,
                                    )
                                ),
                                Shipment.deleted_at.is_(None),
                            )
                        )
                    )
                )
                or 0
            )
            avail_event = create_driver_availability_event(
                str(driver_id),
                str(tenant_id),
                is_available=active_count < 3,
                active_shipments=active_count,
            )
            await ws_manager.publish_event("logistics_events", avail_event)

            logger.info(f"Assigned driver {driver_id} to shipment {shipment_id}")

            return shipment

        except Exception as e:
            logger.error(f"Error assigning driver: {str(e)}")
            await self.db.rollback()
            return None

    async def recalculate_ai_risk(
        self, shipment_id: UUID, tenant_id: UUID
    ) -> Optional[Shipment]:
        """
        Recalculate AI risk assessment for a shipment.

        Args:
            shipment_id: Shipment ID
            tenant_id: Tenant ID

        Returns:
            Updated Shipment with new risk assessment
        """
        try:
            shipment = await self.get_shipment(shipment_id, tenant_id)
            if not shipment:
                return None

            tenant_row = await self.db.get(Tenant, shipment.tenant_id)
            if not tenant_row or not tenant_row.ai_enabled:
                return shipment

            distance_km = self._calculate_distance_haversine(
                shipment.origin["lat"],
                shipment.origin["lng"],
                shipment.destination["lat"],
                shipment.destination["lng"],
            )

            now_hour = datetime.now(timezone.utc).hour
            origin_ctx = {**(shipment.origin or {}), "tenant_id": str(shipment.tenant_id)}
            destination_ctx = {**(shipment.destination or {}), "tenant_id": str(shipment.tenant_id)}
            traffic_level = await self._signals.traffic_level(origin_ctx, destination_ctx)
            weather_score = await self._signals.weather_score(
                shipment.origin["lat"], shipment.origin["lng"], tenant_id=str(shipment.tenant_id)
            )
            border_congestion = await self._signals.border_congestion(origin_ctx, destination_ctx)
            geopolitical_risk = await self._signals.geopolitical_risk(
                shipment.destination["lat"], shipment.destination["lng"]
            )
            theft_risk = await self._signals.theft_risk(
                shipment.destination["lat"], shipment.destination["lng"]
            )
            intelligence = await AIIntelligenceService(self.db).analyze_and_persist(
                IntelligenceInput(
                    tenant_id=str(shipment.tenant_id),
                    shipment_id=str(shipment_id),
                    distance_km=distance_km,
                    traffic_level=traffic_level,
                    weather_score=weather_score,
                    warehouse_load=0.6,
                    border_congestion=border_congestion,
                    geopolitical_risk=geopolitical_risk,
                    theft_risk=theft_risk,
                    context={
                        "time_of_day": now_hour,
                        "origin": shipment.origin,
                        "destination": shipment.destination,
                        "shipment_priority": 1.0 if shipment.is_urgent else 0.3,
                        "shipment_type_risk": 0.7
                        if str(shipment.package_type or "").lower() in {"fragile", "hazmat"}
                        else 0.25,
                        "border_crossing_risk": 0.35
                        if str((shipment.origin or {}).get("country", "")).upper()
                        != str((shipment.destination or {}).get("country", "")).upper()
                        else 0.1,
                        "night_driving_risk": 0.55 if now_hour >= 20 or now_hour <= 5 else 0.15,
                    },
                )
            )
            prediction = {
                "risk_level": "high"
                if intelligence.risk_score >= 0.66
                else ("medium" if intelligence.risk_score >= 0.33 else "low"),
                "delay_probability": intelligence.delay_probability,
                "factors": intelligence.factors,
            }

            shipment.ai_risk_score = self._score_to_risk_score(
                prediction["risk_level"]
            )
            shipment.ai_delay_probability = prediction["delay_probability"]
            shipment.ai_risk_factors = prediction["factors"]

            await self.db.commit()
            await self.db.refresh(shipment)

            event = create_ai_risk_event(
                str(shipment_id),
                prediction["risk_level"],
                prediction["delay_probability"],
                prediction["factors"],
                tenant_id=str(shipment.tenant_id),
            )
            await ws_manager.publish_event("logistics_events", event)

            logger.info(
                f"Recalculated risk for shipment {shipment_id}: "
                f"{prediction['risk_level']}"
            )

            return shipment

        except Exception as e:
            logger.error(f"Error recalculating AI risk: {str(e)}")
            await self.db.rollback()
            return None

    def _score_to_risk_score(self, risk_level: str) -> float:
        """Convert risk level to numeric score."""
        return {"low": 0.2, "medium": 0.5, "high": 0.8}.get(risk_level, 0.5)
