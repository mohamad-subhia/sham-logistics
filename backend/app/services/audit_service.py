"""Append-only audit trail for security-sensitive and business actions."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from typing import Any, Optional
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.audit_log import AuditLog
from app.models.entity_activity_log import EntityActivityLog
from app.models.shipment_change_log import ShipmentChangeLog

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class AuditContext:
    """Optional request context captured alongside audit rows."""

    actor_user_id: Optional[UUID] = None
    actor_role: Optional[str] = None
    ip_address: Optional[str] = None
    user_agent: Optional[str] = None


def audit_context_from_request(user, request) -> AuditContext:
    """Build audit context from FastAPI request + authenticated user."""
    client_host = request.client.host if request.client else None
    ua = (request.headers.get("user-agent") or "")[:2000]
    role_val = user.role.value if getattr(user, "role", None) else None
    return AuditContext(
        actor_user_id=user.id,
        actor_role=role_val,
        ip_address=client_host,
        user_agent=ua,
    )


def json_safe_values(value: Any) -> Any:
    """Coerce audit JSONB payloads to JSON-serializable primitives."""
    if value is None:
        return None
    if isinstance(value, UUID):
        return str(value)
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, dict):
        return {str(k): json_safe_values(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [json_safe_values(v) for v in value]
    return value


async def write_audit_log(
    db: AsyncSession,
    *,
    action: str,
    entity_type: str,
    entity_id: Optional[UUID] = None,
    tenant_id: Optional[UUID] = None,
    actor_user_id: Optional[UUID] = None,
    actor_role: Optional[str] = None,
    ip_address: Optional[str] = None,
    user_agent: Optional[str] = None,
    old_values: Optional[dict[str, Any]] = None,
    new_values: Optional[dict[str, Any]] = None,
    audit_ctx: Optional[AuditContext] = None,
) -> None:
    """Insert an immutable audit row (failures are logged, never raised)."""
    ctx = audit_ctx or AuditContext()
    try:
        row = AuditLog(
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            tenant_id=tenant_id,
            actor_user_id=actor_user_id or ctx.actor_user_id,
            actor_role=actor_role or ctx.actor_role,
            ip_address=ip_address or ctx.ip_address,
            user_agent=user_agent or ctx.user_agent,
            old_values=json_safe_values(old_values),
            new_values=json_safe_values(new_values),
        )
        db.add(row)
        await db.flush()
    except Exception as exc:
        logger.warning("audit log insert failed: %s", exc)


async def write_entity_activity_log(
    db: AsyncSession,
    *,
    action: str,
    entity_type: str,
    entity_id: Optional[UUID] = None,
    tenant_id: Optional[UUID] = None,
    actor_user_id: Optional[UUID] = None,
    actor_role: Optional[str] = None,
    ip_address: Optional[str] = None,
    user_agent: Optional[str] = None,
    old_values: Optional[dict[str, Any]] = None,
    new_values: Optional[dict[str, Any]] = None,
    audit_ctx: Optional[AuditContext] = None,
) -> None:
    """Insert a cross-entity activity row."""
    ctx = audit_ctx or AuditContext()
    try:
        row = EntityActivityLog(
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            tenant_id=tenant_id,
            actor_user_id=actor_user_id or ctx.actor_user_id,
            actor_role=actor_role or ctx.actor_role,
            ip_address=ip_address or ctx.ip_address,
            user_agent=user_agent or ctx.user_agent,
            old_values=json_safe_values(old_values),
            new_values=json_safe_values(new_values),
        )
        db.add(row)
        await db.flush()
    except Exception as exc:
        logger.warning("entity activity log insert failed: %s", exc)


async def write_shipment_change_log(
    db: AsyncSession,
    *,
    tenant_id: UUID,
    shipment_id: UUID,
    change_type: str,
    field_name: Optional[str] = None,
    actor_user_id: Optional[UUID] = None,
    actor_role: Optional[str] = None,
    ip_address: Optional[str] = None,
    user_agent: Optional[str] = None,
    old_values: Optional[dict[str, Any]] = None,
    new_values: Optional[dict[str, Any]] = None,
    audit_ctx: Optional[AuditContext] = None,
) -> None:
    """Insert a shipment field/status change row."""
    ctx = audit_ctx or AuditContext()
    try:
        row = ShipmentChangeLog(
            tenant_id=tenant_id,
            shipment_id=shipment_id,
            change_type=change_type,
            field_name=field_name,
            actor_user_id=actor_user_id or ctx.actor_user_id,
            actor_role=actor_role or ctx.actor_role,
            ip_address=ip_address or ctx.ip_address,
            user_agent=user_agent or ctx.user_agent,
            old_values=json_safe_values(old_values),
            new_values=json_safe_values(new_values),
        )
        db.add(row)
        await db.flush()
    except Exception as exc:
        logger.warning("shipment change log insert failed: %s", exc)


async def log_dual_audit(
    db: AsyncSession,
    *,
    action: str,
    entity_type: str,
    entity_id: Optional[UUID] = None,
    tenant_id: Optional[UUID] = None,
    old_values: Optional[dict[str, Any]] = None,
    new_values: Optional[dict[str, Any]] = None,
    audit_ctx: Optional[AuditContext] = None,
) -> None:
    """Write both audit_logs and entity_activity_logs for the same event."""
    kwargs = dict(
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        tenant_id=tenant_id,
        old_values=old_values,
        new_values=new_values,
        audit_ctx=audit_ctx,
    )
    await write_audit_log(db, **kwargs)
    await write_entity_activity_log(db, **kwargs)
