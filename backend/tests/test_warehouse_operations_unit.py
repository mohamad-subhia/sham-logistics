"""Warehouse operations unit tests (Phase 13)."""

from app.models.user import UserRole
from app.rbac.matrix import role_has_permission
from app.rbac.permissions import Permission


def test_warehouse_staff_can_handle_packages_not_billing():
    assert role_has_permission(UserRole.WAREHOUSE_STAFF, Permission.WAREHOUSE_PACKAGE_HANDLE)
    assert not role_has_permission(UserRole.WAREHOUSE_STAFF, Permission.BILLING_MANAGE)


def test_warehouse_manager_can_manage_warehouse():
    assert role_has_permission(UserRole.WAREHOUSE_MANAGER, Permission.WAREHOUSE_MANAGE)
    assert role_has_permission(UserRole.WAREHOUSE_MANAGER, Permission.WAREHOUSE_VIEW)
