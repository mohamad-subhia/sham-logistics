"""Tenant-scoped warehouse CRUD and metrics."""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Optional
from uuid import UUID, uuid4

from sqlalchemy import and_, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.shipment import Shipment, ShipmentStatus
from app.models.warehouse import Warehouse

logger = logging.getLogger(__name__)

_ACTIVE_SHIPMENT_STATUSES = (
    ShipmentStatus.CREATED,
    ShipmentStatus.ASSIGNED,
    ShipmentStatus.PICKED_UP,
    ShipmentStatus.IN_TRANSIT,
    ShipmentStatus.DELAYED,
)

_INBOUND_STATUSES = (
    ShipmentStatus.CREATED,
    ShipmentStatus.ASSIGNED,
    ShipmentStatus.PICKED_UP,
)

_OUTBOUND_STATUSES = (
    ShipmentStatus.IN_TRANSIT,
    ShipmentStatus.DELAYED,
)


class WarehouseHasActiveShipmentsError(Exception):
    """Raised when deactivating a warehouse with in-flight shipments."""


class WarehouseService:
    def __init__(self, db: AsyncSession):
        self.db = db

    def _base_filters(self, tenant_id: UUID, *, active_only: bool = False) -> list:
        clauses = [
            Warehouse.tenant_id == tenant_id,
            Warehouse.deleted_at.is_(None),
        ]
        if active_only:
            clauses.append(Warehouse.is_active.is_(True))
        return clauses

    async def _shipment_counts(
        self, tenant_id: UUID, warehouse_ids: list[UUID]
    ) -> dict[UUID, dict[str, int]]:
        if not warehouse_ids:
            return {}
        stmt = (
            select(
                Shipment.warehouse_id,
                func.count().label("total"),
                func.count()
                .filter(Shipment.status.in_(_ACTIVE_SHIPMENT_STATUSES))
                .label("active"),
                func.count()
                .filter(Shipment.status.in_(_INBOUND_STATUSES))
                .label("inbound"),
                func.count()
                .filter(Shipment.status.in_(_OUTBOUND_STATUSES))
                .label("outbound"),
            )
            .where(
                Shipment.tenant_id == tenant_id,
                Shipment.warehouse_id.in_(warehouse_ids),
                Shipment.deleted_at.is_(None),
            )
            .group_by(Shipment.warehouse_id)
        )
        rows = (await self.db.execute(stmt)).all()
        return {
            row.warehouse_id: {
                "shipment_count": int(row.total),
                "active_shipments": int(row.active),
                "inbound_count": int(row.inbound),
                "outbound_count": int(row.outbound),
            }
            for row in rows
        }

    def _to_response(
        self, warehouse: Warehouse, counts: Optional[dict[str, int]] = None
    ) -> dict:
        c = counts or {}
        lat = float(warehouse.latitude) if warehouse.latitude is not None else None
        lng = float(warehouse.longitude) if warehouse.longitude is not None else None
        return {
            "id": warehouse.id,
            "name": warehouse.name,
            "address": warehouse.address,
            "city": warehouse.city,
            "country": warehouse.country,
            "latitude": lat,
            "longitude": lng,
            "capacity": warehouse.capacity,
            "is_active": warehouse.is_active,
            "notes": warehouse.notes,
            "created_at": warehouse.created_at,
            "updated_at": warehouse.updated_at,
            "shipment_count": c.get("shipment_count", 0),
            "active_shipments": c.get("active_shipments", 0),
            "inbound_count": c.get("inbound_count", 0),
            "outbound_count": c.get("outbound_count", 0),
        }

    async def list_warehouses(
        self,
        tenant_id: UUID,
        *,
        skip: int = 0,
        limit: int = 50,
        active_only: bool = False,
    ) -> tuple[list[dict], int]:
        clauses = self._base_filters(tenant_id, active_only=active_only)
        count_stmt = select(func.count()).select_from(Warehouse).where(*clauses)
        total = int((await self.db.execute(count_stmt)).scalar_one())

        stmt = (
            select(Warehouse)
            .where(*clauses)
            .order_by(Warehouse.name.asc())
            .offset(skip)
            .limit(limit)
        )
        warehouses = list((await self.db.execute(stmt)).scalars().all())
        ids = [w.id for w in warehouses]
        counts_map = await self._shipment_counts(tenant_id, ids)
        items = [
            self._to_response(w, counts_map.get(w.id)) for w in warehouses
        ]
        return items, total

    async def get_warehouse(
        self, tenant_id: UUID, warehouse_id: UUID
    ) -> Optional[dict]:
        stmt = select(Warehouse).where(
            Warehouse.id == warehouse_id,
            *self._base_filters(tenant_id),
        )
        warehouse = (await self.db.execute(stmt)).scalar_one_or_none()
        if warehouse is None:
            return None
        counts_map = await self._shipment_counts(tenant_id, [warehouse.id])
        return self._to_response(warehouse, counts_map.get(warehouse.id))

    async def get_active_warehouse(
        self, tenant_id: UUID, warehouse_id: UUID
    ) -> Optional[Warehouse]:
        stmt = select(Warehouse).where(
            Warehouse.id == warehouse_id,
            Warehouse.tenant_id == tenant_id,
            Warehouse.is_active.is_(True),
            Warehouse.deleted_at.is_(None),
        )
        return (await self.db.execute(stmt)).scalar_one_or_none()

    async def create_warehouse(
        self, tenant_id: UUID, payload: dict
    ) -> dict:
        warehouse = Warehouse(
            id=uuid4(),
            tenant_id=tenant_id,
            name=payload["name"],
            address=payload.get("address"),
            city=payload.get("city"),
            country=payload.get("country"),
            latitude=payload.get("latitude"),
            longitude=payload.get("longitude"),
            capacity=payload.get("capacity"),
            is_active=payload.get("is_active", True),
            notes=payload.get("notes"),
        )
        self.db.add(warehouse)
        await self.db.flush()
        await self.db.refresh(warehouse)
        return self._to_response(warehouse)

    async def update_warehouse(
        self, tenant_id: UUID, warehouse_id: UUID, payload: dict
    ) -> Optional[dict]:
        stmt = select(Warehouse).where(
            Warehouse.id == warehouse_id,
            *self._base_filters(tenant_id),
        )
        warehouse = (await self.db.execute(stmt)).scalar_one_or_none()
        if warehouse is None:
            return None
        for key, value in payload.items():
            setattr(warehouse, key, value)
        await self.db.flush()
        await self.db.refresh(warehouse)
        counts_map = await self._shipment_counts(tenant_id, [warehouse.id])
        return self._to_response(warehouse, counts_map.get(warehouse.id))

    async def count_active_shipments(
        self, tenant_id: UUID, warehouse_id: UUID
    ) -> int:
        stmt = (
            select(func.count())
            .select_from(Shipment)
            .where(
                Shipment.tenant_id == tenant_id,
                Shipment.warehouse_id == warehouse_id,
                Shipment.status.in_(_ACTIVE_SHIPMENT_STATUSES),
                Shipment.deleted_at.is_(None),
            )
        )
        return int((await self.db.execute(stmt)).scalar_one())

    async def deactivate_warehouse(
        self, tenant_id: UUID, warehouse_id: UUID
    ) -> Optional[dict]:
        stmt = select(Warehouse).where(
            Warehouse.id == warehouse_id,
            *self._base_filters(tenant_id),
        )
        warehouse = (await self.db.execute(stmt)).scalar_one_or_none()
        if warehouse is None:
            return None
        active = await self.count_active_shipments(tenant_id, warehouse_id)
        if active > 0:
            raise WarehouseHasActiveShipmentsError(active)
        warehouse.is_active = False
        await self.db.flush()
        await self.db.refresh(warehouse)
        counts_map = await self._shipment_counts(tenant_id, [warehouse.id])
        return self._to_response(warehouse, counts_map.get(warehouse.id))

    async def warehouse_metrics(self, tenant_id: UUID) -> dict[str, int]:
        wh_clauses = self._base_filters(tenant_id)
        wh_total = int(
            (await self.db.execute(
                select(func.count()).select_from(Warehouse).where(*wh_clauses)
            )).scalar_one()
        )
        wh_active = int(
            (await self.db.execute(
                select(func.count())
                .select_from(Warehouse)
                .where(*self._base_filters(tenant_id, active_only=True))
            )).scalar_one()
        )

        ship_base = [
            Shipment.tenant_id == tenant_id,
            Shipment.warehouse_id.isnot(None),
            Shipment.deleted_at.is_(None),
        ]
        assigned = int(
            (await self.db.execute(
                select(func.count()).select_from(Shipment).where(*ship_base)
            )).scalar_one()
        )

        async def _status_count(statuses: tuple) -> int:
            return int(
                (await self.db.execute(
                    select(func.count())
                    .select_from(Shipment)
                    .where(*ship_base, Shipment.status.in_(statuses))
                )).scalar_one()
            )

        pending_pickup = await _status_count(
            (ShipmentStatus.CREATED, ShipmentStatus.ASSIGNED)
        )
        in_transit = await _status_count((ShipmentStatus.IN_TRANSIT,))
        delayed = await _status_count((ShipmentStatus.DELAYED,))

        return {
            "total": wh_total,
            "active": wh_active,
            "inactive": wh_total - wh_active,
            "assigned_shipments": assigned,
            "pending_pickup": pending_pickup,
            "in_transit": in_transit,
            "delayed": delayed,
        }
