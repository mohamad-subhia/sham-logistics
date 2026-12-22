"""Shared rules for who may see or act on a tenant-scoped shipment."""

from app.models.shipment import Shipment
from app.models.user import User, UserRole


def user_can_view_shipment(user: User, shipment: Shipment) -> bool:
    if user.tenant_id != shipment.tenant_id:
        return False
    if user.role in (
        UserRole.SUPER_ADMIN,
        UserRole.PLATFORM_ADMIN,
        UserRole.ADMIN,
        UserRole.ORG_ADMIN,
        UserRole.LOGISTICS_MANAGER,
        UserRole.WAREHOUSE_STAFF,
        UserRole.MANUFACTURER,
    ):
        return True
    if user.role == UserRole.DRIVER:
        return shipment.driver_id == user.id
    if user.role == UserRole.CUSTOMER:
        return shipment.customer_id == user.id
    return False
