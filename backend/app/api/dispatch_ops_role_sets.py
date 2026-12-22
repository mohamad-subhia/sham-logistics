"""Dispatch operations role sets (Phase 14)."""

from app.models.user import UserRole

DISPATCH_OPS_VIEW_ROLES = (
    UserRole.SUPER_ADMIN,
    UserRole.ADMIN,
    UserRole.ORG_ADMIN,
    UserRole.LOGISTICS_MANAGER,
    UserRole.MANUFACTURER,
    UserRole.DISPATCH_MANAGER,
    UserRole.DISPATCHER,
)

DISPATCH_OPS_EXECUTE_ROLES = (
    UserRole.SUPER_ADMIN,
    UserRole.ADMIN,
    UserRole.ORG_ADMIN,
    UserRole.LOGISTICS_MANAGER,
    UserRole.MANUFACTURER,
    UserRole.DISPATCH_MANAGER,
    UserRole.DISPATCHER,
)

DISPATCH_OPS_MANAGE_ROLES = (
    UserRole.SUPER_ADMIN,
    UserRole.ADMIN,
    UserRole.ORG_ADMIN,
    UserRole.LOGISTICS_MANAGER,
    UserRole.MANUFACTURER,
    UserRole.DISPATCH_MANAGER,
)
