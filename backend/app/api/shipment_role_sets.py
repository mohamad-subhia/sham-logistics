"""Role sets for shipment REST endpoints (no FastAPI imports; safe for unit tests)."""

from app.models.user import UserRole

SHIPMENT_CREATE_ROLES = (
    UserRole.SUPER_ADMIN,
    UserRole.PLATFORM_ADMIN,
    UserRole.ADMIN,
    UserRole.ORG_ADMIN,
    UserRole.LOGISTICS_MANAGER,
    UserRole.MANUFACTURER,
    UserRole.WAREHOUSE_STAFF,
)

SHIPMENT_ASSIGN_DRIVER_ROLES = (
    UserRole.SUPER_ADMIN,
    UserRole.PLATFORM_ADMIN,
    UserRole.ADMIN,
    UserRole.ORG_ADMIN,
    UserRole.LOGISTICS_MANAGER,
    UserRole.MANUFACTURER,
    UserRole.DISPATCH_MANAGER,
    UserRole.DISPATCHER,
)

SHIPMENT_UPDATE_STATUS_ROLES = (
    UserRole.SUPER_ADMIN,
    UserRole.PLATFORM_ADMIN,
    UserRole.ADMIN,
    UserRole.ORG_ADMIN,
    UserRole.LOGISTICS_MANAGER,
    UserRole.MANUFACTURER,
    UserRole.WAREHOUSE_STAFF,
    UserRole.DISPATCH_MANAGER,
    UserRole.DISPATCHER,
)

# Outbound tracking notifications (email / mobile); aligns with dashboard comms UI policy.
SHIPMENT_NOTIFY_ROLES = (
    UserRole.SUPER_ADMIN,
    UserRole.PLATFORM_ADMIN,
    UserRole.ADMIN,
    UserRole.ORG_ADMIN,
    UserRole.LOGISTICS_MANAGER,
    UserRole.MANUFACTURER,
)
