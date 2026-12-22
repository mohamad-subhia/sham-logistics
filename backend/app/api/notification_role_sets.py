"""Role sets for notification REST endpoints (no FastAPI imports; safe for unit tests)."""

from app.models.user import UserRole

# Tenant-scoped delivery history; aligns with frontend notificationPermissions.ts.
NOTIFICATION_VIEW_ROLES = (
    UserRole.SUPER_ADMIN,
    UserRole.ADMIN,
    UserRole.ORG_ADMIN,
    UserRole.LOGISTICS_MANAGER,
    UserRole.MANUFACTURER,
    UserRole.WAREHOUSE_STAFF,
)

# Retry/resend failed notifications only (stricter than view).
NOTIFICATION_RETRY_ROLES = (
    UserRole.SUPER_ADMIN,
    UserRole.ADMIN,
    UserRole.ORG_ADMIN,
    UserRole.LOGISTICS_MANAGER,
    UserRole.MANUFACTURER,
)
