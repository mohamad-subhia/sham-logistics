"""Phase 12 RBAC package."""

from app.rbac.hierarchy import (
    TENANT_ASSIGNABLE_ROLES,
    actor_can_assign_role,
    actor_can_modify_user,
    is_protected_role,
    role_rank,
)
from app.rbac.matrix import ROLE_PERMISSIONS, matrix_for_api, permissions_for_role, role_has_permission
from app.rbac.permissions import Permission

__all__ = [
    "Permission",
    "ROLE_PERMISSIONS",
    "TENANT_ASSIGNABLE_ROLES",
    "actor_can_assign_role",
    "actor_can_modify_user",
    "is_protected_role",
    "matrix_for_api",
    "permissions_for_role",
    "role_has_permission",
    "role_rank",
]
