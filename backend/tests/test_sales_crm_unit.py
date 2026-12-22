"""Sales CRM governance unit tests (Phase 15 refactor)."""

from app.models.user import UserRole
from app.rbac.matrix import role_has_permission
from app.rbac.permissions import Permission


def test_platform_admin_has_crm_permissions():
    assert role_has_permission(UserRole.PLATFORM_ADMIN, Permission.PLATFORM_MANAGE_CRM)
    assert role_has_permission(UserRole.PLATFORM_ADMIN, Permission.PLATFORM_RESPOND_CONTACT)


def test_org_admin_cannot_access_platform_crm():
    assert not role_has_permission(UserRole.ORG_ADMIN, Permission.PLATFORM_MANAGE_CRM)
    assert not role_has_permission(UserRole.ORG_ADMIN, Permission.PLATFORM_RESPOND_CONTACT)
    assert not role_has_permission(UserRole.ORG_ADMIN, Permission.SALES_MANAGE_LEADS)


def test_sales_agent_has_no_crm_or_platform_access():
    assert not role_has_permission(UserRole.SALES_AGENT, Permission.PLATFORM_MANAGE_CRM)
    assert not role_has_permission(UserRole.SALES_AGENT, Permission.SALES_MANAGE_LEADS)


def test_super_admin_has_platform_crm():
    assert role_has_permission(UserRole.SUPER_ADMIN, Permission.PLATFORM_MANAGE_CRM)
