"""Central registry of audit event names and entity types.

All audit writes must reference these enums — no hardcoded action strings in services.
"""

from __future__ import annotations

from enum import Enum


class AuditEntityType(str, Enum):
    """Entity types recorded in audit_logs / entity_activity_logs."""

    USER = "user"
    SHIPMENT = "shipment"
    WAREHOUSE = "warehouse"
    NOTIFICATION = "notification"
    AUTH = "auth"
    OAUTH = "oauth"
    SYSTEM = "system"


class AuditEvent(str, Enum):
    """Security and business audit events (audit_logs + entity_activity_logs)."""

    # Auth / OAuth
    LOGIN_SUCCESS = "login_success"
    LOGIN_FAILED = "login_failed"
    LOGOUT = "logout"
    PASSWORD_RESET_REQUESTED = "password_reset_requested"
    PASSWORD_RESET_COMPLETED = "password_reset_completed"
    PASSWORD_CHANGED = "password_changed"
    SESSION_REVOKED = "session_revoked"
    SESSIONS_REVOKED_ALL = "sessions_revoked_all"
    OAUTH_LOGIN_SUCCESS = "oauth_login_success"
    OAUTH_LOGIN_FAILED = "oauth_login_failed"

    # User lifecycle
    USER_CREATED = "user_created"
    USER_UPDATED = "user_updated"
    USER_ROLE_CHANGED = "user_role_changed"
    USER_DEACTIVATED = "user_deactivated"
    USER_REACTIVATED = "user_reactivated"
    USER_PASSWORD_RESET = "user_password_reset"

    # Tenant / platform
    TENANT_SUSPENDED = "tenant_suspended"
    TENANT_ACTIVATED = "tenant_activated"
    TENANT_DEACTIVATED = "tenant_deactivated"
    TENANT_PLAN_CHANGED = "tenant_plan_changed"
    TENANT_USAGE_RESET = "tenant_usage_reset"

    # Shipment (also mirrored in shipment_change_logs where applicable)
    SHIPMENT_CREATED = "create"
    SHIPMENT_UPDATED = "update"
    SHIPMENT_STATUS_CHANGED = "shipment_status_changed"
    SHIPMENT_DRIVER_ASSIGNED = "driver_assigned"

    # Warehouse CRUD
    WAREHOUSE_CREATED = "create"
    WAREHOUSE_UPDATED = "update"
    WAREHOUSE_DEACTIVATED = "deactivate"

    # Warehouse operations (Phase 13)
    WAREHOUSE_TASK_CREATED = "warehouse_task_created"
    WAREHOUSE_TASK_COMPLETED = "warehouse_task_completed"
    WAREHOUSE_RECEIVE = "warehouse_receive"
    WAREHOUSE_MOVE_TO_STORAGE = "warehouse_move_to_storage"
    WAREHOUSE_PREPARE_DISPATCH = "warehouse_prepare_dispatch"
    WAREHOUSE_LOAD_VEHICLE = "warehouse_load_vehicle"
    WAREHOUSE_TRANSFER = "warehouse_transfer"
    WAREHOUSE_SCAN = "warehouse_scan"
    WAREHOUSE_VERIFY = "warehouse_verify"

    # Dispatch operations (Phase 14)
    DISPATCH_NOTE_ADDED = "dispatch_note_added"
    DISPATCH_BULK_ASSIGN = "dispatch_bulk_assign"
    DISPATCH_REASSIGN = "dispatch_reassign"
    DISPATCH_OVERRIDE = "dispatch_override"
    DISPATCH_ESCALATION_CREATED = "dispatch_escalation_created"
    DISPATCH_ESCALATION_UPDATED = "dispatch_escalation_updated"
    DISPATCH_DELAY_HANDLED = "dispatch_delay_handled"

    # Notifications
    NOTIFICATION_RETRY = "notification_retry"


class ShipmentAuditEvent(str, Enum):
    """Shipment change log change_type values."""

    CREATE = "create"
    UPDATE = "update"
    STATUS_CHANGE = "status_change"
    FIELD_UPDATE = "field_update"
    DRIVER_ASSIGNED = "driver_assignment"
