"""GPS location updates, tracking history, driver simulation, and conditional real-time AI analysis."""

import logging
import asyncio
from typing import List, Optional, Dict, Any, Tuple
from uuid import UUID
from datetime import datetime, timezone
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_
from app.models.shipment import Shipment, ShipmentStatus
from app.models.tracking import TrackingEvent
from app.websocket.manager import manager as ws_manager
from app.websocket.events import create_location_update_event, create_ai_risk_event
from app.ai.services.ai_intelligence_service import AIIntelligenceService
from app.ai.types import IntelligenceInput
from app.ai.services.external_signals import ExternalSignalsService
import random
import math

logger = logging.getLogger(__name__)


class TrackingService:
    """Persists tracking events, publishes WebSocket updates, and triggers AI when risk signals spike."""

    def __init__(self, db: AsyncSession):
        self.db = db
        self._active_simulations: Dict[UUID, bool] = {}
        self._signals = ExternalSignalsService()

    async def process_location_update(
        self,
        shipment_id: UUID,
        tenant_id: UUID,
        latitude: float,
        longitude: float,
        status: ShipmentStatus,
        speed: Optional[float] = None,
        heading: Optional[float] = None,
        altitude: Optional[float] = None,
        source: str = "GPS",
        driver_id: Optional[UUID] = None,
    ) -> Optional[TrackingEvent]:
        """Record GPS update, reverse-geocode, broadcast location, and run AI only when traffic/weather/urgency warrants."""
        try:
            result = await self.db.execute(
                select(Shipment).where(
                    and_(
                        Shipment.id == shipment_id,
                        Shipment.tenant_id == tenant_id,
                    )
                )
            )
            shipment = result.scalar_one_or_none()

            if not shipment:
                logger.warning(f"Shipment {shipment_id} not found")
                return None

            now = datetime.now(timezone.utc)
            location = {
                "lat": latitude,
                "lng": longitude,
                "address": await self._signals.reverse_geocode(
                    latitude, longitude, tenant_id=str(tenant_id)
                ),
            }

            tracking_event = TrackingEvent(
                shipment_id=shipment_id,
                tenant_id=tenant_id,
                driver_id=driver_id,
                status=status,
                location=location,
                latitude=latitude,
                longitude=longitude,
                speed=speed,
                heading=heading,
                altitude=altitude,
                event_type="location_update",
                source=source,
                event_time=now,
            )

            shipment.current_location = location
            shipment.current_latitude = latitude
            shipment.current_longitude = longitude
            shipment.status = status

            self.db.add(tracking_event)
            await self.db.commit()
            await self.db.refresh(tracking_event)

            event = create_location_update_event(
                str(shipment_id),
                latitude,
                longitude,
                status,
                speed=speed,
                heading=heading,
                tenant_id=str(tenant_id),
            )
            await ws_manager.publish_event("logistics_events", event)
            if shipment.origin and shipment.destination:
                origin_ctx = {**shipment.origin, "tenant_id": str(tenant_id)}
                destination_ctx = {**shipment.destination, "tenant_id": str(tenant_id)}
                traffic_level = await self._signals.traffic_level(
                    origin_ctx,
                    destination_ctx,
                )
                weather_score = await self._signals.weather_score(
                    latitude, longitude, tenant_id=str(tenant_id)
                )
                border_congestion = await self._signals.border_congestion(
                    origin_ctx,
                    destination_ctx,
                )
                should_call_ai = (
                    float(shipment.ai_delay_probability or 0.0) > 0.4
                    or bool(shipment.is_urgent)
                    or float(traffic_level) > 0.7
                    or float(weather_score) > 0.65
                    or float(border_congestion) > 0.6
                )
                if should_call_ai:
                    result = await AIIntelligenceService(self.db).analyze_and_persist(
                        IntelligenceInput(
                            tenant_id=str(tenant_id),
                            shipment_id=str(shipment_id),
                            distance_km=0.0,
                            traffic_level=traffic_level,
                            weather_score=weather_score,
                            warehouse_load=0.5,
                            border_congestion=border_congestion,
                            route_deviation=0.0,
                            context={
                                "source": "tracking_realtime",
                                "origin": shipment.origin,
                                "destination": shipment.destination,
                                "shipment_priority": 1.0 if shipment.is_urgent else 0.3,
                                "shipment_type_risk": 0.7
                                if str(shipment.package_type or "").lower() in {"fragile", "hazmat"}
                                else 0.25,
                                "night_driving_risk": 0.55
                                if now.hour >= 20 or now.hour <= 5
                                else 0.15,
                                "sla_risk": bool(shipment.is_urgent),
                                "anomaly_detected": bool(float(traffic_level) > 0.8),
                            },
                        )
                    )
                else:
                    result = None
                if result is not None:
                    shipment.ai_risk_score = result.risk_score
                    shipment.ai_delay_probability = result.delay_probability
                    shipment.ai_risk_factors = result.factors
                    await self.db.commit()
                    await ws_manager.publish_event(
                        "logistics_events",
                        create_ai_risk_event(
                            str(shipment_id),
                            "high"
                            if result.risk_score >= 0.66
                            else ("medium" if result.risk_score >= 0.33 else "low"),
                            result.delay_probability,
                            result.factors,
                            tenant_id=str(tenant_id),
                        ),
                    )

            logger.info(
                f"Location update for shipment {shipment_id}: "
                f"({latitude}, {longitude})"
            )

            return tracking_event

        except Exception as e:
            logger.error(f"Error processing location update: {str(e)}")
            await self.db.rollback()
            return None

    async def get_tracking_history(
        self, shipment_id: UUID, tenant_id: UUID, limit: int = 100
    ) -> List[TrackingEvent]:
        """Return ordered tracking events for a tenant-scoped shipment (used by public and admin APIs)."""
        try:
            shipment_result = await self.db.execute(
                select(Shipment).where(
                    and_(
                        Shipment.id == shipment_id,
                        Shipment.tenant_id == tenant_id,
                    )
                )
            )
            if not shipment_result.scalar_one_or_none():
                return []

            result = await self.db.execute(
                select(TrackingEvent)
                .where(TrackingEvent.shipment_id == shipment_id)
                .order_by(TrackingEvent.event_time.asc(), TrackingEvent.created_at.asc())
                .limit(limit)
            )
            return result.scalars().all()

        except Exception as e:
            logger.error(f"Error fetching tracking history: {str(e)}")
            return []

    async def simulate_driver_movement(
        self,
        shipment_id: UUID,
        tenant_id: UUID,
        origin: Tuple[float, float],
        destination: Tuple[float, float],
        update_interval_seconds: float = 3.0,
        num_points: int = 20,
    ) -> bool:
        """Start background task that emits synthetic GPS points along origin→destination (demos/tests)."""
        try:
            if shipment_id in self._active_simulations:
                logger.warning(
                    f"Simulation already active for shipment {shipment_id}"
                )
                return False

            shipment = await self.db.execute(
                select(Shipment).where(
                    and_(
                        Shipment.id == shipment_id,
                        Shipment.tenant_id == tenant_id,
                    )
                )
            )
            if not shipment.scalar_one_or_none():
                logger.warning(f"Shipment {shipment_id} not found")
                return False

            self._active_simulations[shipment_id] = True

            asyncio.create_task(
                self._run_simulation(
                    shipment_id,
                    tenant_id,
                    origin,
                    destination,
                    update_interval_seconds,
                    num_points,
                )
            )

            logger.info(f"Started simulation for shipment {shipment_id}")
            return True

        except Exception as e:
            logger.error(f"Error starting simulation: {str(e)}")
            return False

    async def stop_simulation(self, shipment_id: UUID) -> bool:
        """Clear simulation flag so the background loop exits on the next iteration."""
        if shipment_id in self._active_simulations:
            self._active_simulations[shipment_id] = False
            logger.info(f"Stopped simulation for shipment {shipment_id}")
            return True

        return False

    async def _run_simulation(
        self,
        shipment_id: UUID,
        tenant_id: UUID,
        origin: Tuple[float, float],
        destination: Tuple[float, float],
        update_interval: float,
        num_points: int,
    ) -> None:
        """Iterate waypoints and call process_location_update until simulation flag is cleared."""
        try:
            waypoints = self._interpolate_route(origin, destination, num_points)

            for i, point in enumerate(waypoints):
                if not self._active_simulations.get(shipment_id, False):
                    break

                lat, lng = point
                status = ShipmentStatus.IN_TRANSIT

                if i == len(waypoints) - 1:
                    status = ShipmentStatus.DELIVERED

                speed = random.uniform(50, 90)
                heading = self._calculate_heading(
                    waypoints[i - 1] if i > 0 else origin, point
                )

                async with self.db.begin():
                    await self.process_location_update(
                        shipment_id,
                        tenant_id,
                        lat,
                        lng,
                        status,
                        speed=speed,
                        heading=heading,
                        source="simulation",
                    )

                await asyncio.sleep(update_interval)

            self._active_simulations.pop(shipment_id, None)
            logger.info(f"Simulation completed for shipment {shipment_id}")

        except Exception as e:
            logger.error(f"Error in simulation: {str(e)}")
            self._active_simulations.pop(shipment_id, None)

    def _interpolate_route(
        self,
        origin: Tuple[float, float],
        destination: Tuple[float, float],
        num_points: int,
    ) -> List[Tuple[float, float]]:
        """Linearly interpolate lat/lng with small noise for realistic simulated paths."""
        points = []
        lat_start, lng_start = origin
        lat_end, lng_end = destination

        for i in range(num_points):
            t = i / (num_points - 1) if num_points > 1 else 0

            lat = lat_start + (lat_end - lat_start) * t
            lng = lng_start + (lng_end - lng_start) * t

            noise_lat = random.uniform(-0.001, 0.001)
            noise_lng = random.uniform(-0.001, 0.001)

            points.append((lat + noise_lat, lng + noise_lng))

        return points

    def _calculate_heading(
        self, from_point: Tuple[float, float], to_point: Tuple[float, float]
    ) -> float:
        """Great-circle bearing in degrees for simulated heading on map UIs."""
        lat1, lng1 = from_point
        lat2, lng2 = to_point

        lat1_rad = math.radians(lat1)
        lat2_rad = math.radians(lat2)
        delta_lng = math.radians(lng2 - lng1)

        x = math.sin(delta_lng) * math.cos(lat2_rad)
        y = math.cos(lat1_rad) * math.sin(lat2_rad) - math.sin(lat1_rad) * math.cos(
            lat2_rad
        ) * math.cos(delta_lng)

        bearing = math.atan2(x, y)
        bearing_degrees = (math.degrees(bearing) + 360) % 360

        return bearing_degrees

    async def _reverse_geocode(self, latitude: float, longitude: float) -> str:
        """Legacy stub; live path uses ExternalSignalsService.reverse_geocode instead."""
        return f"{latitude:.4f}, {longitude:.4f}"


tracking_service = None


async def get_tracking_service(db: AsyncSession) -> TrackingService:
    """Module-level singleton accessor for dependency injection patterns."""
    global tracking_service
    if tracking_service is None:
        tracking_service = TrackingService(db)
    return tracking_service
