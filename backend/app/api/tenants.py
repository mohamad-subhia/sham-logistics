"""Tenant self-service endpoints for the currently authenticated tenant."""

from typing import Dict, Any, Optional
import logging
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File, Request
from pydantic import BaseModel, EmailStr, Field, field_validator
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import (
    get_current_tenant,
    get_current_user,
    get_tenant_id_from_user,
    require_permission,
    require_role,
    require_tenant_member_directory,
)
from app.core.database import get_db
from app.models.shipment import Shipment
from app.models.tenant import Tenant
from app.models.user import User, UserRole
from app.rbac.hierarchy import PLATFORM_OPERATOR_ROLES, TENANT_ASSIGNABLE_ROLES
from app.rbac.permissions import Permission
from app.schemas.user import UserResponse
from app.services.audit_service import audit_context_from_request
from app.services.user_management_service import UserManagementService, validate_password_strength
from app.services.tenant_logo_service import normalize_tenant_logo_url, save_tenant_logo
from app.services.tracking_branded import is_safe_logo_url

logger = logging.getLogger(__name__)

router = APIRouter()


class TenantResponse(BaseModel):
    id: str
    name: str
    slug: str
    plan: str
    is_active: bool
    logo_url: Optional[str] = None
    website: Optional[str] = None
    max_shipments: int
    max_users: int
    ai_enabled: bool
    real_time_tracking: bool
    features: Dict[str, Any] = Field(default_factory=dict)
    shipment_count: int = 0
    user_count: int = 0
    created_at: str
    updated_at: str


class TenantUpdateRequest(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=255)
    website: Optional[str] = Field(None, max_length=500)
    logo_url: Optional[str] = Field(None, max_length=500)
    ai_enabled: Optional[bool] = None
    real_time_tracking: Optional[bool] = None
    features: Optional[Dict[str, Any]] = None

    @field_validator("logo_url")
    @classmethod
    def validate_logo_url(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return v
        trimmed = v.strip()
        if not trimmed:
            return None
        if not is_safe_logo_url(trimmed):
            raise ValueError(
                "Logo URL must be a public http(s) link, or upload an image file instead."
            )
        return trimmed


_INVITABLE_MEMBER_ROLES = TENANT_ASSIGNABLE_ROLES

# Tenant-scoped management (platform operators are not tenant members).
_TENANT_SETTINGS_EDIT_ROLES = frozenset({UserRole.ADMIN, UserRole.ORG_ADMIN})
_TENANT_MEMBER_INVITE_ROLES = frozenset(
    {
        UserRole.ADMIN,
        UserRole.ORG_ADMIN,
        UserRole.LOGISTICS_MANAGER,
    }
)

_PLATFORM_ROLE_SQL = ", ".join(
    f"'{r.value}'" for r in PLATFORM_OPERATOR_ROLES
)


def _tenant_staff_count_query(tenant_id):
    """Count users belonging to a tenant, excluding platform operators."""
    return (
        select(func.count(User.id))
        .where(User.tenant_id == tenant_id)
        .where(User.role.not_in(tuple(PLATFORM_OPERATOR_ROLES)))
    )


class TenantMemberInviteRequest(BaseModel):
    """Create a tenant member profile inside your tenant workspace."""

    email: EmailStr
    full_name: str = Field(..., min_length=2, max_length=255)
    password: str = Field(..., min_length=8)
    role: UserRole

    @field_validator("password")
    @classmethod
    def validate_password(cls, v: str) -> str:
        if len(v) < 8:
            raise ValueError("Password must be at least 8 characters long")
        if not any(char.isupper() for char in v):
            raise ValueError("Password must contain at least one uppercase letter")
        if not any(char.isdigit() for char in v):
            raise ValueError("Password must contain at least one digit")
        return v

    @field_validator("role")
    @classmethod
    def invite_role_allowed(cls, v: UserRole) -> UserRole:
        if v not in _INVITABLE_MEMBER_ROLES:
            raise ValueError(f"Role not assignable: {v.value}")
        return v


async def _serialize_tenant(db: AsyncSession, tenant: Tenant) -> TenantResponse:
    shipment_count = await db.scalar(
        select(func.count(Shipment.id)).where(Shipment.tenant_id == tenant.id)
    )
    user_count = await db.scalar(_tenant_staff_count_query(tenant.id))

    return TenantResponse(
        id=str(tenant.id),
        name=tenant.name,
        slug=tenant.slug,
        plan=tenant.plan.value,
        is_active=tenant.is_active,
        logo_url=normalize_tenant_logo_url(tenant.id, tenant.logo_url),
        website=tenant.website,
        max_shipments=tenant.max_shipments,
        max_users=tenant.max_users,
        ai_enabled=tenant.ai_enabled,
        real_time_tracking=tenant.real_time_tracking,
        features=tenant.features or {},
        shipment_count=int(shipment_count or 0),
        user_count=int(user_count or 0),
        created_at=tenant.created_at.isoformat(),
        updated_at=tenant.updated_at.isoformat(),
    )


@router.get("/me", response_model=TenantResponse)
async def get_my_tenant(
    db: AsyncSession = Depends(get_db),
    tenant: Tenant = Depends(get_current_tenant),
) -> TenantResponse:
    """Return the current user's tenant, including aggregate counts."""
    return await _serialize_tenant(db, tenant)


@router.patch("/me", response_model=TenantResponse)
async def update_my_tenant(
    request: TenantUpdateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(
        require_role(*_TENANT_SETTINGS_EDIT_ROLES)
    ),
    tenant: Tenant = Depends(get_current_tenant),
) -> TenantResponse:
    """Allow tenant administrators to update their own organisation configuration."""
    try:
        if request.name is not None:
            tenant.name = request.name
        if request.website is not None:
            tenant.website = request.website
        if request.logo_url is not None:
            tenant.logo_url = request.logo_url
        if request.ai_enabled is not None:
            tenant.ai_enabled = request.ai_enabled
        if request.real_time_tracking is not None:
            tenant.real_time_tracking = request.real_time_tracking
        if request.features is not None:
            tenant.features = request.features

        await db.commit()
        await db.refresh(tenant)
    except Exception as exc:  # pragma: no cover - defensive
        await db.rollback()
        logger.exception("Failed to update tenant %s: %s", tenant.id, exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to update tenant settings",
        )

    return await _serialize_tenant(db, tenant)


@router.post("/me/logo", response_model=TenantResponse)
async def upload_my_tenant_logo(
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role(*_TENANT_SETTINGS_EDIT_ROLES)),
    tenant: Tenant = Depends(get_current_tenant),
) -> TenantResponse:
    """Upload a tenant logo image (PNG/JPEG/WebP/GIF). Updates ``logo_url`` automatically."""
    logo_url = await save_tenant_logo(tenant.id, file)
    tenant.logo_url = logo_url
    await db.commit()
    await db.refresh(tenant)
    return await _serialize_tenant(db, tenant)


@router.get("/me/members", response_model=list)
async def list_tenant_members(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_tenant_member_directory()),
    tenant_id: str = Depends(get_tenant_id_from_user),
    role: Optional[str] = None,
):
    """Return the directory of users inside the current tenant.

    Optionally filter by a specific role (e.g. ``?role=driver``).
    """
    # Raw SQL avoids SQLAlchemy enum round-trip on mixed-case PostgreSQL userrole
    # labels (legacy UPPER + migration snake_case). See docs/db/DB_SCHEMA_COMPARISON.md §8.
    role_filter_sql = ""
    params: dict[str, Any] = {"tenant_id": tenant_id}
    if role:
        try:
            canonical = UserRole(role).value
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Unknown role: {role}",
            )
        role_filter_sql = " AND lower(role::text) = lower(:role)"
        params["role"] = canonical

    result = await db.execute(
        text(
            f"""
            SELECT id, email, full_name, role::text AS role,
                   is_active, is_verified, created_at
            FROM users
            WHERE tenant_id = :tenant_id
              AND lower(role::text) NOT IN ({_PLATFORM_ROLE_SQL})
            {role_filter_sql}
            ORDER BY created_at
            """
        ),
        params,
    )
    rows = result.mappings().all()

    def _normalize_role(raw: str | None) -> str:
        if not raw:
            return ""
        lowered = raw.lower()
        for member in UserRole:
            if member.value == lowered or member.name == raw:
                return member.value
        return lowered

    return [
        {
            "id": str(row["id"]),
            "email": row["email"],
            "full_name": row["full_name"],
            "role": _normalize_role(row["role"]),
            "is_active": row["is_active"],
            "is_verified": row["is_verified"],
            "created_at": row["created_at"].isoformat(),
        }
        for row in rows
    ]


@router.post(
    "/me/members",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
)
async def invite_tenant_member(
    body: TenantMemberInviteRequest,
    http_request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(
        require_role(*_TENANT_MEMBER_INVITE_ROLES)
    ),
    tenant_uuid: UUID = Depends(get_tenant_id_from_user),
):
    """Let tenant admins/managers create tenant members with assignable roles."""
    svc = UserManagementService(db)
    audit_ctx = audit_context_from_request(current_user, http_request)
    member = await svc.create_tenant_user(
        tenant_id=tenant_uuid,
        email=str(body.email),
        full_name=body.full_name,
        password=body.password,
        role=body.role,
        actor=current_user,
        audit_ctx=audit_ctx,
    )
    await db.commit()
    await db.refresh(member)
    return UserResponse.model_validate(member)


_TENANT_USER_MANAGE_ROLES = frozenset(
    {
        UserRole.ADMIN,
        UserRole.ORG_ADMIN,
        UserRole.LOGISTICS_MANAGER,
        UserRole.SUPER_ADMIN,
    }
)


class TenantMemberRoleUpdateRequest(BaseModel):
    role: UserRole

    @field_validator("role")
    @classmethod
    def role_must_be_assignable(cls, v: UserRole) -> UserRole:
        if v in {UserRole.SUPER_ADMIN, UserRole.PLATFORM_ADMIN}:
            raise ValueError("Cannot assign platform-level roles")
        return v


class TenantMemberStatusUpdateRequest(BaseModel):
    is_active: bool
    reason: Optional[str] = Field(None, max_length=500)


@router.patch("/me/members/{user_id}/role", response_model=UserResponse)
async def update_tenant_member_role(
    user_id: UUID,
    body: TenantMemberRoleUpdateRequest,
    http_request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission(Permission.USERS_ASSIGN_ROLE)),
    tenant_uuid: UUID = Depends(get_tenant_id_from_user),
):
    """Change a tenant member's role (audited in service layer)."""
    svc = UserManagementService(db)
    audit_ctx = audit_context_from_request(current_user, http_request)
    user = await svc.change_user_role(
        tenant_id=tenant_uuid,
        user_id=user_id,
        new_role=body.role,
        actor=current_user,
        audit_ctx=audit_ctx,
    )
    await db.commit()
    await db.refresh(user)
    return UserResponse.model_validate(user)


@router.patch("/me/members/{user_id}/status", response_model=UserResponse)
async def update_tenant_member_status(
    user_id: UUID,
    body: TenantMemberStatusUpdateRequest,
    http_request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission(Permission.USERS_DEACTIVATE)),
    tenant_uuid: UUID = Depends(get_tenant_id_from_user),
):
    """Deactivate or reactivate a tenant member (audited in service layer)."""
    svc = UserManagementService(db)
    audit_ctx = audit_context_from_request(current_user, http_request)
    user = await svc.set_user_active_status(
        tenant_id=tenant_uuid,
        user_id=user_id,
        is_active=body.is_active,
        actor=current_user,
        audit_ctx=audit_ctx,
        reason=body.reason,
    )
    await db.commit()
    await db.refresh(user)
    return UserResponse.model_validate(user)


class TenantUserCreateRequest(BaseModel):
    email: EmailStr
    full_name: str = Field(..., min_length=2, max_length=255)
    password: str = Field(..., min_length=8)
    role: UserRole
    phone_number: Optional[str] = Field(None, max_length=20)

    @field_validator("password")
    @classmethod
    def validate_password(cls, v: str) -> str:
        validate_password_strength(v)
        return v

    @field_validator("role")
    @classmethod
    def role_must_be_tenant_scoped(cls, v: UserRole) -> UserRole:
        if v not in TENANT_ASSIGNABLE_ROLES:
            raise ValueError(f"Role not assignable: {v.value}")
        return v


class TenantUserUpdateRequest(BaseModel):
    full_name: Optional[str] = Field(None, min_length=2, max_length=255)
    email: Optional[EmailStr] = None
    phone_number: Optional[str] = Field(None, max_length=20)
    role: Optional[UserRole] = None


class TenantPasswordResetRequest(BaseModel):
    new_password: str = Field(..., min_length=8)

    @field_validator("new_password")
    @classmethod
    def validate_password(cls, v: str) -> str:
        validate_password_strength(v)
        return v


@router.post(
    "/me/users",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_tenant_user(
    body: TenantUserCreateRequest,
    http_request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission(Permission.USERS_CREATE)),
    tenant_uuid: UUID = Depends(get_tenant_id_from_user),
):
    """Create a tenant user with any assignable role (org admin)."""
    svc = UserManagementService(db)
    audit_ctx = audit_context_from_request(current_user, http_request)
    user = await svc.create_tenant_user(
        tenant_id=tenant_uuid,
        email=body.email,
        full_name=body.full_name,
        password=body.password,
        role=body.role,
        phone_number=body.phone_number,
        actor=current_user,
        audit_ctx=audit_ctx,
    )
    await db.commit()
    await db.refresh(user)
    return UserResponse.model_validate(user)


@router.patch("/me/members/{user_id}", response_model=UserResponse)
async def update_tenant_member(
    user_id: UUID,
    body: TenantUserUpdateRequest,
    http_request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission(Permission.USERS_EDIT)),
    tenant_uuid: UUID = Depends(get_tenant_id_from_user),
):
    """Edit tenant member profile and optionally role."""
    svc = UserManagementService(db)
    audit_ctx = audit_context_from_request(current_user, http_request)
    user = await svc.update_tenant_user(
        tenant_id=tenant_uuid,
        user_id=user_id,
        full_name=body.full_name,
        email=str(body.email) if body.email else None,
        phone_number=body.phone_number,
        role=body.role,
        actor=current_user,
        audit_ctx=audit_ctx,
    )
    await db.commit()
    await db.refresh(user)
    return UserResponse.model_validate(user)


@router.post("/me/members/{user_id}/reset-password", response_model=UserResponse)
async def reset_tenant_member_password(
    user_id: UUID,
    body: TenantPasswordResetRequest,
    http_request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission(Permission.USERS_RESET_PASSWORD)),
    tenant_uuid: UUID = Depends(get_tenant_id_from_user),
):
    """Reset a tenant member password (invalidates sessions)."""
    svc = UserManagementService(db)
    audit_ctx = audit_context_from_request(current_user, http_request)
    user = await svc.reset_user_password(
        tenant_id=tenant_uuid,
        user_id=user_id,
        new_password=body.new_password,
        actor=current_user,
        audit_ctx=audit_ctx,
    )
    await db.commit()
    await db.refresh(user)
    return UserResponse.model_validate(user)
