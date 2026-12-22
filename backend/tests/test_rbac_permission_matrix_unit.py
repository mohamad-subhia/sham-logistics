"""RBAC permission matrix unit tests (Phase 12)."""

from app.models.user import UserRole
from app.rbac.hierarchy import actor_can_assign_role, actor_can_modify_user
from app.rbac.matrix import role_has_permission
from app.rbac.permissions import Permission


def test_warehouse_staff_cannot_manage_billing():
    assert not role_has_permission(UserRole.WAREHOUSE_STAFF, Permission.BILLING_MANAGE)
    assert not role_has_permission(UserRole.WAREHOUSE_STAFF, Permission.USERS_CREATE)
    assert role_has_permission(UserRole.WAREHOUSE_STAFF, Permission.WAREHOUSE_PACKAGE_HANDLE)


def test_dispatcher_can_assign_drivers_not_users():
    assert role_has_permission(UserRole.DISPATCHER, Permission.DISPATCH_ASSIGN_DRIVERS)
    assert role_has_permission(UserRole.DISPATCHER, Permission.SHIPMENTS_ASSIGN_DRIVER)
    assert not role_has_permission(UserRole.DISPATCHER, Permission.USERS_CREATE)
    assert not role_has_permission(UserRole.DISPATCHER, Permission.BILLING_VIEW)


def test_sales_agent_cannot_access_shipment_operations():
    assert not role_has_permission(UserRole.SALES_AGENT, Permission.SHIPMENTS_CREATE)
    assert not role_has_permission(UserRole.SALES_AGENT, Permission.SHIPMENTS_UPDATE_STATUS)
    assert not role_has_permission(UserRole.SALES_AGENT, Permission.PLATFORM_MANAGE_CRM)


def test_org_admin_has_tenant_ops_without_crm():
    assert role_has_permission(UserRole.ORG_ADMIN, Permission.USERS_CREATE)
    assert role_has_permission(UserRole.ORG_ADMIN, Permission.ORG_ANALYTICS_VIEW)
    assert not role_has_permission(UserRole.ORG_ADMIN, Permission.PLATFORM_MANAGE_CRM)


def test_org_admin_has_full_tenant_user_management():
    assert role_has_permission(UserRole.ORG_ADMIN, Permission.USERS_CREATE)
    assert role_has_permission(UserRole.ORG_ADMIN, Permission.USERS_RESET_PASSWORD)
    assert role_has_permission(UserRole.ORG_ADMIN, Permission.WAREHOUSE_MANAGE)


def test_role_escalation_prevented():
    assert not actor_can_assign_role(UserRole.LOGISTICS_MANAGER, UserRole.ORG_ADMIN)
    assert not actor_can_assign_role(UserRole.SALES_AGENT, UserRole.DISPATCH_MANAGER)
    assert actor_can_assign_role(UserRole.ORG_ADMIN, UserRole.DISPATCHER)
    assert not actor_can_modify_user(UserRole.LOGISTICS_MANAGER, UserRole.ORG_ADMIN)


def test_super_admin_platform_permissions():
    assert role_has_permission(UserRole.SUPER_ADMIN, Permission.PLATFORM_ANALYTICS)
    assert role_has_permission(UserRole.SUPER_ADMIN, Permission.PLATFORM_RESET_USAGE)
