"""Warehouse operational workflows (Phase 13)."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Optional
from uuid import UUID, uuid4

from fastapi import HTTPException, status
from sqlalchemy import and_, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.audit.events import AuditEvent
from app.models.shipment import Shipment, ShipmentStatus
from app.models.user import User, UserRole
from app.models.warehouse import Warehouse
from app.models.warehouse_operations import (
    WarehouseActivity,
    WarehouseActivityType,
    WarehouseTask,
    WarehouseTaskStatus,
    WarehouseTaskType,
    WarehouseTransfer,
    WarehouseTransferStatus,
)
from app.services.audit_logger_service import AuditLoggerService
from app.services.audit_service import AuditContext

_INBOUND = (ShipmentStatus.CREATED, ShipmentStatus.ASSIGNED, ShipmentStatus.PICKED_UP)
_OUTBOUND = (ShipmentStatus.IN_TRANSIT, ShipmentStatus.DELAYED)
_STAFF_ROLES = (UserRole.WAREHOUSE_STAFF, UserRole.WAREHOUSE_MANAGER)


class WarehouseOperationsService:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db
        self._audit = AuditLoggerService(db)

    async def _get_warehouse(self, tenant_id: UUID, warehouse_id: UUID) -> Warehouse:
        wh = await self._db.scalar(
            select(Warehouse).where(
                Warehouse.id == warehouse_id,
                Warehouse.tenant_id == tenant_id,
                Warehouse.deleted_at.is_(None),
                Warehouse.is_active.is_(True),
            )
        )
        if not wh:
            raise HTTPException(status_code=404, detail="Warehouse not found")
        return wh

    async def _get_shipment_at_warehouse(
        self,
        tenant_id: UUID,
        shipment_id: UUID,
        warehouse_id: UUID,
    ) -> Shipment:
        shipment = await self._db.scalar(
            select(Shipment).where(
                Shipment.id == shipment_id,
                Shipment.tenant_id == tenant_id,
                Shipment.deleted_at.is_(None),
            )
        )
        if not shipment:
            raise HTTPException(status_code=404, detail="Shipment not found")
        if shipment.warehouse_id != warehouse_id:
            raise HTTPException(
                status_code=400,
                detail="Shipment is not assigned to this warehouse",
            )
        return shipment

    async def _lookup_shipment(
        self, tenant_id: UUID, tracking_number: str
    ) -> Optional[Shipment]:
        tn = tracking_number.strip()
        return await self._db.scalar(
            select(Shipment).where(
                Shipment.tenant_id == tenant_id,
                Shipment.tracking_number == tn,
                Shipment.deleted_at.is_(None),
            )
        )

    async def _record_activity(
        self,
        *,
        tenant_id: UUID,
        warehouse_id: UUID,
        activity_type: WarehouseActivityType,
        actor: User,
        audit_event: AuditEvent,
        audit_ctx: AuditContext,
        shipment_id: Optional[UUID] = None,
        task_id: Optional[UUID] = None,
        transfer_id: Optional[UUID] = None,
        scan_code: Optional[str] = None,
        details: Optional[dict[str, Any]] = None,
    ) -> WarehouseActivity:
        row = WarehouseActivity(
            id=uuid4(),
            tenant_id=tenant_id,
            warehouse_id=warehouse_id,
            activity_type=activity_type,
            shipment_id=shipment_id,
            task_id=task_id,
            transfer_id=transfer_id,
            actor_user_id=actor.id,
            scan_code=scan_code,
            details=details or {},
        )
        self._db.add(row)
        await self._db.flush()
        await self._audit.log_warehouse_event(
            audit_event,
            warehouse_id=warehouse_id,
            tenant_id=tenant_id,
            new_values={
                "activity_type": activity_type.value,
                "shipment_id": str(shipment_id) if shipment_id else None,
                "scan_code": scan_code,
                **(details or {}),
            },
            audit_ctx=audit_ctx,
        )
        return row

    def _serialize_task(self, task: WarehouseTask) -> dict[str, Any]:
        return {
            "id": str(task.id),
            "warehouse_id": str(task.warehouse_id),
            "shipment_id": str(task.shipment_id) if task.shipment_id else None,
            "task_type": task.task_type.value,
            "status": task.status.value,
            "priority": task.priority,
            "title": task.title,
            "notes": task.notes,
            "assigned_to_user_id": str(task.assigned_to_user_id)
            if task.assigned_to_user_id
            else None,
            "due_at": task.due_at.isoformat() if task.due_at else None,
            "completed_at": task.completed_at.isoformat() if task.completed_at else None,
            "created_at": task.created_at.isoformat(),
        }

    async def list_tasks(
        self,
        tenant_id: UUID,
        *,
        warehouse_id: Optional[UUID] = None,
        assigned_to: Optional[UUID] = None,
        status_filter: Optional[WarehouseTaskStatus] = None,
        limit: int = 100,
    ) -> list[dict[str, Any]]:
        clauses = [WarehouseTask.tenant_id == tenant_id]
        if warehouse_id:
            clauses.append(WarehouseTask.warehouse_id == warehouse_id)
        if assigned_to:
            clauses.append(WarehouseTask.assigned_to_user_id == assigned_to)
        if status_filter:
            clauses.append(WarehouseTask.status == status_filter)
        rows = (
            await self._db.scalars(
                select(WarehouseTask)
                .where(*clauses)
                .order_by(WarehouseTask.priority.desc(), WarehouseTask.created_at.asc())
                .limit(limit)
            )
        ).all()
        return [self._serialize_task(t) for t in rows]

    async def create_task(
        self,
        *,
        tenant_id: UUID,
        warehouse_id: UUID,
        task_type: WarehouseTaskType,
        title: str,
        actor: User,
        audit_ctx: AuditContext,
        shipment_id: Optional[UUID] = None,
        assigned_to_user_id: Optional[UUID] = None,
        notes: Optional[str] = None,
        priority: int = 0,
    ) -> dict[str, Any]:
        await self._get_warehouse(tenant_id, warehouse_id)
        if shipment_id:
            await self._get_shipment_at_warehouse(tenant_id, shipment_id, warehouse_id)

        task = WarehouseTask(
            id=uuid4(),
            tenant_id=tenant_id,
            warehouse_id=warehouse_id,
            shipment_id=shipment_id,
            task_type=task_type,
            status=WarehouseTaskStatus.PENDING,
            title=title,
            notes=notes,
            priority=priority,
            assigned_to_user_id=assigned_to_user_id,
            created_by_user_id=actor.id,
        )
        self._db.add(task)
        await self._db.flush()
        await self._audit.log_warehouse_event(
            AuditEvent.WAREHOUSE_TASK_CREATED,
            warehouse_id=warehouse_id,
            tenant_id=tenant_id,
            new_values={"task_id": str(task.id), "task_type": task_type.value, "title": title},
            audit_ctx=audit_ctx,
        )
        return self._serialize_task(task)

    async def update_task_status(
        self,
        *,
        tenant_id: UUID,
        task_id: UUID,
        new_status: WarehouseTaskStatus,
        actor: User,
        audit_ctx: AuditContext,
    ) -> dict[str, Any]:
        task = await self._db.scalar(
            select(WarehouseTask).where(
                WarehouseTask.id == task_id,
                WarehouseTask.tenant_id == tenant_id,
            )
        )
        if not task:
            raise HTTPException(status_code=404, detail="Task not found")
        old = task.status
        task.status = new_status
        if new_status == WarehouseTaskStatus.COMPLETED:
            task.completed_at = datetime.now(timezone.utc)
            await self._audit.log_warehouse_event(
                AuditEvent.WAREHOUSE_TASK_COMPLETED,
                warehouse_id=task.warehouse_id,
                tenant_id=tenant_id,
                old_values={"status": old.value},
                new_values={"status": new_status.value, "task_id": str(task.id)},
                audit_ctx=audit_ctx,
            )
        await self._db.flush()
        return self._serialize_task(task)

    async def receive_shipment(
        self,
        *,
        tenant_id: UUID,
        warehouse_id: UUID,
        shipment_id: UUID,
        actor: User,
        audit_ctx: AuditContext,
        notes: Optional[str] = None,
    ) -> dict[str, Any]:
        await self._get_warehouse(tenant_id, warehouse_id)
        shipment = await self._get_shipment_at_warehouse(tenant_id, shipment_id, warehouse_id)
        if shipment.status not in (ShipmentStatus.CREATED, ShipmentStatus.ASSIGNED):
            raise HTTPException(
                status_code=400,
                detail=f"Cannot receive shipment in status {shipment.status.value}",
            )
        old_status = shipment.status
        shipment.status = ShipmentStatus.PICKED_UP
        shipment.pickup_time = datetime.now(timezone.utc)
        await self._record_activity(
            tenant_id=tenant_id,
            warehouse_id=warehouse_id,
            activity_type=WarehouseActivityType.RECEIVE,
            actor=actor,
            audit_event=AuditEvent.WAREHOUSE_RECEIVE,
            audit_ctx=audit_ctx,
            shipment_id=shipment.id,
            details={"old_status": old_status.value, "notes": notes},
        )
        return {"shipment_id": str(shipment.id), "status": shipment.status.value}

    async def move_to_storage(
        self,
        *,
        tenant_id: UUID,
        warehouse_id: UUID,
        shipment_id: UUID,
        actor: User,
        audit_ctx: AuditContext,
        location_code: Optional[str] = None,
    ) -> dict[str, Any]:
        shipment = await self._get_shipment_at_warehouse(tenant_id, shipment_id, warehouse_id)
        await self._record_activity(
            tenant_id=tenant_id,
            warehouse_id=warehouse_id,
            activity_type=WarehouseActivityType.MOVE_TO_STORAGE,
            actor=actor,
            audit_event=AuditEvent.WAREHOUSE_MOVE_TO_STORAGE,
            audit_ctx=audit_ctx,
            shipment_id=shipment.id,
            details={"location_code": location_code},
        )
        return {"shipment_id": str(shipment.id), "location_code": location_code}

    async def prepare_dispatch(
        self,
        *,
        tenant_id: UUID,
        warehouse_id: UUID,
        shipment_id: UUID,
        actor: User,
        audit_ctx: AuditContext,
        notes: Optional[str] = None,
    ) -> dict[str, Any]:
        shipment = await self._get_shipment_at_warehouse(tenant_id, shipment_id, warehouse_id)
        if shipment.status not in (ShipmentStatus.PICKED_UP, ShipmentStatus.ASSIGNED):
            raise HTTPException(status_code=400, detail="Shipment not ready for dispatch prep")
        await self._record_activity(
            tenant_id=tenant_id,
            warehouse_id=warehouse_id,
            activity_type=WarehouseActivityType.PREPARE_DISPATCH,
            actor=actor,
            audit_event=AuditEvent.WAREHOUSE_PREPARE_DISPATCH,
            audit_ctx=audit_ctx,
            shipment_id=shipment.id,
            details={"notes": notes},
        )
        return {"shipment_id": str(shipment.id), "ready_for_dispatch": True}

    async def load_vehicle(
        self,
        *,
        tenant_id: UUID,
        warehouse_id: UUID,
        shipment_id: UUID,
        actor: User,
        audit_ctx: AuditContext,
        vehicle_id: Optional[str] = None,
    ) -> dict[str, Any]:
        shipment = await self._get_shipment_at_warehouse(tenant_id, shipment_id, warehouse_id)
        if shipment.status not in (ShipmentStatus.PICKED_UP, ShipmentStatus.ASSIGNED):
            raise HTTPException(status_code=400, detail="Shipment not ready to load")
        old = shipment.status
        shipment.status = ShipmentStatus.IN_TRANSIT
        await self._record_activity(
            tenant_id=tenant_id,
            warehouse_id=warehouse_id,
            activity_type=WarehouseActivityType.LOAD_VEHICLE,
            actor=actor,
            audit_event=AuditEvent.WAREHOUSE_LOAD_VEHICLE,
            audit_ctx=audit_ctx,
            shipment_id=shipment.id,
            details={"old_status": old.value, "vehicle_id": vehicle_id},
        )
        return {"shipment_id": str(shipment.id), "status": shipment.status.value}

    async def create_transfer(
        self,
        *,
        tenant_id: UUID,
        source_warehouse_id: UUID,
        destination_warehouse_id: UUID,
        shipment_id: UUID,
        actor: User,
        audit_ctx: AuditContext,
        notes: Optional[str] = None,
    ) -> dict[str, Any]:
        if source_warehouse_id == destination_warehouse_id:
            raise HTTPException(status_code=400, detail="Source and destination must differ")
        await self._get_warehouse(tenant_id, source_warehouse_id)
        await self._get_warehouse(tenant_id, destination_warehouse_id)
        shipment = await self._get_shipment_at_warehouse(
            tenant_id, shipment_id, source_warehouse_id
        )

        transfer = WarehouseTransfer(
            id=uuid4(),
            tenant_id=tenant_id,
            source_warehouse_id=source_warehouse_id,
            destination_warehouse_id=destination_warehouse_id,
            shipment_id=shipment.id,
            status=WarehouseTransferStatus.IN_TRANSIT,
            initiated_by_user_id=actor.id,
            notes=notes,
        )
        self._db.add(transfer)
        shipment.warehouse_id = destination_warehouse_id
        await self._db.flush()

        await self._record_activity(
            tenant_id=tenant_id,
            warehouse_id=source_warehouse_id,
            activity_type=WarehouseActivityType.TRANSFER,
            actor=actor,
            audit_event=AuditEvent.WAREHOUSE_TRANSFER,
            audit_ctx=audit_ctx,
            shipment_id=shipment.id,
            transfer_id=transfer.id,
            details={
                "destination_warehouse_id": str(destination_warehouse_id),
                "notes": notes,
            },
        )
        return {
            "transfer_id": str(transfer.id),
            "status": transfer.status.value,
            "shipment_id": str(shipment.id),
        }

    async def complete_transfer(
        self,
        *,
        tenant_id: UUID,
        transfer_id: UUID,
        actor: User,
        audit_ctx: AuditContext,
    ) -> dict[str, Any]:
        transfer = await self._db.scalar(
            select(WarehouseTransfer).where(
                WarehouseTransfer.id == transfer_id,
                WarehouseTransfer.tenant_id == tenant_id,
            )
        )
        if not transfer:
            raise HTTPException(status_code=404, detail="Transfer not found")
        transfer.status = WarehouseTransferStatus.COMPLETED
        transfer.completed_by_user_id = actor.id
        transfer.completed_at = datetime.now(timezone.utc)
        await self._record_activity(
            tenant_id=tenant_id,
            warehouse_id=transfer.destination_warehouse_id,
            activity_type=WarehouseActivityType.TRANSFER,
            actor=actor,
            audit_event=AuditEvent.WAREHOUSE_TRANSFER,
            audit_ctx=audit_ctx,
            shipment_id=transfer.shipment_id,
            transfer_id=transfer.id,
            details={"completed": True},
        )
        return {"transfer_id": str(transfer.id), "status": transfer.status.value}

    async def scan_lookup(
        self,
        tenant_id: UUID,
        tracking_number: str,
        *,
        warehouse_id: Optional[UUID] = None,
    ) -> dict[str, Any]:
        shipment = await self._lookup_shipment(tenant_id, tracking_number)
        if not shipment:
            raise HTTPException(status_code=404, detail="Shipment not found for scan code")
        if warehouse_id and shipment.warehouse_id != warehouse_id:
            raise HTTPException(
                status_code=400,
                detail="Shipment belongs to a different warehouse",
            )
        wh_name = None
        if shipment.warehouse_id:
            wh = await self._db.get(Warehouse, shipment.warehouse_id)
            wh_name = wh.name if wh else None
        return {
            "shipment_id": str(shipment.id),
            "tracking_number": shipment.tracking_number,
            "status": shipment.status.value,
            "warehouse_id": str(shipment.warehouse_id) if shipment.warehouse_id else None,
            "warehouse_name": wh_name,
            "description": shipment.description,
            "is_urgent": shipment.is_urgent,
        }

    async def scan_verify(
        self,
        *,
        tenant_id: UUID,
        warehouse_id: UUID,
        tracking_number: str,
        actor: User,
        audit_ctx: AuditContext,
    ) -> dict[str, Any]:
        await self._get_warehouse(tenant_id, warehouse_id)
        info = await self.scan_lookup(tenant_id, tracking_number, warehouse_id=warehouse_id)
        await self._record_activity(
            tenant_id=tenant_id,
            warehouse_id=warehouse_id,
            activity_type=WarehouseActivityType.VERIFY,
            actor=actor,
            audit_event=AuditEvent.WAREHOUSE_VERIFY,
            audit_ctx=audit_ctx,
            shipment_id=UUID(info["shipment_id"]),
            scan_code=tracking_number.strip(),
            details={"verified": True},
        )
        return {**info, "verified": True}

    async def scan_record(
        self,
        *,
        tenant_id: UUID,
        warehouse_id: UUID,
        tracking_number: str,
        actor: User,
        audit_ctx: AuditContext,
    ) -> dict[str, Any]:
        await self._get_warehouse(tenant_id, warehouse_id)
        info = await self.scan_lookup(tenant_id, tracking_number)
        await self._record_activity(
            tenant_id=tenant_id,
            warehouse_id=warehouse_id,
            activity_type=WarehouseActivityType.SCAN,
            actor=actor,
            audit_event=AuditEvent.WAREHOUSE_SCAN,
            audit_ctx=audit_ctx,
            shipment_id=UUID(info["shipment_id"]),
            scan_code=tracking_number.strip(),
        )
        return info

    async def _shipment_counts(self, tenant_id: UUID, warehouse_id: UUID) -> dict[str, int]:
        base = [
            Shipment.tenant_id == tenant_id,
            Shipment.warehouse_id == warehouse_id,
            Shipment.deleted_at.is_(None),
        ]

        async def count_statuses(statuses: tuple) -> int:
            return int(
                await self._db.scalar(
                    select(func.count()).select_from(Shipment).where(*base, Shipment.status.in_(statuses))
                )
                or 0
            )

        return {
            "inbound": await count_statuses(_INBOUND),
            "outbound": await count_statuses(_OUTBOUND),
            "delayed": await count_statuses((ShipmentStatus.DELAYED,)),
            "total": int(
                await self._db.scalar(select(func.count()).select_from(Shipment).where(*base)) or 0
            ),
        }

    async def manager_dashboard(
        self, tenant_id: UUID, warehouse_id: Optional[UUID] = None
    ) -> dict[str, Any]:
        wh_clauses = [
            Warehouse.tenant_id == tenant_id,
            Warehouse.deleted_at.is_(None),
            Warehouse.is_active.is_(True),
        ]
        if warehouse_id:
            wh_clauses.append(Warehouse.id == warehouse_id)

        warehouses = (await self._db.scalars(select(Warehouse).where(*wh_clauses))).all()
        wh_ids = [w.id for w in warehouses]

        inbound = outbound = delayed = total_shipments = 0
        capacity_used = 0
        capacity_total = 0
        warehouse_summaries = []

        for wh in warehouses:
            counts = await self._shipment_counts(tenant_id, wh.id)
            inbound += counts["inbound"]
            outbound += counts["outbound"]
            delayed += counts["delayed"]
            total_shipments += counts["total"]
            used = counts["total"]
            capacity_used += used
            cap = wh.capacity or 0
            capacity_total += cap
            utilization = round(used / cap * 100, 1) if cap > 0 else None
            warehouse_summaries.append(
                {
                    "id": str(wh.id),
                    "name": wh.name,
                    **counts,
                    "capacity": cap,
                    "utilization_pct": utilization,
                }
            )

        staff_count = int(
            await self._db.scalar(
                select(func.count())
                .select_from(User)
                .where(
                    User.tenant_id == tenant_id,
                    User.role.in_(_STAFF_ROLES),
                    User.is_active.is_(True),
                )
            )
            or 0
        )

        pending_tasks = 0
        if wh_ids:
            pending_tasks = int(
                await self._db.scalar(
                    select(func.count())
                    .select_from(WarehouseTask)
                    .where(
                        WarehouseTask.tenant_id == tenant_id,
                        WarehouseTask.status.in_(
                            (WarehouseTaskStatus.PENDING, WarehouseTaskStatus.IN_PROGRESS)
                        ),
                        WarehouseTask.warehouse_id.in_(wh_ids),
                    )
                )
                or 0
            )

        alerts = []
        if delayed > 0:
            alerts.append({"type": "delayed", "count": delayed, "severity": "warning"})
        if pending_tasks > 5:
            alerts.append({"type": "tasks_backlog", "count": pending_tasks, "severity": "info"})
        for ws in warehouse_summaries:
            if ws.get("utilization_pct") and ws["utilization_pct"] > 90:
                alerts.append(
                    {
                        "type": "capacity",
                        "warehouse_id": ws["id"],
                        "utilization_pct": ws["utilization_pct"],
                        "severity": "danger",
                    }
                )

        return {
            "inbound_shipments": inbound,
            "outbound_shipments": outbound,
            "delayed_shipments": delayed,
            "total_shipments": total_shipments,
            "capacity_used": capacity_used,
            "capacity_total": capacity_total,
            "assigned_staff": staff_count,
            "pending_tasks": pending_tasks,
            "warehouses": warehouse_summaries,
            "alerts": alerts,
        }

    async def staff_dashboard(self, tenant_id: UUID, user: User) -> dict[str, Any]:
        tasks = await self.list_tasks(
            tenant_id,
            assigned_to=user.id,
            status_filter=None,
            limit=50,
        )
        open_tasks = [t for t in tasks if t["status"] in ("pending", "in_progress")]
        return {
            "assigned_tasks": open_tasks,
            "task_count": len(open_tasks),
        }

    async def warehouse_analytics(
        self, tenant_id: UUID, warehouse_id: UUID
    ) -> dict[str, Any]:
        wh = await self._get_warehouse(tenant_id, warehouse_id)
        counts = await self._shipment_counts(tenant_id, warehouse_id)
        activity_count = int(
            await self._db.scalar(
                select(func.count())
                .select_from(WarehouseActivity)
                .where(
                    WarehouseActivity.tenant_id == tenant_id,
                    WarehouseActivity.warehouse_id == warehouse_id,
                )
            )
            or 0
        )
        cap = wh.capacity or 0
        return {
            "warehouse_id": str(warehouse_id),
            "name": wh.name,
            **counts,
            "capacity": cap,
            "utilization_pct": round(counts["total"] / cap * 100, 1) if cap > 0 else None,
            "activity_count": activity_count,
        }

    async def list_warehouse_shipments(
        self,
        tenant_id: UUID,
        warehouse_id: UUID,
        *,
        direction: Optional[str] = None,
        limit: int = 50,
    ) -> list[dict[str, Any]]:
        await self._get_warehouse(tenant_id, warehouse_id)
        clauses = [
            Shipment.tenant_id == tenant_id,
            Shipment.warehouse_id == warehouse_id,
            Shipment.deleted_at.is_(None),
        ]
        if direction == "inbound":
            clauses.append(Shipment.status.in_(_INBOUND))
        elif direction == "outbound":
            clauses.append(Shipment.status.in_(_OUTBOUND))
        elif direction == "delayed":
            clauses.append(Shipment.status == ShipmentStatus.DELAYED)

        rows = (
            await self._db.scalars(
                select(Shipment).where(*clauses).order_by(Shipment.created_at.desc()).limit(limit)
            )
        ).all()
        return [
            {
                "id": str(s.id),
                "tracking_number": s.tracking_number,
                "status": s.status.value,
                "description": s.description,
                "is_urgent": s.is_urgent,
                "created_at": s.created_at.isoformat(),
            }
            for s in rows
        ]
