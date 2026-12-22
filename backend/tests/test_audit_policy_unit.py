"""Unit tests for audit role sets and query helpers."""

from app.api.audit_role_sets import AUDIT_EXPORT_ROLES, AUDIT_VIEW_ROLES
from app.models.user import UserRole
from app.services.audit_query_service import AuditQueryService


def test_audit_view_roles_include_org_admin_and_manager():
    assert UserRole.ORG_ADMIN in AUDIT_VIEW_ROLES
    assert UserRole.LOGISTICS_MANAGER in AUDIT_VIEW_ROLES
    assert UserRole.WAREHOUSE_STAFF not in AUDIT_VIEW_ROLES


def test_audit_export_roles_match_view_roles():
    assert AUDIT_EXPORT_ROLES == AUDIT_VIEW_ROLES


def test_platform_auditor_roles():
    assert AuditQueryService.is_platform_auditor(UserRole.SUPER_ADMIN)
    assert AuditQueryService.is_platform_auditor(UserRole.PLATFORM_ADMIN)
    assert not AuditQueryService.is_platform_auditor(UserRole.ORG_ADMIN)
