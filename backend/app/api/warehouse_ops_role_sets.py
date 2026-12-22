"""Warehouse operations role sets (Phase 13)."""

from app.models.user import UserRole

WAREHOUSE_OPS_VIEW_ROLES = (
    UserRole.SUPER_ADMIN,
    UserRole.ADMIN,
    UserRole.ORG_ADMIN,
    UserRole.LOGISTICS_MANAGER,
    UserRole.MANUFACTURER,
    UserRole.WAREHOUSE_MANAGER,
    UserRole.WAREHOUSE_STAFF,
)

WAREHOUSE_OPS_EXECUTE_ROLES = (
    UserRole.SUPER_ADMIN,
    UserRole.ADMIN,
    UserRole.ORG_ADMIN,
    UserRole.LOGISTICS_MANAGER,
    UserRole.MANUFACTURER,
    UserRole.WAREHOUSE_MANAGER,
    UserRole.WAREHOUSE_STAFF,
)

WAREHOUSE_OPS_MANAGE_ROLES = (
    UserRole.SUPER_ADMIN,
    UserRole.ADMIN,
    UserRole.ORG_ADMIN,
    UserRole.LOGISTICS_MANAGER,
    UserRole.MANUFACTURER,
    UserRole.WAREHOUSE_MANAGER,
)
