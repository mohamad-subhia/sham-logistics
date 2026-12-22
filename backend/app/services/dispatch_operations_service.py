"""Dispatch operational workflows (Phase 14)."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Optional
from uuid import UUID, uuid4

from fastapi import HTTPException, status
from sqlalchemy import and_, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.audit.events import AuditEvent
from app.models.dispatch_operations import (
    DispatchActivity,
    DispatchActivityType,
    DispatchEscalation,
    DispatchEscalationPriority,
    DispatchEscalationStatus,
    DispatchNote,
)
from app.models.shipment import Shipment, ShipmentStatus
from app.models.user import User, UserRole
from app.services.audit_logger_service import AuditLoggerService
from app.services.audit_service import AuditContext
from app.services.shipment_service import ShipmentService
from app.websocket.events import (
    create_dispatch_assignment_event,
    create_dispatch_escalation_event,
    create_dispatch_queue_update_event,
    create_route_conflict_event,
)
from app.websocket.manager import manager as ws_manager

_ACTIVE_STATUSES = (
    ShipmentStatus.ASSIGNED,
    ShipmentStatus.PICKED_UP,
    ShipmentStatus.IN_TRANSIT,
    ShipmentStatus.DELAYED,
)
_DISPATCH_ROLES = (UserRole.DISPATCHER, UserRole.DISPATCH_MANAGER)
_AI_RISK_THRESHOLD = 0.5
_MAX_DRIVER_LOAD = 2


class DispatchOperationsService:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db
        self._audit = AuditLoggerService(db)
        self._shipments = ShipmentService(db)

    async def _get_shipment(self, tenant_id: UUID, shipment_id: UUID) -> Shipment:
        shipment = await self._db.scalar(
            select(Shipment).where(
                Shipment.id == shipment_id,
                Shipment.tenant_id == tenant_id,
                Shipment.deleted_at.is_(None),
            )
        )
        if not shipment:
            raise HTTPException(status_code=404, detail="Shipment not found")
        return shipment

    async def _record_activity(
        self,
        *,
        tenant_id: UUID,
        activity_type: DispatchActivityType,
        actor: User,
        audit_event: AuditEvent,
        audit_ctx: AuditContext,
        shipment_id: Optional[UUID] = None,
        details: Optional[dict[str, Any]] = None,
    ) -> DispatchActivity:
        row = DispatchActivity(
            id=uuid4(),
            tenant_id=tenant_id,
            activity_type=activity_type,
            shipment_id=shipment_id,
            actor_user_id=actor.id,
            details=details or {},
        )
        self._db.add(row)
        await self._db.flush()
        if shipment_id:
            await self._audit.log_shipment_event(
                audit_event,
                shipment_id=shipment_id,
                tenant_id=tenant_id,
                new_values={
                    "activity_type": activity_type.value,
                    **(details or {}),
                },
                audit_ctx=audit_ctx,
            )
        return row

    async def _publish(self, event: dict) -> None:
        await ws_manager.publish_event("logistics_events", event)

    async def _publish_queue_update(self, tenant_id: UUID) -> None:
        queue = await self.assignment_queue(tenant_id, limit=5)
        event = create_dispatch_queue_update_event(
            str(tenant_id),
            queue_size=queue["total"],
            preview=queue["items"][:5],
        )
        await self._publish(event)

    def _shipment_row(self, s: Shipment) -> dict[str, Any]:
        return {
            "id": str(s.id),
            "tracking_number": s.tracking_number,
            "status": s.status.value,
            "description": s.description,
            "is_urgent": s.is_urgent,
            "driver_id": str(s.driver_id) if s.driver_id else None,
            "estimated_delivery": s.estimated_delivery.isoformat() if s.estimated_delivery else None,
            "ai_delay_probability": float(s.ai_delay_probability or 0),
            "created_at": s.created_at.isoformat() if s.created_at else None,
        }

    async def dispatcher_dashboard(self, tenant_id: UUID) -> dict[str, Any]:
        drivers = await self.active_drivers(tenant_id)
        queue = await self.assignment_queue(tenant_id)
        conflicts = await self.route_conflicts(tenant_id)
        delayed = await self._delayed_shipments(tenant_id)
        ai_risk = await self._ai_risk_shipments(tenant_id)
        open_esc = int(
            await self._db.scalar(
                select(func.count())
                .select_from(DispatchEscalation)
                .where(
                    DispatchEscalation.tenant_id == tenant_id,
                    DispatchEscalation.status.in_(
                        (DispatchEscalationStatus.OPEN, DispatchEscalationStatus.IN_PROGRESS)
                    ),
                )
            )
            or 0
        )
        return {
            "active_drivers": drivers["total"],
            "delayed_shipments": len(delayed),
            "ai_risk_shipments": len(ai_risk),
            "queue_size": queue["total"],
            "route_conflicts": conflicts["total"],
            "open_escalations": open_esc,
            "queue_preview": queue["items"][:5],
            "delayed_preview": delayed[:5],
            "ai_risk_preview": ai_risk[:5],
        }

    async def manager_dashboard(self, tenant_id: UUID) -> dict[str, Any]:
        dispatchers = (
            await self._db.scalars(
                select(User).where(
                    User.tenant_id == tenant_id,
                    User.role.in_(_DISPATCH_ROLES),
                    User.is_active.is_(True),
                )
            )
        ).all()
        open_escalations = (
            await self._db.scalars(
                select(DispatchEscalation)
                .where(
                    DispatchEscalation.tenant_id == tenant_id,
                    DispatchEscalation.status.in_(
                        (DispatchEscalationStatus.OPEN, DispatchEscalationStatus.IN_PROGRESS)
                    ),
                )
                .order_by(DispatchEscalation.created_at.desc())
                .limit(10)
            )
        ).all()
        queue = await self.assignment_queue(tenant_id)
        today_start = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
        assignments_today = int(
            await self._db.scalar(
                select(func.count())
                .select_from(DispatchActivity)
                .where(
                    DispatchActivity.tenant_id == tenant_id,
                    DispatchActivity.activity_type.in_(
                        (
                            DispatchActivityType.BULK_ASSIGN,
                            DispatchActivityType.REASSIGN,
                            DispatchActivityType.OVERRIDE_ASSIGNMENT,
                        )
                    ),
                    DispatchActivity.created_at >= today_start,
                )
            )
            or 0
        )
        delivered = int(
            await self._db.scalar(
                select(func.count())
                .select_from(Shipment)
                .where(
                    Shipment.tenant_id == tenant_id,
                    Shipment.status == ShipmentStatus.DELIVERED,
                    Shipment.deleted_at.is_(None),
                )
            )
            or 0
        )
        total_closed = int(
            await self._db.scalar(
                select(func.count())
                .select_from(Shipment)
                .where(
                    Shipment.tenant_id == tenant_id,
                    Shipment.status.in_((ShipmentStatus.DELIVERED, ShipmentStatus.CANCELLED)),
                    Shipment.deleted_at.is_(None),
                )
            )
            or 1
        )
        on_time_rate = round(delivered / max(total_closed, 1), 3)
        dispatcher_rows = []
        for d in dispatchers:
            load = int(
                await self._db.scalar(
                    select(func.count())
                    .select_from(Shipment)
                    .where(
                        Shipment.tenant_id == tenant_id,
                        Shipment.driver_id == d.id,
                        Shipment.status.in_(_ACTIVE_STATUSES),
                        Shipment.deleted_at.is_(None),
                    )
                )
                or 0
            )
            dispatcher_rows.append(
                {
                    "id": str(d.id),
                    "full_name": d.full_name,
                    "role": d.role.value,
                    "active_shipments": load,
                    "is_available": load < _MAX_DRIVER_LOAD,
                }
            )
        escalation_rows = []
        for esc in open_escalations:
            shipment = await self._db.get(Shipment, esc.shipment_id)
            escalation_rows.append(
                {
                    "id": str(esc.id),
                    "shipment_id": str(esc.shipment_id),
                    "tracking_number": shipment.tracking_number if shipment else None,
                    "priority": esc.priority.value,
                    "status": esc.status.value,
                    "reason": esc.reason,
                }
            )
        return {
            "dispatcher_count": len(dispatchers),
            "active_dispatchers": sum(1 for d in dispatcher_rows if d["active_shipments"] > 0),
            "open_escalations": len(open_escalations),
            "queue_size": queue["total"],
            "assignments_today": assignments_today,
            "on_time_rate": on_time_rate,
            "kpis": {
                "queue_size": queue["total"],
                "open_escalations": len(open_escalations),
                "assignments_today": assignments_today,
                "on_time_rate": on_time_rate,
            },
            "dispatchers": dispatcher_rows,
            "escalations": escalation_rows,
        }

    async def _delayed_shipments(self, tenant_id: UUID) -> list[dict[str, Any]]:
        now = datetime.now(timezone.utc)
        rows = (
            await self._db.scalars(
                select(Shipment).where(
                    Shipment.tenant_id == tenant_id,
                    Shipment.deleted_at.is_(None),
                    or_(
                        Shipment.status == ShipmentStatus.DELAYED,
                        and_(
                            Shipment.status.in_(_ACTIVE_STATUSES),
                            Shipment.estimated_delivery < now,
                        ),
                    ),
                )
            )
        ).all()
        return [self._shipment_row(s) for s in rows]

    async def _ai_risk_shipments(self, tenant_id: UUID) -> list[dict[str, Any]]:
        rows = (
            await self._db.scalars(
                select(Shipment).where(
                    Shipment.tenant_id == tenant_id,
                    Shipment.deleted_at.is_(None),
                    Shipment.status.in_(_ACTIVE_STATUSES),
                    Shipment.ai_delay_probability >= _AI_RISK_THRESHOLD,
                )
                .order_by(Shipment.ai_delay_probability.desc())
            )
        ).all()
        return [self._shipment_row(s) for s in rows]

    async def assignment_queue(
        self, tenant_id: UUID, limit: Optional[int] = None
    ) -> dict[str, Any]:
        q = (
            select(Shipment)
            .where(
                Shipment.tenant_id == tenant_id,
                Shipment.deleted_at.is_(None),
                or_(
                    Shipment.status == ShipmentStatus.CREATED,
                    Shipment.status == ShipmentStatus.DELAYED,
                    and_(
                        Shipment.status == ShipmentStatus.ASSIGNED,
                        Shipment.driver_id.is_(None),
                    ),
                ),
            )
            .order_by(Shipment.is_urgent.desc(), Shipment.created_at.asc())
        )
        if limit:
            q = q.limit(limit)
        rows = (await self._db.scalars(q)).all()
        items = [self._shipment_row(s) for s in rows]
        total = int(
            await self._db.scalar(
                select(func.count())
                .select_from(Shipment)
                .where(
                    Shipment.tenant_id == tenant_id,
                    Shipment.deleted_at.is_(None),
                    or_(
                        Shipment.status == ShipmentStatus.CREATED,
                        Shipment.status == ShipmentStatus.DELAYED,
                        and_(
                            Shipment.status == ShipmentStatus.ASSIGNED,
                            Shipment.driver_id.is_(None),
                        ),
                    ),
                )
            )
            or 0
        )
        return {"items": items, "total": total}

    async def active_drivers(self, tenant_id: UUID) -> dict[str, Any]:
        drivers = (
            await self._db.scalars(
                select(User).where(
                    User.tenant_id == tenant_id,
                    User.role == UserRole.DRIVER,
                    User.is_active.is_(True),
                )
            )
        ).all()
        result = []
        for driver in drivers:
            shipments = (
                await self._db.scalars(
                    select(Shipment).where(
                        Shipment.tenant_id == tenant_id,
                        Shipment.driver_id == driver.id,
                        Shipment.status.in_(_ACTIVE_STATUSES),
                        Shipment.deleted_at.is_(None),
                    )
                )
            ).all()
            if not shipments:
                continue
            loc = None
            for s in shipments:
                if s.current_latitude is not None and s.current_longitude is not None:
                    loc = {
                        "lat": float(s.current_latitude),
                        "lng": float(s.current_longitude),
                    }
                    break
                if s.current_location and isinstance(s.current_location, dict):
                    lat = s.current_location.get("lat")
                    lng = s.current_location.get("lng")
                    if lat is not None and lng is not None:
                        loc = {"lat": float(lat), "lng": float(lng)}
                        break
            result.append(
                {
                    "id": str(driver.id),
                    "full_name": driver.full_name,
                    "email": driver.email,
                    "active_shipments": len(shipments),
                    "is_available": len(shipments) < _MAX_DRIVER_LOAD,
                    "location": loc,
                    "shipment_ids": [str(s.id) for s in shipments],
                }
            )
        return {"drivers": result, "total": len(result)}

    async def route_conflicts(self, tenant_id: UUID) -> dict[str, Any]:
        drivers = (
            await self._db.scalars(
                select(User).where(
                    User.tenant_id == tenant_id,
                    User.role == UserRole.DRIVER,
                    User.is_active.is_(True),
                )
            )
        ).all()
        conflicts: list[dict[str, Any]] = []
        for driver in drivers:
            shipments = (
                await self._db.scalars(
                    select(Shipment).where(
                        Shipment.tenant_id == tenant_id,
                        Shipment.driver_id == driver.id,
                        Shipment.status.in_(_ACTIVE_STATUSES),
                        Shipment.deleted_at.is_(None),
                    )
                )
            ).all()
            if len(shipments) > _MAX_DRIVER_LOAD:
                conflicts.append(
                    {
                        "driver_id": str(driver.id),
                        "driver_name": driver.full_name,
                        "conflict_type": "overload",
                        "shipment_count": len(shipments),
                        "shipment_ids": [str(s.id) for s in shipments],
                        "severity": "high",
                    }
                )
            urgent = [s for s in shipments if s.is_urgent]
            if len(urgent) > 1:
                conflicts.append(
                    {
                        "driver_id": str(driver.id),
                        "driver_name": driver.full_name,
                        "conflict_type": "multiple_urgent",
                        "shipment_count": len(urgent),
                        "shipment_ids": [str(s.id) for s in urgent],
                        "severity": "critical",
                    }
                )
        return {"conflicts": conflicts, "total": len(conflicts)}

    async def bulk_assign(
        self,
        *,
        tenant_id: UUID,
        actor: User,
        assignments: list[dict[str, UUID]],
        audit_ctx: AuditContext,
    ) -> dict[str, Any]:
        results = []
        succeeded = 0
        for item in assignments:
            sid = item["shipment_id"]
            did = item["driver_id"]
            shipment = await self._shipments.assign_driver(
                sid,
                tenant_id,
                did,
                changed_by=actor.id,
                audit_ctx=audit_ctx,
                actor_role=actor.role.value,
            )
            if shipment:
                succeeded += 1
                results.append(
                    {"shipment_id": str(sid), "driver_id": str(did), "success": True}
                )
                event = create_dispatch_assignment_event(
                    str(sid),
                    str(did),
                    str(tenant_id),
                    action="assign",
                )
                await self._publish(event)
            else:
                results.append(
                    {
                        "shipment_id": str(sid),
                        "driver_id": str(did),
                        "success": False,
                        "error": "Assignment failed",
                    }
                )
        await self._record_activity(
            tenant_id=tenant_id,
            activity_type=DispatchActivityType.BULK_ASSIGN,
            actor=actor,
            audit_event=AuditEvent.DISPATCH_BULK_ASSIGN,
            audit_ctx=audit_ctx,
            details={"succeeded": succeeded, "failed": len(assignments) - succeeded},
        )
        await self._db.commit()
        await self._publish_queue_update(tenant_id)
        return {
            "results": results,
            "succeeded": succeeded,
            "failed": len(assignments) - succeeded,
        }

    async def reassign_driver(
        self,
        *,
        tenant_id: UUID,
        shipment_id: UUID,
        driver_id: UUID,
        actor: User,
        audit_ctx: AuditContext,
        note: Optional[str] = None,
    ) -> Shipment:
        shipment = await self._get_shipment(tenant_id, shipment_id)
        old_driver = str(shipment.driver_id) if shipment.driver_id else None
        updated = await self._shipments.assign_driver(
            shipment_id,
            tenant_id,
            driver_id,
            changed_by=actor.id,
            audit_ctx=audit_ctx,
            actor_role=actor.role.value,
        )
        if not updated:
            raise HTTPException(status_code=400, detail="Reassignment failed")
        if note:
            await self.add_note(
                tenant_id=tenant_id,
                shipment_id=shipment_id,
                actor=actor,
                body=note,
                audit_ctx=audit_ctx,
                skip_commit=True,
            )
        await self._record_activity(
            tenant_id=tenant_id,
            activity_type=DispatchActivityType.REASSIGN,
            actor=actor,
            audit_event=AuditEvent.DISPATCH_REASSIGN,
            audit_ctx=audit_ctx,
            shipment_id=shipment_id,
            details={"old_driver_id": old_driver, "new_driver_id": str(driver_id)},
        )
        await self._db.commit()
        event = create_dispatch_assignment_event(
            str(shipment_id),
            str(driver_id),
            str(tenant_id),
            action="reassign",
            old_driver_id=old_driver,
        )
        await self._publish(event)
        await self._publish_queue_update(tenant_id)
        return updated

    async def override_assignment(
        self,
        *,
        tenant_id: UUID,
        shipment_id: UUID,
        driver_id: UUID,
        actor: User,
        audit_ctx: AuditContext,
        reason: Optional[str] = None,
    ) -> Shipment:
        updated = await self.reassign_driver(
            tenant_id=tenant_id,
            shipment_id=shipment_id,
            driver_id=driver_id,
            actor=actor,
            audit_ctx=audit_ctx,
            note=reason,
        )
        await self._record_activity(
            tenant_id=tenant_id,
            activity_type=DispatchActivityType.OVERRIDE_ASSIGNMENT,
            actor=actor,
            audit_event=AuditEvent.DISPATCH_OVERRIDE,
            audit_ctx=audit_ctx,
            shipment_id=shipment_id,
            details={"driver_id": str(driver_id), "reason": reason},
        )
        await self._db.commit()
        return updated

    async def add_note(
        self,
        *,
        tenant_id: UUID,
        shipment_id: UUID,
        actor: User,
        body: str,
        audit_ctx: AuditContext,
        is_internal: bool = True,
        skip_commit: bool = False,
    ) -> DispatchNote:
        await self._get_shipment(tenant_id, shipment_id)
        row = DispatchNote(
            id=uuid4(),
            tenant_id=tenant_id,
            shipment_id=shipment_id,
            author_user_id=actor.id,
            body=body.strip(),
            is_internal=is_internal,
        )
        self._db.add(row)
        await self._db.flush()
        await self._record_activity(
            tenant_id=tenant_id,
            activity_type=DispatchActivityType.NOTE_ADDED,
            actor=actor,
            audit_event=AuditEvent.DISPATCH_NOTE_ADDED,
            audit_ctx=audit_ctx,
            shipment_id=shipment_id,
            details={"note_id": str(row.id)},
        )
        if not skip_commit:
            await self._db.commit()
        return row

    async def list_notes(
        self, tenant_id: UUID, shipment_id: UUID
    ) -> list[dict[str, Any]]:
        await self._get_shipment(tenant_id, shipment_id)
        rows = (
            await self._db.scalars(
                select(DispatchNote)
                .where(
                    DispatchNote.tenant_id == tenant_id,
                    DispatchNote.shipment_id == shipment_id,
                )
                .order_by(DispatchNote.created_at.desc())
            )
        ).all()
        return [
            {
                "id": str(n.id),
                "shipment_id": str(n.shipment_id),
                "author_user_id": str(n.author_user_id) if n.author_user_id else None,
                "body": n.body,
                "is_internal": n.is_internal,
                "created_at": n.created_at.isoformat(),
            }
            for n in rows
        ]

    async def create_escalation(
        self,
        *,
        tenant_id: UUID,
        actor: User,
        shipment_id: UUID,
        reason: str,
        priority: DispatchEscalationPriority,
        assigned_to_user_id: Optional[UUID],
        audit_ctx: AuditContext,
    ) -> DispatchEscalation:
        await self._get_shipment(tenant_id, shipment_id)
        row = DispatchEscalation(
            id=uuid4(),
            tenant_id=tenant_id,
            shipment_id=shipment_id,
            created_by_user_id=actor.id,
            assigned_to_user_id=assigned_to_user_id,
            priority=priority,
            status=DispatchEscalationStatus.OPEN,
            reason=reason.strip(),
        )
        self._db.add(row)
        await self._db.flush()
        await self._record_activity(
            tenant_id=tenant_id,
            activity_type=DispatchActivityType.ESCALATION_CREATED,
            actor=actor,
            audit_event=AuditEvent.DISPATCH_ESCALATION_CREATED,
            audit_ctx=audit_ctx,
            shipment_id=shipment_id,
            details={"escalation_id": str(row.id), "priority": priority.value},
        )
        await self._db.commit()
        event = create_dispatch_escalation_event(
            str(row.id),
            str(shipment_id),
            str(tenant_id),
            action="created",
            priority=priority.value,
            status=row.status.value,
        )
        await self._publish(event)
        return row

    async def update_escalation(
        self,
        *,
        tenant_id: UUID,
        escalation_id: UUID,
        actor: User,
        audit_ctx: AuditContext,
        status: Optional[DispatchEscalationStatus] = None,
        priority: Optional[DispatchEscalationPriority] = None,
        assigned_to_user_id: Optional[UUID] = None,
        resolution_notes: Optional[str] = None,
    ) -> DispatchEscalation:
        row = await self._db.scalar(
            select(DispatchEscalation).where(
                DispatchEscalation.id == escalation_id,
                DispatchEscalation.tenant_id == tenant_id,
            )
        )
        if not row:
            raise HTTPException(status_code=404, detail="Escalation not found")
        if status:
            row.status = status
            if status == DispatchEscalationStatus.RESOLVED:
                row.resolved_at = datetime.now(timezone.utc)
                row.resolved_by_user_id = actor.id
        if priority:
            row.priority = priority
        if assigned_to_user_id is not None:
            row.assigned_to_user_id = assigned_to_user_id
        if resolution_notes is not None:
            row.resolution_notes = resolution_notes
        await self._db.flush()
        await self._record_activity(
            tenant_id=tenant_id,
            activity_type=DispatchActivityType.ESCALATION_UPDATED,
            actor=actor,
            audit_event=AuditEvent.DISPATCH_ESCALATION_UPDATED,
            audit_ctx=audit_ctx,
            shipment_id=row.shipment_id,
            details={"escalation_id": str(row.id), "status": row.status.value},
        )
        await self._db.commit()
        event = create_dispatch_escalation_event(
            str(row.id),
            str(row.shipment_id),
            str(tenant_id),
            action="updated",
            priority=row.priority.value,
            status=row.status.value,
        )
        await self._publish(event)
        return row

    async def list_escalations(
        self,
        tenant_id: UUID,
        status_filter: Optional[DispatchEscalationStatus] = None,
    ) -> list[dict[str, Any]]:
        clauses = [DispatchEscalation.tenant_id == tenant_id]
        if status_filter:
            clauses.append(DispatchEscalation.status == status_filter)
        rows = (
            await self._db.scalars(
                select(DispatchEscalation)
                .where(*clauses)
                .order_by(DispatchEscalation.created_at.desc())
            )
        ).all()
        result = []
        for esc in rows:
            shipment = await self._db.get(Shipment, esc.shipment_id)
            result.append(
                {
                    "id": str(esc.id),
                    "shipment_id": str(esc.shipment_id),
                    "tracking_number": shipment.tracking_number if shipment else None,
                    "status": esc.status.value,
                    "priority": esc.priority.value,
                    "reason": esc.reason,
                    "resolution_notes": esc.resolution_notes,
                    "created_by_user_id": str(esc.created_by_user_id)
                    if esc.created_by_user_id
                    else None,
                    "assigned_to_user_id": str(esc.assigned_to_user_id)
                    if esc.assigned_to_user_id
                    else None,
                    "resolved_at": esc.resolved_at.isoformat() if esc.resolved_at else None,
                    "created_at": esc.created_at.isoformat(),
                }
            )
        return result

    async def handle_delay(
        self,
        *,
        tenant_id: UUID,
        shipment_id: UUID,
        actor: User,
        audit_ctx: AuditContext,
        action: str,
        note: Optional[str] = None,
        driver_id: Optional[UUID] = None,
        escalation_reason: Optional[str] = None,
    ) -> dict[str, Any]:
        shipment = await self._get_shipment(tenant_id, shipment_id)
        result: dict[str, Any] = {"action": action, "shipment_id": str(shipment_id)}
        if action == "note" and note:
            note_row = await self.add_note(
                tenant_id=tenant_id,
                shipment_id=shipment_id,
                actor=actor,
                body=note,
                audit_ctx=audit_ctx,
                skip_commit=True,
            )
            result["note_id"] = str(note_row.id)
        elif action == "reassign" and driver_id:
            updated = await self.reassign_driver(
                tenant_id=tenant_id,
                shipment_id=shipment_id,
                driver_id=driver_id,
                actor=actor,
                audit_ctx=audit_ctx,
                note=note,
            )
            result["driver_id"] = str(updated.driver_id)
        elif action == "escalate":
            esc = await self.create_escalation(
                tenant_id=tenant_id,
                actor=actor,
                shipment_id=shipment_id,
                reason=escalation_reason or note or "Delayed shipment escalation",
                priority=DispatchEscalationPriority.HIGH,
                assigned_to_user_id=None,
                audit_ctx=audit_ctx,
            )
            result["escalation_id"] = str(esc.id)
        elif action == "resolve":
            if shipment.status != ShipmentStatus.DELAYED:
                shipment.status = ShipmentStatus.IN_TRANSIT
            if note:
                await self.add_note(
                    tenant_id=tenant_id,
                    shipment_id=shipment_id,
                    actor=actor,
                    body=note,
                    audit_ctx=audit_ctx,
                    skip_commit=True,
                )
        elif action == "retry":
            shipment.status = ShipmentStatus.IN_TRANSIT
            retry_note = note or "Second delivery attempt initiated by dispatch"
            await self.add_note(
                tenant_id=tenant_id,
                shipment_id=shipment_id,
                actor=actor,
                body=retry_note,
                audit_ctx=audit_ctx,
                skip_commit=True,
            )
            result["retry_attempt"] = 2
        else:
            raise HTTPException(status_code=400, detail="Invalid delay action")
        await self._record_activity(
            tenant_id=tenant_id,
            activity_type=DispatchActivityType.DELAY_HANDLED,
            actor=actor,
            audit_event=AuditEvent.DISPATCH_DELAY_HANDLED,
            audit_ctx=audit_ctx,
            shipment_id=shipment_id,
            details=result,
        )
        await self._db.commit()
        await self._publish_queue_update(tenant_id)
        return result

    async def list_activity(
        self,
        tenant_id: UUID,
        *,
        shipment_id: Optional[UUID] = None,
        limit: int = 50,
    ) -> list[dict[str, Any]]:
        clauses = [DispatchActivity.tenant_id == tenant_id]
        if shipment_id:
            clauses.append(DispatchActivity.shipment_id == shipment_id)

        rows = (
            await self._db.scalars(
                select(DispatchActivity)
                .where(*clauses)
                .order_by(DispatchActivity.created_at.desc())
                .limit(limit)
            )
        ).all()
        return [
            {
                "id": str(row.id),
                "activity_type": row.activity_type.value,
                "shipment_id": str(row.shipment_id) if row.shipment_id else None,
                "actor_user_id": str(row.actor_user_id) if row.actor_user_id else None,
                "details": row.details or {},
                "created_at": row.created_at.isoformat(),
            }
            for row in rows
        ]

    async def record_manager_shipment_change(
        self,
        *,
        tenant_id: UUID,
        shipment_id: UUID,
        actor: User,
        audit_ctx: AuditContext,
        action: str,
        details: Optional[dict[str, Any]] = None,
    ) -> None:
        # Reuse DELAY_HANDLED as generic dispatch ops timeline event
        # without introducing a new DB enum migration.
        await self._record_activity(
            tenant_id=tenant_id,
            activity_type=DispatchActivityType.DELAY_HANDLED,
            actor=actor,
            audit_event=AuditEvent.DISPATCH_DELAY_HANDLED,
            audit_ctx=audit_ctx,
            shipment_id=shipment_id,
            details={"action": action, **(details or {})},
        )
        await self._db.commit()
        await self._publish_queue_update(tenant_id)

    async def publish_route_conflicts(self, tenant_id: UUID) -> None:
        data = await self.route_conflicts(tenant_id)
        for conflict in data["conflicts"]:
            event = create_route_conflict_event(str(tenant_id), conflict)
            await self._publish(event)
