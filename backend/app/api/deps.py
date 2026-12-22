from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Optional, Callable, List
from datetime import datetime, timezone
from uuid import UUID
import logging
from app.core.database import get_db
from app.core.security import verify_token
from app.models.user import User, UserRole
from app.models.tenant import Tenant
from app.rbac.hierarchy import PLATFORM_OPERATOR_ROLES
from app.rbac.matrix import permissions_for_role, role_has_permission
from app.rbac.permissions import Permission

logger = logging.getLogger(__name__)

security = HTTPBearer(auto_error=False)


async def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
    db: AsyncSession = Depends(get_db),
) -> User:
    """
    Get current authenticated user from JWT bearer token.

    Args:
        credentials: HTTP bearer credentials from Authorization header
        db: Database session

    Returns:
        Current authenticated user

    Raises:
        HTTPException: 401 if token invalid/expired, user not found, or user inactive
    """
    if not credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing authentication credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token = credentials.credentials
    payload = verify_token(token, token_type="access")

    if payload is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user_id = payload.get("sub")
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token payload",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # Fetch user from database
    try:
        result = await db.execute(
            select(User).where(User.id == UUID(user_id))
        )
        user = result.scalar_one_or_none()
    except Exception as e:
        logger.error(f"Database error fetching user: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database error",
        )

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if user.deleted_at:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account is not available",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if user.locked_until and user.locked_until > datetime.now(timezone.utc):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account temporarily locked",
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is inactive",
        )

    return user


async def get_current_active_user(
    current_user: User = Depends(get_current_user),
) -> User:
    """
    Get current active user. Redundant with get_current_user but provided for clarity.

    Args:
        current_user: Current authenticated user

    Returns:
        Current user (guaranteed active)
    """
    return current_user


async def get_current_admin_user(
    current_user: User = Depends(get_current_user),
) -> User:
    """
    Get current user with admin role.

    Args:
        current_user: Current authenticated user

    Returns:
        Current user if admin or super_admin

    Raises:
        HTTPException: 403 if user doesn't have admin role
    """
    if current_user.role not in [
        UserRole.SUPER_ADMIN,
        UserRole.ADMIN,
        UserRole.ORG_ADMIN,
    ]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin access required",
        )

    return current_user


def require_role(*roles: UserRole) -> Callable:
    """
    Factory function to create a role-based access control dependency.

    Args:
        roles: Required roles (at least one must match)

    Returns:
        Dependency function that validates user role
    """
    async def check_role(current_user: User = Depends(get_current_user)) -> User:
        """Check if user has required role."""
        if current_user.role not in roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Required role: {', '.join([r.value for r in roles])}",
            )
        return current_user

    return check_role


def require_permission(*permissions: Permission) -> Callable:
    """Factory: user must hold at least one of the given permissions."""

    async def check_permission(current_user: User = Depends(get_current_user)) -> User:
        user_perms = permissions_for_role(current_user.role)
        if not any(p in user_perms for p in permissions):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Required permission: {', '.join(p.value for p in permissions)}",
            )
        return current_user

    return check_permission


_TENANT_MEMBER_DIRECTORY_PERMS = frozenset(
    {
        Permission.USERS_VIEW,
        Permission.DISPATCH_ASSIGN_DRIVERS,
        Permission.WAREHOUSE_MANAGE,
        Permission.SHIPMENTS_ASSIGN_DRIVER,
        Permission.SHIPMENTS_VIEW,
    }
)


def require_tenant_member_directory() -> Callable:
    """Read-only member list for operational UIs (driver pickers, warehouse assignment)."""

    async def check_directory(current_user: User = Depends(get_current_user)) -> User:
        user_perms = permissions_for_role(current_user.role)
        if not _TENANT_MEMBER_DIRECTORY_PERMS.intersection(user_perms):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Tenant member directory access required",
            )
        return current_user

    return check_directory


def user_has_permission(user: User, permission: Permission) -> bool:
    return role_has_permission(user.role, permission)


async def get_tenant_id(
    current_user: User = Depends(get_current_user),
) -> UUID:
    """
    Extract tenant ID from current user.

    Args:
        current_user: Current authenticated user

    Returns:
        Tenant ID of current user

    Raises:
        HTTPException: 403 for portal recipients (no tenant binding)
    """
    if current_user.tenant_id is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This action requires an organization-scoped login.",
        )
    return current_user.tenant_id


async def get_current_tenant(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Tenant:
    """
    Get current user's tenant.

    Args:
        current_user: Current authenticated user
        db: Database session

    Returns:
        Tenant object

    Raises:
        HTTPException: 403 for portal recipients, 404 if tenant not found.
    """
    if current_user.tenant_id is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This endpoint is not available for recipient-only accounts.",
        )
    try:
        result = await db.execute(
            select(Tenant).where(Tenant.id == current_user.tenant_id)
        )
        tenant = result.scalar_one_or_none()
    except Exception as e:
        logger.error(f"Database error fetching tenant: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database error",
        )

    if not tenant:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Tenant not found",
        )

    return tenant


async def get_tenant_id_from_user(
    current_user: User = Depends(get_current_user),
) -> UUID:
    """
    Extract and return tenant ID from current user.

    Raises:
        HTTPException 403 when the user has no tenant (portal recipient).
    """
    if current_user.tenant_id is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Organization context required",
        )
    return current_user.tenant_id


async def verify_tenant_access(
    tenant_id: UUID,
    current_user: User = Depends(get_current_user),
) -> User:
    """
    Verify that current user has access to the specified tenant.

    Args:
        tenant_id: Tenant ID to verify
        current_user: Current authenticated user

    Returns:
        Current user if access granted

    Raises:
        HTTPException: 403 if user doesn't belong to tenant
    """
    if current_user.tenant_id != tenant_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied to this tenant",
        )

    return current_user


# Platform operators (control center — not tenant reporting).
# Re-exported from rbac.hierarchy for API dependency checks.

async def require_platform_operator(
    current_user: User = Depends(get_current_user),
) -> User:
    """Require super_admin or platform_admin."""
    if current_user.role not in PLATFORM_OPERATOR_ROLES:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Platform operator access required",
        )
    return current_user


def require_platform_crm(*permissions: Permission) -> Callable:
    """Platform operator with CRM permission(s)."""

    async def check(
        current_user: User = Depends(require_platform_operator),
    ) -> User:
        user_perms = permissions_for_role(current_user.role)
        if not any(p in user_perms for p in permissions):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Required permission: {', '.join(p.value for p in permissions)}",
            )
        return current_user

    return check


require_platform_manage_crm = require_platform_crm(Permission.PLATFORM_MANAGE_CRM)
require_platform_respond_contact = require_platform_crm(Permission.PLATFORM_RESPOND_CONTACT)


async def require_tenant_analytics_actor(
    current_user: User = Depends(get_current_user),
) -> User:
    """Require a tenant-bound user with org analytics permission."""
    if current_user.tenant_id is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Organization context required",
        )
    if not role_has_permission(current_user.role, Permission.ORG_ANALYTICS_VIEW):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to view organization analytics",
        )
    return current_user


class RoleChecker:
    """Dependency class for role-based route protection."""

    def __init__(self, allowed_roles: List[UserRole]):
        """
        Initialize role checker.

        Args:
            allowed_roles: List of allowed roles
        """
        self.allowed_roles = allowed_roles

    async def __call__(
        self,
        current_user: User = Depends(get_current_user),
    ) -> User:
        """
        Check if user has allowed role.

        Args:
            current_user: Current authenticated user

        Returns:
            Current user if authorized

        Raises:
            HTTPException: 403 if user doesn't have required role
        """
        if current_user.role not in self.allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Required role: {', '.join([r.value for r in self.allowed_roles])}",
            )

        return current_user
