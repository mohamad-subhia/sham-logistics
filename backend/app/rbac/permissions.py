"""Fine-grained permissions for Phase 12 RBAC."""

from __future__ import annotations

from enum import Enum


class Permission(str, Enum):
    """Canonical permission identifiers (resource:action)."""

    # User management
    USERS_VIEW = "users:view"
    USERS_CREATE = "users:create"
    USERS_EDIT = "users:edit"
    USERS_ASSIGN_ROLE = "users:assign_role"
    USERS_DEACTIVATE = "users:deactivate"
    USERS_RESET_PASSWORD = "users:reset_password"

    # Billing
    BILLING_VIEW = "billing:view"
    BILLING_MANAGE = "billing:manage"

    # Shipments / operations
    SHIPMENTS_VIEW = "shipments:view"
    SHIPMENTS_CREATE = "shipments:create"
    SHIPMENTS_UPDATE_STATUS = "shipments:update_status"
    SHIPMENTS_ASSIGN_DRIVER = "shipments:assign_driver"
    SHIPMENTS_MANAGE_COMMS = "shipments:manage_comms"

    # Warehouses
    WAREHOUSE_VIEW = "warehouse:view"
    WAREHOUSE_VIEW_ASSIGNED = "warehouse:view_assigned"
    WAREHOUSE_MANAGE = "warehouse:manage"
    WAREHOUSE_PACKAGE_HANDLE = "warehouse:package_handle"

    # Dispatch
    DISPATCH_ASSIGN_DRIVERS = "dispatch:assign_drivers"
    DISPATCH_UPDATE_NOTES = "dispatch:update_notes"
    DISPATCH_MANAGE_TEAMS = "dispatch:manage_teams"

    # Sales / CRM (legacy aliases — platform operators only; prefer PLATFORM_*)
    SALES_MANAGE_LEADS = "sales:manage_leads"
    SALES_RESPOND_CONTACT = "sales:respond_contact"

    # Audit & analytics
    AUDIT_VIEW = "audit:view"
    ORG_ANALYTICS_VIEW = "org_analytics:view"

    # Platform (super_admin / platform_admin)
    PLATFORM_MANAGE_TENANTS = "platform:manage_tenants"
    PLATFORM_ANALYTICS = "platform:analytics"
    PLATFORM_MANAGE_CRM = "platform:manage_crm"
    PLATFORM_RESPOND_CONTACT = "platform:respond_contact"
    PLATFORM_CREATE_ORG_ADMIN = "platform:create_org_admin"
    PLATFORM_RESET_USAGE = "platform:reset_usage"
    PLATFORM_RESET_PASSWORD = "platform:reset_password"
