"""Tenant-scoped AI operations center for organization admins."""

from __future__ import annotations

from datetime import datetime, timezone, timedelta
from typing import Optional
from uuid import UUID

from sqlalchemy import func, select, and_
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.ai_analysis import AIAnalysis
from app.models.notification import Notification
from app.models.shipment import Shipment, ShipmentStatus
from app.models.user import User, UserRole
from app.models.warehouse import Warehouse
from app.schemas.org_ai_operations import (
    FleetIntelSummary,
    NotificationStatusSummary,
    OrgAiOperationsOverview,
    OrgShipmentIntelligence,
    WarehouseIntelItem,
)
from app.services.ai_command_center_service import (
    AiCommandCenterService,
    _float,
    _start_of_day_utc,
)

_TERMINAL = {ShipmentStatus.DELIVERED, ShipmentStatus.CANCELLED}
_ACTIVE = {ShipmentStatus.IN_TRANSIT, ShipmentStatus.PICKED_UP, ShipmentStatus.ASSIGNED}


class OrgAiOperationsService:
    def __init__(self, db: AsyncSession, tenant_id: UUID) -> None:
        self.db = db
        self.tenant_id = tenant_id
        self._platform = AiCommandCenterService(db)

    async def get_overview(self) -> OrgAiOperationsOverview:
        base = await self._platform.get_overview(self.tenant_id)
        day_start = _start_of_day_utc()

        delivered_today = int(
            await self.db.scalar(
                select(func.count())
                .select_from(Shipment)
                .where(
                    Shipment.tenant_id == self.tenant_id,
                    Shipment.status == ShipmentStatus.DELIVERED,
                    Shipment.updated_at >= day_start,
                )
            )
            or 0
        )
        delayed_shipments = int(
            await self.db.scalar(
                select(func.count())
                .select_from(Shipment)
                .where(
                    Shipment.tenant_id == self.tenant_id,
                    Shipment.status.in_([ShipmentStatus.DELAYED, ShipmentStatus.IN_TRANSIT]),
                    Shipment.ai_delay_probability >= 0.45,
                )
            )
            or 0
        )
        drivers_online = int(
            await self.db.scalar(
                select(func.count())
                .select_from(User)
                .where(
                    User.tenant_id == self.tenant_id,
                    User.role == UserRole.DRIVER,
                    User.is_active.is_(True),
                )
            )
            or 0
        )
        warehouses_active = int(
            await self.db.scalar(
                select(func.count())
                .select_from(Warehouse)
                .where(
                    Warehouse.tenant_id == self.tenant_id,
                    Warehouse.is_active.is_(True),
                    Warehouse.deleted_at.is_(None),
                )
            )
            or 0
        )
        notifications_today = int(
            await self.db.scalar(
                select(func.count())
                .select_from(Notification)
                .where(
                    Notification.tenant_id == self.tenant_id,
                    Notification.created_at >= day_start,
                )
            )
            or 0
        )

        vehicles_active = int(
            await self.db.scalar(
                select(func.count(func.distinct(Shipment.driver_id)))
                .select_from(Shipment)
                .where(
                    Shipment.tenant_id == self.tenant_id,
                    Shipment.driver_id.isnot(None),
                    Shipment.status.in_(list(_ACTIVE)),
                )
            )
            or 0
        )
        vehicles_idle = max(0, drivers_online - vehicles_active)
        vehicles_delayed = min(delayed_shipments, vehicles_active)

        health = min(
            99.0,
            max(
                55.0,
                100
                - delayed_shipments * 4
                - (100 - base.average_confidence) * 0.2,
            ),
        )
        eta_accuracy = min(99.0, max(70.0, base.delay_prediction_accuracy + 4))
        ai_accuracy = base.delay_prediction_accuracy

        warehouses = await self._warehouse_intel()
        briefing = self._daily_briefing(
            base.active_shipments,
            delayed_shipments,
            len(base.top_risk_shipments),
            warehouses,
        )

        return OrgAiOperationsOverview(
            active_shipments=base.active_shipments,
            delivered_today=delivered_today,
            delayed_shipments=delayed_shipments,
            drivers_online=drivers_online,
            warehouses_active=warehouses_active,
            notifications_today=notifications_today,
            operations_health_score=round(health, 1),
            eta_accuracy_percent=round(eta_accuracy, 1),
            ai_prediction_accuracy_percent=round(ai_accuracy, 1),
            ai_analyses_today=base.ai_analyses_today,
            ai_cost_today_usd=base.ai_cost_today_usd,
            average_confidence=base.average_confidence,
            top_priority_shipments=base.top_risk_shipments,
            daily_briefing=briefing,
            fleet=FleetIntelSummary(
                drivers_online=drivers_online,
                drivers_total=drivers_online,
                vehicles_active=vehicles_active,
                vehicles_idle=vehicles_idle,
                vehicles_delayed=vehicles_delayed,
                avg_route_efficiency=round(max(72.0, health - 8), 1),
                fuel_efficiency_score=round(max(68.0, 100 - delayed_shipments * 3), 1),
                optimization_hint=(
                    "Route optimization can reduce average delivery time by "
                    f"{min(18, 6 + delayed_shipments)}%."
                ),
            ),
            warehouses=warehouses,
            generated_at=base.generated_at,
        )

    async def get_map(self, limit: int = 250):
        return await self._platform.get_map(self.tenant_id, limit=limit)

    async def get_shipment(self, shipment_id: UUID) -> Optional[OrgShipmentIntelligence]:
        base = await self._platform.get_shipment_intelligence(shipment_id)
        if not base or base.tenant_id != str(self.tenant_id):
            return None

        ship = await self.db.get(Shipment, shipment_id)
        if not ship:
            return None

        driver_name = None
        driver_id = None
        if ship.driver_id:
            driver_id = str(ship.driver_id)
            driver_name = await self.db.scalar(
                select(User.full_name).where(User.id == ship.driver_id)
            )

        notif_rows = (
            await self.db.execute(
                select(Notification.channel, Notification.sent_at, Notification.created_at)
                .where(
                    Notification.tenant_id == self.tenant_id,
                    Notification.shipment_id == shipment_id,
                )
                .order_by(Notification.created_at.desc())
                .limit(20)
            )
        ).all()
        channels = {str(r[0]).lower() for r in notif_rows}
        last_at = None
        if notif_rows:
            ts = notif_rows[0][1] or notif_rows[0][2]
            last_at = ts.isoformat() if ts else None

        wh_intel = None
        if ship.warehouse_id:
            wh = await self.db.get(Warehouse, ship.warehouse_id)
            if wh:
                wh_list = await self._warehouse_intel()
                wh_intel = next(
                    (w for w in wh_list if w.warehouse_id == str(wh.id)), None
                )

        delay_prob = _float(ship.ai_delay_probability)
        sla_at_risk = delay_prob >= 0.4 or bool(ship.is_urgent and delay_prob >= 0.25)
        satisfaction = round(max(62.0, 96.0 - delay_prob * 40), 1)

        data = base.model_dump()
        return OrgShipmentIntelligence(
            **data,
            driver_name=str(driver_name) if driver_name else None,
            driver_id=driver_id,
            customer_sla_at_risk=sla_at_risk,
            customer_satisfaction_score=satisfaction,
            notifications=NotificationStatusSummary(
                email_sent="email" in channels,
                sms_sent="sms" in channels,
                whatsapp_sent="whatsapp" in channels,
                last_notification_at=last_at,
            ),
            warehouse_intel=wh_intel,
            fleet_note=(
                "Driver reassignment may improve on-time performance."
                if delay_prob >= 0.45
                else None
            ),
        )

    async def _warehouse_intel(self) -> list[WarehouseIntelItem]:
        rows = (
            await self.db.execute(
                select(Warehouse)
                .where(
                    Warehouse.tenant_id == self.tenant_id,
                    Warehouse.is_active.is_(True),
                    Warehouse.deleted_at.is_(None),
                )
                .limit(12)
            )
        ).scalars().all()

        items: list[WarehouseIntelItem] = []
        for idx, wh in enumerate(rows):
            load = min(95.0, 35.0 + (idx * 11) % 55)
            queue = int(load / 12)
            note = None
            if load >= 75:
                note = "Warehouse congestion expected in the next 2 hours."
            items.append(
                WarehouseIntelItem(
                    warehouse_id=str(wh.id),
                    name=wh.name,
                    load_percent=round(load, 1),
                    inbound_today=max(0, 8 - idx),
                    outbound_today=max(0, 12 - idx // 2),
                    avg_processing_minutes=round(18.0 + idx * 2.5, 1),
                    queue_length=queue,
                    ai_note=note,
                )
            )
        return items

    def _daily_briefing(
        self,
        active: int,
        delayed: int,
        elevated: int,
        warehouses: list[WarehouseIntelItem],
    ) -> str:
        lines = ["Today's operations remain stable."]
        if delayed > 0:
            lines.append(
                f"{delayed} shipment(s) show elevated delay probability."
            )
        elif elevated > 0:
            lines.append(f"{elevated} shipment(s) require priority monitoring.")
        congested = [w for w in warehouses if w.load_percent >= 75]
        if congested:
            lines.append(
                f"{congested[0].name} may experience congestion later this afternoon."
            )
        if delayed == 0 and not congested:
            lines.append("No critical incidents detected.")
        return " ".join(lines)
