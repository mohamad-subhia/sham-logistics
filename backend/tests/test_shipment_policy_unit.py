"""Shipment status machine and API role policy (Phase 4 backend alignment)."""

from app.api.shipment_role_sets import (
    SHIPMENT_ASSIGN_DRIVER_ROLES,
    SHIPMENT_CREATE_ROLES,
    SHIPMENT_NOTIFY_ROLES,
    SHIPMENT_UPDATE_STATUS_ROLES,
)
from app.models.shipment import ShipmentStatus
from app.models.user import UserRole
from app.services.shipment_service import (
    DRIVER_STATUS_TRANSITIONS,
    VALID_STATUS_TRANSITIONS,
)


def test_created_can_transition_to_assigned():
    assert ShipmentStatus.ASSIGNED in VALID_STATUS_TRANSITIONS[ShipmentStatus.CREATED]


def test_created_can_still_transition_to_picked_up():
    assert ShipmentStatus.PICKED_UP in VALID_STATUS_TRANSITIONS[ShipmentStatus.CREATED]


def test_assigned_can_transition_to_picked_up():
    assert ShipmentStatus.PICKED_UP in VALID_STATUS_TRANSITIONS[ShipmentStatus.ASSIGNED]


def test_assigned_can_transition_to_cancelled():
    assert ShipmentStatus.CANCELLED in VALID_STATUS_TRANSITIONS[ShipmentStatus.ASSIGNED]


def test_assigned_invalid_transition_delivered_rejected():
    assert ShipmentStatus.DELIVERED not in VALID_STATUS_TRANSITIONS[ShipmentStatus.ASSIGNED]


def test_assigned_invalid_transition_in_transit_rejected():
    assert ShipmentStatus.IN_TRANSIT not in VALID_STATUS_TRANSITIONS[ShipmentStatus.ASSIGNED]


def test_assigned_invalid_transition_delayed_rejected():
    assert ShipmentStatus.DELAYED not in VALID_STATUS_TRANSITIONS[ShipmentStatus.ASSIGNED]


def test_assign_driver_roles_include_org_admin_logistics_manufacturer_platform_super():
    assert UserRole.ORG_ADMIN in SHIPMENT_ASSIGN_DRIVER_ROLES
    assert UserRole.LOGISTICS_MANAGER in SHIPMENT_ASSIGN_DRIVER_ROLES
    assert UserRole.MANUFACTURER in SHIPMENT_ASSIGN_DRIVER_ROLES
    assert UserRole.PLATFORM_ADMIN in SHIPMENT_ASSIGN_DRIVER_ROLES
    assert UserRole.SUPER_ADMIN in SHIPMENT_ASSIGN_DRIVER_ROLES
    assert UserRole.ADMIN in SHIPMENT_ASSIGN_DRIVER_ROLES


def test_assign_driver_roles_exclude_customer_and_driver():
    assert UserRole.CUSTOMER not in SHIPMENT_ASSIGN_DRIVER_ROLES
    assert UserRole.DRIVER not in SHIPMENT_ASSIGN_DRIVER_ROLES


def test_update_status_roles_include_dispatch_roles():
    assert UserRole.DISPATCHER in SHIPMENT_UPDATE_STATUS_ROLES
    assert UserRole.DISPATCH_MANAGER in SHIPMENT_UPDATE_STATUS_ROLES


def test_create_roles_include_manufacturer_and_platform_admin():
    assert UserRole.MANUFACTURER in SHIPMENT_CREATE_ROLES
    assert UserRole.PLATFORM_ADMIN in SHIPMENT_CREATE_ROLES
    assert UserRole.WAREHOUSE_STAFF in SHIPMENT_CREATE_ROLES


def test_terminal_statuses_have_no_outbound():
    assert VALID_STATUS_TRANSITIONS[ShipmentStatus.DELIVERED] == []
    assert VALID_STATUS_TRANSITIONS[ShipmentStatus.CANCELLED] == []


def test_notify_roles_include_org_admin_platform_admin_manufacturer():
    assert UserRole.ORG_ADMIN in SHIPMENT_NOTIFY_ROLES
    assert UserRole.PLATFORM_ADMIN in SHIPMENT_NOTIFY_ROLES
    assert UserRole.MANUFACTURER in SHIPMENT_NOTIFY_ROLES


def test_notify_roles_exclude_customer_driver_warehouse_staff():
    assert UserRole.CUSTOMER not in SHIPMENT_NOTIFY_ROLES
    assert UserRole.DRIVER not in SHIPMENT_NOTIFY_ROLES
    assert UserRole.WAREHOUSE_STAFF not in SHIPMENT_NOTIFY_ROLES


def test_driver_transitions_assigned_to_picked_up_only():
    assert DRIVER_STATUS_TRANSITIONS[ShipmentStatus.ASSIGNED] == [ShipmentStatus.PICKED_UP]


def test_driver_transitions_exclude_cancelled():
    all_next = [
        s
        for targets in DRIVER_STATUS_TRANSITIONS.values()
        for s in targets
    ]
    assert ShipmentStatus.CANCELLED not in all_next


def test_driver_circular_delayed_and_in_transit():
    assert ShipmentStatus.IN_TRANSIT in DRIVER_STATUS_TRANSITIONS[ShipmentStatus.DELAYED]
    assert ShipmentStatus.DELIVERED in DRIVER_STATUS_TRANSITIONS[ShipmentStatus.DELAYED]
    assert ShipmentStatus.DELAYED in DRIVER_STATUS_TRANSITIONS[ShipmentStatus.IN_TRANSIT]
