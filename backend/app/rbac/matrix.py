"""Role → permission mapping (Phase 12 RBAC)."""

from __future__ import annotations

from app.models.user import UserRole
from app.rbac.permissions import Permission

_OPS_VIEW = frozenset(
    {
        Permission.SHIPMENTS_VIEW,
        Permission.ORG_ANALYTICS_VIEW,
    }
)

_WAREHOUSE_OPS = frozenset(
    {
        Permission.WAREHOUSE_VIEW,
        Permission.WAREHOUSE_PACKAGE_HANDLE,
        Permission.SHIPMENTS_VIEW,
        Permission.SHIPMENTS_UPDATE_STATUS,
    }
)

_ORG_ADMIN_PERMS = frozenset(
    {
        Permission.USERS_VIEW,
        Permission.USERS_CREATE,
        Permission.USERS_EDIT,
        Permission.USERS_ASSIGN_ROLE,
        Permission.USERS_DEACTIVATE,
        Permission.USERS_RESET_PASSWORD,
        Permission.BILLING_VIEW,
        Permission.BILLING_MANAGE,
        Permission.SHIPMENTS_VIEW,
        Permission.SHIPMENTS_CREATE,
        Permission.SHIPMENTS_UPDATE_STATUS,
        Permission.SHIPMENTS_ASSIGN_DRIVER,
        Permission.SHIPMENTS_MANAGE_COMMS,
        Permission.WAREHOUSE_VIEW,
        Permission.WAREHOUSE_MANAGE,
        Permission.WAREHOUSE_PACKAGE_HANDLE,
        Permission.DISPATCH_ASSIGN_DRIVERS,
        Permission.DISPATCH_UPDATE_NOTES,
        Permission.DISPATCH_MANAGE_TEAMS,
        Permission.AUDIT_VIEW,
        Permission.ORG_ANALYTICS_VIEW,
    }
)

_LOGISTICS_PERMS = frozenset(
    {
        Permission.USERS_VIEW,
        Permission.USERS_CREATE,
        Permission.SHIPMENTS_VIEW,
        Permission.SHIPMENTS_CREATE,
        Permission.SHIPMENTS_UPDATE_STATUS,
        Permission.SHIPMENTS_ASSIGN_DRIVER,
        Permission.SHIPMENTS_MANAGE_COMMS,
        Permission.WAREHOUSE_VIEW,
        Permission.WAREHOUSE_PACKAGE_HANDLE,
        Permission.DISPATCH_ASSIGN_DRIVERS,
        Permission.DISPATCH_UPDATE_NOTES,
        Permission.ORG_ANALYTICS_VIEW,
    }
)

ROLE_PERMISSIONS: dict[UserRole, frozenset[Permission]] = {
    UserRole.SUPER_ADMIN: frozenset(Permission),
    UserRole.PLATFORM_ADMIN: frozenset(
        p
        for p in Permission
        if p.name.startswith("PLATFORM_") or p in _OPS_VIEW
    ),
    UserRole.ORG_ADMIN: _ORG_ADMIN_PERMS,
    UserRole.ADMIN: _ORG_ADMIN_PERMS,
    UserRole.LOGISTICS_MANAGER: _LOGISTICS_PERMS,
    UserRole.MANUFACTURER: _LOGISTICS_PERMS,
    UserRole.WAREHOUSE_MANAGER: _WAREHOUSE_OPS
    | {
        Permission.WAREHOUSE_MANAGE,
        Permission.ORG_ANALYTICS_VIEW,
    },
    UserRole.WAREHOUSE_STAFF: frozenset(
        {
            Permission.WAREHOUSE_VIEW_ASSIGNED,
            Permission.WAREHOUSE_PACKAGE_HANDLE,
            Permission.SHIPMENTS_VIEW,
            Permission.SHIPMENTS_UPDATE_STATUS,
        }
    ),
    UserRole.DISPATCH_MANAGER: _OPS_VIEW
    | {
        Permission.DISPATCH_ASSIGN_DRIVERS,
        Permission.DISPATCH_UPDATE_NOTES,
        Permission.DISPATCH_MANAGE_TEAMS,
        Permission.SHIPMENTS_VIEW,
        Permission.SHIPMENTS_ASSIGN_DRIVER,
        Permission.SHIPMENTS_UPDATE_STATUS,
    },
    UserRole.DISPATCHER: frozenset(
        {
            Permission.DISPATCH_ASSIGN_DRIVERS,
            Permission.DISPATCH_UPDATE_NOTES,
            Permission.SHIPMENTS_VIEW,
            Permission.SHIPMENTS_ASSIGN_DRIVER,
            Permission.SHIPMENTS_UPDATE_STATUS,
            Permission.ORG_ANALYTICS_VIEW,
        }
    ),
    UserRole.SALES_MANAGER: frozenset({Permission.ORG_ANALYTICS_VIEW}),
    UserRole.SALES_AGENT: frozenset(),
    UserRole.DRIVER: frozenset({Permission.SHIPMENTS_VIEW}),
    UserRole.CUSTOMER: frozenset({Permission.SHIPMENTS_VIEW}),
}


def permissions_for_role(role: UserRole) -> frozenset[Permission]:
    return ROLE_PERMISSIONS.get(role, frozenset())


def role_has_permission(role: UserRole, permission: Permission) -> bool:
    return permission in permissions_for_role(role)


def matrix_for_api() -> dict[str, list[str]]:
    """Export permission matrix for UI (role → permission values)."""
    hidden = {UserRole.ADMIN, UserRole.MANUFACTURER}
    return {
        role.value: sorted(p.value for p in perms)
        for role, perms in ROLE_PERMISSIONS.items()
        if role not in hidden
    }
