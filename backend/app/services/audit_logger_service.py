"""Single audit writing layer — all domain services must use this (Phase 12).

Designed for future event streaming: structured payloads can be forwarded to Kafka
without changing call sites.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any, Optional
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.audit.events import AuditEntityType, AuditEvent, ShipmentAuditEvent
from app.services.audit_service import (
    AuditContext,
    log_dual_audit,
    write_audit_log,
    write_shipment_change_log,
)

logger = logging.getLogger(__name__)


@dataclass
class AuditRecord:
    """Structured audit payload (Kafka-ready)."""

    event: AuditEvent
    entity_type: AuditEntityType
    entity_id: Optional[UUID] = None
    tenant_id: Optional[UUID] = None
    old_values: Optional[dict[str, Any]] = None
    new_values: Optional[dict[str, Any]] = None
    audit_ctx: Optional[AuditContext] = None
    extra: dict[str, Any] = field(default_factory=dict)

    def to_stream_dict(self) -> dict[str, Any]:
        return {
            "event": self.event.value,
            "entity_type": self.entity_type.value,
            "entity_id": str(self.entity_id) if self.entity_id else None,
            "tenant_id": str(self.tenant_id) if self.tenant_id else None,
            "old_values": self.old_values,
            "new_values": self.new_values,
            **self.extra,
        }


class AuditLoggerService:
    """Centralized append-only audit writer."""

    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def _emit(self, record: AuditRecord, *, dual: bool = True) -> None:
        """Persist audit record; failures are logged, never raised."""
        kwargs = dict(
            action=record.event.value,
            entity_type=record.entity_type.value,
            entity_id=record.entity_id,
            tenant_id=record.tenant_id,
            old_values=record.old_values,
            new_values=record.new_values,
            audit_ctx=record.audit_ctx,
        )
        try:
            if dual:
                await log_dual_audit(self._db, **kwargs)
            else:
                await write_audit_log(self._db, **kwargs)
        except Exception as exc:
            logger.warning("audit emit failed (%s): %s", record.event.value, exc)

    async def log_user_event(
        self,
        event: AuditEvent,
        *,
        user_id: UUID,
        tenant_id: Optional[UUID],
        old_values: Optional[dict[str, Any]] = None,
        new_values: Optional[dict[str, Any]] = None,
        audit_ctx: Optional[AuditContext] = None,
    ) -> None:
        await self._emit(
            AuditRecord(
                event=event,
                entity_type=AuditEntityType.USER,
                entity_id=user_id,
                tenant_id=tenant_id,
                old_values=old_values,
                new_values=new_values,
                audit_ctx=audit_ctx,
            )
        )

    async def log_shipment_event(
        self,
        event: AuditEvent,
        *,
        shipment_id: UUID,
        tenant_id: UUID,
        old_values: Optional[dict[str, Any]] = None,
        new_values: Optional[dict[str, Any]] = None,
        audit_ctx: Optional[AuditContext] = None,
        change_type: Optional[ShipmentAuditEvent] = None,
        field_name: Optional[str] = None,
    ) -> None:
        await self._emit(
            AuditRecord(
                event=event,
                entity_type=AuditEntityType.SHIPMENT,
                entity_id=shipment_id,
                tenant_id=tenant_id,
                old_values=old_values,
                new_values=new_values,
                audit_ctx=audit_ctx,
            )
        )
        if change_type is not None:
            try:
                await write_shipment_change_log(
                    self._db,
                    tenant_id=tenant_id,
                    shipment_id=shipment_id,
                    change_type=change_type.value,
                    field_name=field_name,
                    old_values=old_values,
                    new_values=new_values,
                    audit_ctx=audit_ctx,
                )
            except Exception as exc:
                logger.warning(
                    "shipment change log failed (%s): %s", change_type.value, exc
                )

    async def log_security_event(
        self,
        event: AuditEvent,
        *,
        entity_type: AuditEntityType = AuditEntityType.AUTH,
        entity_id: Optional[UUID] = None,
        tenant_id: Optional[UUID] = None,
        old_values: Optional[dict[str, Any]] = None,
        new_values: Optional[dict[str, Any]] = None,
        audit_ctx: Optional[AuditContext] = None,
        dual: bool = False,
    ) -> None:
        await self._emit(
            AuditRecord(
                event=event,
                entity_type=entity_type,
                entity_id=entity_id,
                tenant_id=tenant_id,
                old_values=old_values,
                new_values=new_values,
                audit_ctx=audit_ctx,
            ),
            dual=dual,
        )

    async def log_warehouse_event(
        self,
        event: AuditEvent,
        *,
        warehouse_id: UUID,
        tenant_id: UUID,
        old_values: Optional[dict[str, Any]] = None,
        new_values: Optional[dict[str, Any]] = None,
        audit_ctx: Optional[AuditContext] = None,
    ) -> None:
        await self._emit(
            AuditRecord(
                event=event,
                entity_type=AuditEntityType.WAREHOUSE,
                entity_id=warehouse_id,
                tenant_id=tenant_id,
                old_values=old_values,
                new_values=new_values,
                audit_ctx=audit_ctx,
            )
        )

    async def log_notification_event(
        self,
        event: AuditEvent,
        *,
        notification_id: UUID,
        tenant_id: UUID,
        old_values: Optional[dict[str, Any]] = None,
        new_values: Optional[dict[str, Any]] = None,
        audit_ctx: Optional[AuditContext] = None,
    ) -> None:
        await self._emit(
            AuditRecord(
                event=event,
                entity_type=AuditEntityType.NOTIFICATION,
                entity_id=notification_id,
                tenant_id=tenant_id,
                old_values=old_values,
                new_values=new_values,
                audit_ctx=audit_ctx,
            )
        )
