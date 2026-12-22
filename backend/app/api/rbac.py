"""RBAC permission matrix API (Phase 12)."""

from fastapi import APIRouter, Depends

from app.api.deps import get_current_user, require_permission
from app.models.user import User
from app.rbac.matrix import matrix_for_api, permissions_for_role
from app.rbac.permissions import Permission

router = APIRouter()


@router.get("/matrix")
async def get_permission_matrix(
    current_user: User = Depends(require_permission(Permission.USERS_VIEW)),
):
    """Return role → permissions matrix for UI."""
    return {
        "matrix": matrix_for_api(),
        "current_role": current_user.role.value,
        "current_permissions": sorted(
            p.value for p in permissions_for_role(current_user.role)
        ),
    }


@router.get("/me")
async def get_my_permissions(
    current_user: User = Depends(get_current_user),
):
    """Return permissions for the authenticated user."""
    return {
        "role": current_user.role.value,
        "permissions": sorted(
            p.value for p in permissions_for_role(current_user.role)
        ),
    }
