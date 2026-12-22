"""Dispatch operations unit tests (Phase 14)."""

from app.api.dispatch_ops_role_sets import (
    DISPATCH_OPS_EXECUTE_ROLES,
    DISPATCH_OPS_MANAGE_ROLES,
    DISPATCH_OPS_VIEW_ROLES,
)
from app.api.shipment_role_sets import SHIPMENT_UPDATE_STATUS_ROLES
from app.models.user import UserRole


def test_dispatch_view_roles_include_dispatcher_and_manager():
    assert UserRole.DISPATCHER in DISPATCH_OPS_VIEW_ROLES
    assert UserRole.DISPATCH_MANAGER in DISPATCH_OPS_VIEW_ROLES


def test_dispatch_manage_roles_exclude_dispatcher():
    assert UserRole.DISPATCH_MANAGER in DISPATCH_OPS_MANAGE_ROLES
    assert UserRole.DISPATCHER not in DISPATCH_OPS_MANAGE_ROLES


def test_dispatch_execute_roles_include_dispatcher():
    assert UserRole.DISPATCHER in DISPATCH_OPS_EXECUTE_ROLES


def test_shipment_status_roles_include_dispatch_roles():
    assert UserRole.DISPATCHER in SHIPMENT_UPDATE_STATUS_ROLES
    assert UserRole.DISPATCH_MANAGER in SHIPMENT_UPDATE_STATUS_ROLES
