"""Query and assemble shipment modification timelines."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Optional
from uuid import UUID

from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.audit_log import AuditLog
from app.models.shipment import Shipment
from app.models.shipment_change_log import ShipmentChangeLog
from app.models.shipment_status_history import ShipmentStatusHistory
from app.models.user import User


class ShipmentHistoryService:
    """Merge status history, field changes, and audit rows into one timeline."""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_shipment_timeline(
        self,
        shipment_id: UUID,
        tenant_id: UUID,
    ) -> list[dict[str, Any]]:
        shipment = await self._get_shipment(shipment_id, tenant_id)
        if shipment is None:
            return []

        status_rows = await self._status_history(shipment_id, tenant_id)
        change_rows = await self._change_logs(shipment_id, tenant_id)
        audit_rows = await self._audit_for_shipment(shipment_id, tenant_id)

        events: list[dict[str, Any]] = []
        events.extend(status_rows)
        events.extend(change_rows)
        events.extend(audit_rows)

        events.sort(key=lambda e: e["occurred_at"], reverse=True)
        return events

    async def _get_shipment(
        self, shipment_id: UUID, tenant_id: UUID
    ) -> Optional[Shipment]:
        result = await self.db.execute(
            select(Shipment).where(
                and_(
                    Shipment.id == shipment_id,
                    Shipment.tenant_id == tenant_id,
                )
            )
        )
        return result.scalar_one_or_none()

    async def _status_history(
        self, shipment_id: UUID, tenant_id: UUID
    ) -> list[dict[str, Any]]:
        result = await self.db.execute(
            select(ShipmentStatusHistory)
            .options(selectinload(ShipmentStatusHistory.changer))
            .where(
                and_(
                    ShipmentStatusHistory.shipment_id == shipment_id,
                    ShipmentStatusHistory.tenant_id == tenant_id,
                )
            )
            .order_by(ShipmentStatusHistory.changed_at.desc())
        )
        rows = result.scalars().all()
        out: list[dict[str, Any]] = []
        for row in rows:
            actor_name = None
            if row.changer:
                actor_name = row.changer.full_name or row.changer.email
            out.append(
                {
                    "id": str(row.id),
                    "source": "status_history",
                    "event_type": "status_change",
                    "action": "shipment_status_changed",
                    "occurred_at": row.changed_at.isoformat(),
                    "actor_user_id": str(row.changed_by) if row.changed_by else None,
                    "actor_name": actor_name,
                    "actor_role": None,
                    "old_values": {
                        "status": row.old_status.value if row.old_status else None,
                    },
                    "new_values": {
                        "status": row.new_status.value,
                        "reason": row.reason,
                        "metadata": row.event_metadata,
                    },
                }
            )
        return out

    async def _change_logs(
        self, shipment_id: UUID, tenant_id: UUID
    ) -> list[dict[str, Any]]:
        result = await self.db.execute(
            select(ShipmentChangeLog)
            .options(selectinload(ShipmentChangeLog.actor))
            .where(
                and_(
                    ShipmentChangeLog.shipment_id == shipment_id,
                    ShipmentChangeLog.tenant_id == tenant_id,
                )
            )
            .order_by(ShipmentChangeLog.created_at.desc())
        )
        rows = result.scalars().all()
        out: list[dict[str, Any]] = []
        for row in rows:
            actor_name = None
            if row.actor:
                actor_name = row.actor.full_name or row.actor.email
            out.append(
                {
                    "id": str(row.id),
                    "source": "change_log",
                    "event_type": row.change_type,
                    "action": row.change_type,
                    "occurred_at": row.created_at.isoformat(),
                    "actor_user_id": str(row.actor_user_id) if row.actor_user_id else None,
                    "actor_name": actor_name,
                    "actor_role": row.actor_role,
                    "field_name": row.field_name,
                    "old_values": row.old_values,
                    "new_values": row.new_values,
                }
            )
        return out

    async def _audit_for_shipment(
        self, shipment_id: UUID, tenant_id: UUID
    ) -> list[dict[str, Any]]:
        result = await self.db.execute(
            select(AuditLog)
            .options(selectinload(AuditLog.actor))
            .where(
                and_(
                    AuditLog.tenant_id == tenant_id,
                    AuditLog.entity_type == "shipment",
                    AuditLog.entity_id == shipment_id,
                )
            )
            .order_by(AuditLog.created_at.desc())
        )
        rows = result.scalars().all()
        out: list[dict[str, Any]] = []
        for row in rows:
            actor_name = None
            if row.actor:
                actor_name = row.actor.full_name or row.actor.email
            out.append(
                {
                    "id": str(row.id),
                    "source": "audit_log",
                    "event_type": row.action,
                    "action": row.action,
                    "occurred_at": row.created_at.isoformat(),
                    "actor_user_id": str(row.actor_user_id) if row.actor_user_id else None,
                    "actor_name": actor_name,
                    "actor_role": row.actor_role,
                    "old_values": row.old_values,
                    "new_values": row.new_values,
                }
            )
        return out
