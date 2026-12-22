"""Role hierarchy for escalation prevention (Phase 12 RBAC)."""

from __future__ import annotations

from app.models.user import UserRole

# Higher rank = more privilege. Platform roles are isolated from tenant roles.
ROLE_RANK: dict[UserRole, int] = {
    UserRole.SUPER_ADMIN: 1000,
    UserRole.PLATFORM_ADMIN: 900,
    UserRole.ORG_ADMIN: 800,
    UserRole.ADMIN: 800,
    UserRole.LOGISTICS_MANAGER: 700,
    UserRole.MANUFACTURER: 700,
    UserRole.WAREHOUSE_MANAGER: 650,
    UserRole.DISPATCH_MANAGER: 650,
    UserRole.SALES_MANAGER: 650,
    UserRole.DISPATCHER: 500,
    UserRole.WAREHOUSE_STAFF: 400,
    UserRole.SALES_AGENT: 400,
    UserRole.DRIVER: 300,
    UserRole.CUSTOMER: 100,
}

_PROTECTED = frozenset({UserRole.SUPER_ADMIN, UserRole.PLATFORM_ADMIN})

# Platform operators manage the SaaS — never tenant directory members.
PLATFORM_OPERATOR_ROLES = _PROTECTED

# Tenant-scoped roles org admins may assign.
TENANT_ASSIGNABLE_ROLES = frozenset(
    {
        UserRole.CUSTOMER,
        UserRole.DRIVER,
        UserRole.WAREHOUSE_STAFF,
        UserRole.WAREHOUSE_MANAGER,
        UserRole.LOGISTICS_MANAGER,
        UserRole.MANUFACTURER,
        UserRole.DISPATCH_MANAGER,
        UserRole.DISPATCHER,
        UserRole.ORG_ADMIN,
        UserRole.ADMIN,
    }
)

# Logistics managers may only onboard operational roles.
_LOGISTICS_ASSIGNABLE = frozenset(
    {
        UserRole.CUSTOMER,
        UserRole.DRIVER,
        UserRole.WAREHOUSE_STAFF,
        UserRole.DISPATCHER,
    }
)


def role_rank(role: UserRole) -> int:
    return ROLE_RANK.get(role, 0)


def is_protected_role(role: UserRole) -> bool:
    return role in _PROTECTED


def actor_can_assign_role(actor_role: UserRole, target_role: UserRole) -> bool:
    """Return True when actor may assign target_role to another user."""
    if target_role in _PROTECTED:
        return False
    if actor_role in _PROTECTED:
        return target_role in TENANT_ASSIGNABLE_ROLES or target_role == UserRole.ORG_ADMIN

    if actor_role in {UserRole.ORG_ADMIN, UserRole.ADMIN}:
        return target_role in TENANT_ASSIGNABLE_ROLES

    if actor_role in {UserRole.LOGISTICS_MANAGER, UserRole.MANUFACTURER}:
        return target_role in _LOGISTICS_ASSIGNABLE

    return False


def actor_can_modify_user(actor_role: UserRole, target_role: UserRole) -> bool:
    """Actor may not modify users with equal or higher rank (except self)."""
    if target_role in _PROTECTED:
        return actor_role in _PROTECTED
    if actor_role in _PROTECTED:
        return True
    return role_rank(actor_role) > role_rank(target_role)
