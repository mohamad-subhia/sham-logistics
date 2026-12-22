"""Tenant-scoped user lifecycle operations (Phase 12 RBAC)."""

from __future__ import annotations

import re
from typing import Optional
from uuid import UUID, uuid4

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.audit.events import AuditEvent
from app.core.security import get_password_hash
from app.models.user import User, UserRole
from app.rbac.hierarchy import (
    TENANT_ASSIGNABLE_ROLES,
    actor_can_assign_role,
    actor_can_modify_user,
    is_protected_role,
)
from app.services.audit_logger_service import AuditLoggerService
from app.services.audit_service import AuditContext
from app.services.auth_service import AuthService

_PASSWORD_RE = re.compile(
    r"^(?=.*[A-Z])(?=.*\d).{8,}$"
)


def validate_password_strength(password: str) -> None:
    if len(password) < 8:
        raise ValueError("Password must be at least 8 characters long")
    if not _PASSWORD_RE.match(password):
        raise ValueError("Password must contain at least one uppercase letter and one digit")


class UserManagementService:
    """User CRUD, role changes, and password resets with mandatory audit logging."""

    def __init__(self, db: AsyncSession) -> None:
        self._db = db
        self._audit = AuditLoggerService(db)
        self._auth = AuthService(db)

    async def _get_tenant_user(self, tenant_id: UUID, user_id: UUID) -> User:
        user = await self._db.scalar(
            select(User).where(User.id == user_id, User.tenant_id == tenant_id)
        )
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="User not found in this organization",
            )
        return user

    def _assert_actor_can_manage(self, actor: User, target: User) -> None:
        if target.id == actor.id and actor.role not in {
            UserRole.SUPER_ADMIN,
            UserRole.PLATFORM_ADMIN,
        }:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot modify your own account through this endpoint",
            )
        if is_protected_role(target.role) and actor.role not in {
            UserRole.SUPER_ADMIN,
            UserRole.PLATFORM_ADMIN,
        }:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Cannot modify platform-level users",
            )
        if not actor_can_modify_user(actor.role, target.role):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient privilege to modify this user",
            )

    def _assert_assignable_role(self, actor: User, new_role: UserRole) -> None:
        if is_protected_role(new_role):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Cannot assign platform-level roles",
            )
        if new_role not in TENANT_ASSIGNABLE_ROLES and actor.role not in {
            UserRole.SUPER_ADMIN,
            UserRole.PLATFORM_ADMIN,
        }:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Role not assignable: {new_role.value}",
            )
        if not actor_can_assign_role(actor.role, new_role):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Role escalation prevented: cannot assign this role",
            )

    async def create_tenant_user(
        self,
        *,
        tenant_id: UUID,
        email: str,
        full_name: str,
        password: str,
        role: UserRole,
        actor: User,
        audit_ctx: AuditContext,
        phone_number: Optional[str] = None,
    ) -> User:
        self._assert_assignable_role(actor, role)
        try:
            validate_password_strength(password)
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

        em = email.strip().lower()
        dupe = await self._db.scalar(
            select(User.id)
            .where(User.tenant_id == tenant_id, func.lower(User.email) == em)
            .limit(1)
        )
        if dupe:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="A user with this email already exists in your organization.",
            )

        active_count = await self.count_active_users(tenant_id)
        from app.models.tenant import Tenant

        tenant = await self._db.get(Tenant, tenant_id)
        if tenant and tenant.max_users > 0 and active_count >= tenant.max_users:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Organization user limit reached",
            )

        user = User(
            id=uuid4(),
            email=email.strip(),
            hashed_password=get_password_hash(password),
            full_name=full_name.strip(),
            role=role,
            tenant_id=tenant_id,
            phone_number=phone_number,
            is_active=True,
            is_verified=True,
        )
        self._db.add(user)
        await self._db.flush()

        if role == UserRole.CUSTOMER:
            from app.services.customer_portal_links import link_portals_for_new_tenant_customer

            await link_portals_for_new_tenant_customer(self._db, user)

        await self._audit.log_user_event(
            AuditEvent.USER_CREATED,
            user_id=user.id,
            tenant_id=tenant_id,
            new_values={
                "email": user.email,
                "role": user.role.value,
                "full_name": user.full_name,
            },
            audit_ctx=audit_ctx,
        )
        return user

    async def update_tenant_user(
        self,
        *,
        tenant_id: UUID,
        user_id: UUID,
        actor: User,
        audit_ctx: AuditContext,
        full_name: Optional[str] = None,
        email: Optional[str] = None,
        phone_number: Optional[str] = None,
        role: Optional[UserRole] = None,
    ) -> User:
        user = await self._get_tenant_user(tenant_id, user_id)
        self._assert_actor_can_manage(actor, user)

        old_values: dict = {}
        new_values: dict = {}

        if full_name is not None and full_name.strip() != user.full_name:
            old_values["full_name"] = user.full_name
            user.full_name = full_name.strip()
            new_values["full_name"] = user.full_name

        if email is not None and email.strip().lower() != user.email.lower():
            em = email.strip().lower()
            dupe = await self._db.scalar(
                select(User.id)
                .where(
                    User.tenant_id == tenant_id,
                    func.lower(User.email) == em,
                    User.id != user.id,
                )
                .limit(1)
            )
            if dupe:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Email already in use in this organization",
                )
            old_values["email"] = user.email
            user.email = email.strip()
            new_values["email"] = user.email

        if phone_number is not None and phone_number != user.phone_number:
            old_values["phone_number"] = user.phone_number
            user.phone_number = phone_number
            new_values["phone_number"] = phone_number

        if role is not None and role != user.role:
            if user.id == actor.id:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Cannot change your own role",
                )
            self._assert_assignable_role(actor, role)
            old_values["role"] = user.role.value
            old_values["user_id"] = str(user.id)
            user.role = role
            new_values["role"] = role.value
            new_values["user_id"] = str(user.id)
            await self._auth.revoke_all_sessions(user.id)

        if not new_values:
            return user

        await self._db.flush()
        await self._audit.log_user_event(
            AuditEvent.USER_UPDATED if "role" not in new_values else AuditEvent.USER_ROLE_CHANGED,
            user_id=user.id,
            tenant_id=tenant_id,
            old_values=old_values or None,
            new_values=new_values,
            audit_ctx=audit_ctx,
        )
        return user

    async def change_user_role(
        self,
        *,
        tenant_id: UUID,
        user_id: UUID,
        new_role: UserRole,
        actor: User,
        audit_ctx: AuditContext,
    ) -> User:
        return await self.update_tenant_user(
            tenant_id=tenant_id,
            user_id=user_id,
            role=new_role,
            actor=actor,
            audit_ctx=audit_ctx,
        )

    async def set_user_active_status(
        self,
        *,
        tenant_id: UUID,
        user_id: UUID,
        is_active: bool,
        actor: User,
        audit_ctx: AuditContext,
        reason: Optional[str] = None,
    ) -> User:
        user = await self._get_tenant_user(tenant_id, user_id)
        self._assert_actor_can_manage(actor, user)

        previous = user.is_active
        if previous == is_active:
            return user

        user.is_active = is_active
        await self._db.flush()

        if not is_active:
            await self._auth.revoke_all_sessions(user.id)

        event = (
            AuditEvent.USER_DEACTIVATED if not is_active else AuditEvent.USER_REACTIVATED
        )
        await self._audit.log_user_event(
            event,
            user_id=user.id,
            tenant_id=tenant_id,
            old_values={
                "is_active": previous,
                "user_id": str(user.id),
                "reason": reason,
            },
            new_values={
                "is_active": is_active,
                "user_id": str(user.id),
                "reason": reason,
            },
            audit_ctx=audit_ctx,
        )
        return user

    async def reset_user_password(
        self,
        *,
        tenant_id: UUID,
        user_id: UUID,
        new_password: str,
        actor: User,
        audit_ctx: AuditContext,
    ) -> User:
        user = await self._get_tenant_user(tenant_id, user_id)
        self._assert_actor_can_manage(actor, user)
        try:
            validate_password_strength(new_password)
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

        user.hashed_password = get_password_hash(new_password)
        user.failed_login_attempts = 0
        user.locked_until = None
        await self._db.flush()
        await self._auth.revoke_all_sessions(user.id)

        await self._audit.log_user_event(
            AuditEvent.USER_PASSWORD_RESET,
            user_id=user.id,
            tenant_id=tenant_id,
            new_values={"user_id": str(user.id), "reset_by": str(actor.id)},
            audit_ctx=audit_ctx,
        )
        return user

    async def count_active_users(self, tenant_id: UUID) -> int:
        return int(
            await self._db.scalar(
                select(func.count())
                .select_from(User)
                .where(User.tenant_id == tenant_id, User.is_active == True)  # noqa: E712
            )
            or 0
        )
