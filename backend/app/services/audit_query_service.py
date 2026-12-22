"""Audit log query service with tenant isolation."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Optional
from uuid import UUID

from sqlalchemy import and_, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.audit_log import AuditLog
from app.models.entity_activity_log import EntityActivityLog
from app.models.user import User, UserRole


class AuditQueryService:
    """Read-only queries over immutable audit tables."""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def list_audit_logs(
        self,
        *,
        tenant_id: Optional[UUID] = None,
        platform_wide: bool = False,
        skip: int = 0,
        limit: int = 50,
        actor_user_id: Optional[UUID] = None,
        action: Optional[str] = None,
        entity_type: Optional[str] = None,
        entity_id: Optional[UUID] = None,
        date_from: Optional[datetime] = None,
        date_to: Optional[datetime] = None,
        warehouse_id: Optional[UUID] = None,
    ) -> tuple[list[dict[str, Any]], int]:
        filters = []
        if not platform_wide:
            if tenant_id is None:
                return [], 0
            filters.append(AuditLog.tenant_id == tenant_id)
        elif tenant_id is not None:
            filters.append(AuditLog.tenant_id == tenant_id)

        if actor_user_id:
            filters.append(AuditLog.actor_user_id == actor_user_id)
        if action:
            filters.append(AuditLog.action == action)
        if entity_type:
            filters.append(AuditLog.entity_type == entity_type)
        if entity_id:
            filters.append(AuditLog.entity_id == entity_id)
        if date_from:
            filters.append(AuditLog.created_at >= date_from)
        if date_to:
            filters.append(AuditLog.created_at <= date_to)
        if warehouse_id:
            filters.append(
                and_(
                    AuditLog.entity_type == "warehouse",
                    AuditLog.entity_id == warehouse_id,
                )
            )

        where_clause = and_(*filters) if filters else True

        count_result = await self.db.execute(
            select(func.count()).select_from(AuditLog).where(where_clause)
        )
        total = int(count_result.scalar_one())

        query = (
            select(AuditLog)
            .options(selectinload(AuditLog.actor))
            .where(where_clause)
            .order_by(AuditLog.created_at.desc())
            .offset(skip)
            .limit(limit)
        )
        result = await self.db.execute(query)
        rows = result.scalars().all()
        return [self._audit_row_to_dict(r) for r in rows], total

    async def list_entity_activity(
        self,
        *,
        tenant_id: Optional[UUID] = None,
        platform_wide: bool = False,
        skip: int = 0,
        limit: int = 50,
        actor_user_id: Optional[UUID] = None,
        action: Optional[str] = None,
        entity_type: Optional[str] = None,
        entity_id: Optional[UUID] = None,
        date_from: Optional[datetime] = None,
        date_to: Optional[datetime] = None,
    ) -> tuple[list[dict[str, Any]], int]:
        filters = []
        if not platform_wide:
            if tenant_id is None:
                return [], 0
            filters.append(EntityActivityLog.tenant_id == tenant_id)
        elif tenant_id is not None:
            filters.append(EntityActivityLog.tenant_id == tenant_id)

        if actor_user_id:
            filters.append(EntityActivityLog.actor_user_id == actor_user_id)
        if action:
            filters.append(EntityActivityLog.action == action)
        if entity_type:
            filters.append(EntityActivityLog.entity_type == entity_type)
        if entity_id:
            filters.append(EntityActivityLog.entity_id == entity_id)
        if date_from:
            filters.append(EntityActivityLog.created_at >= date_from)
        if date_to:
            filters.append(EntityActivityLog.created_at <= date_to)

        where_clause = and_(*filters) if filters else True

        count_result = await self.db.execute(
            select(func.count()).select_from(EntityActivityLog).where(where_clause)
        )
        total = int(count_result.scalar_one())

        query = (
            select(EntityActivityLog)
            .options(selectinload(EntityActivityLog.actor))
            .where(where_clause)
            .order_by(EntityActivityLog.created_at.desc())
            .offset(skip)
            .limit(limit)
        )
        result = await self.db.execute(query)
        rows = result.scalars().all()
        return [self._activity_row_to_dict(r) for r in rows], total

    def _audit_row_to_dict(self, row: AuditLog) -> dict[str, Any]:
        actor_name = None
        if row.actor:
            actor_name = row.actor.full_name or row.actor.email
        return {
            "id": str(row.id),
            "tenant_id": str(row.tenant_id) if row.tenant_id else None,
            "actor_user_id": str(row.actor_user_id) if row.actor_user_id else None,
            "actor_name": actor_name,
            "actor_role": row.actor_role,
            "entity_type": row.entity_type,
            "entity_id": str(row.entity_id) if row.entity_id else None,
            "action": row.action,
            "old_values": row.old_values,
            "new_values": row.new_values,
            "ip_address": row.ip_address,
            "created_at": row.created_at.isoformat(),
        }

    def _activity_row_to_dict(self, row: EntityActivityLog) -> dict[str, Any]:
        actor_name = None
        if row.actor:
            actor_name = row.actor.full_name or row.actor.email
        return {
            "id": str(row.id),
            "tenant_id": str(row.tenant_id) if row.tenant_id else None,
            "actor_user_id": str(row.actor_user_id) if row.actor_user_id else None,
            "actor_name": actor_name,
            "actor_role": row.actor_role,
            "entity_type": row.entity_type,
            "entity_id": str(row.entity_id) if row.entity_id else None,
            "action": row.action,
            "old_values": row.old_values,
            "new_values": row.new_values,
            "ip_address": row.ip_address,
            "created_at": row.created_at.isoformat(),
        }

    @staticmethod
    def is_platform_auditor(role: UserRole) -> bool:
        return role in (UserRole.SUPER_ADMIN, UserRole.PLATFORM_ADMIN)
