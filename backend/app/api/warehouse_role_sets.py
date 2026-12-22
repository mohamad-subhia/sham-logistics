"""Role sets for warehouse REST endpoints (no FastAPI imports; safe for unit tests)."""

from app.models.user import UserRole

WAREHOUSE_VIEW_ROLES = (
    UserRole.SUPER_ADMIN,
    UserRole.ADMIN,
    UserRole.ORG_ADMIN,
    UserRole.LOGISTICS_MANAGER,
    UserRole.MANUFACTURER,
    UserRole.WAREHOUSE_MANAGER,
    UserRole.WAREHOUSE_STAFF,
)

WAREHOUSE_MANAGE_ROLES = (
    UserRole.SUPER_ADMIN,
    UserRole.ADMIN,
    UserRole.ORG_ADMIN,
    UserRole.LOGISTICS_MANAGER,
    UserRole.MANUFACTURER,
    UserRole.WAREHOUSE_MANAGER,
)
