import type { User, UserRole } from "@/types/index";
import {
  isOrgAdminRole,
  isPlatformAdminRole,
  userHasAllowedRole,
} from "@/lib/roleAccess";

const USERS_PAGE_ROLES: UserRole[] = [
  "org_admin",
  "admin",
  "logistics_manager",
  "super_admin",
];

const USERS_MANAGE_ROLES: UserRole[] = ["org_admin", "admin", "super_admin"];

const PERMISSION_MATRIX_ROLES: UserRole[] = [
  "org_admin",
  "admin",
  "super_admin",
];

export function canAccessUsersPage(user: Pick<User, "role"> | null): boolean {
  if (!user) return false;
  if (isPlatformAdminRole(user.role)) return true;
  return userHasAllowedRole(user.role, USERS_PAGE_ROLES);
}

export function canManageUsers(user: Pick<User, "role"> | null): boolean {
  if (!user) return false;
  if (isPlatformAdminRole(user.role)) return true;
  return userHasAllowedRole(user.role, USERS_MANAGE_ROLES);
}

export function canAssignRoles(user: Pick<User, "role"> | null): boolean {
  return canManageUsers(user);
}

export function canResetUserPasswords(
  user: Pick<User, "role"> | null,
): boolean {
  return canManageUsers(user);
}

export function canViewPermissionMatrix(
  user: Pick<User, "role"> | null,
): boolean {
  if (!user) return false;
  if (isPlatformAdminRole(user.role)) return true;
  return userHasAllowedRole(user.role, PERMISSION_MATRIX_ROLES);
}

const ROLE_LABEL_ALIASES: Partial<Record<UserRole, UserRole>> = {
  manufacturer: "logistics_manager",
  admin: "org_admin",
};

/** Roles org admins may assign (mirrors backend TENANT_ASSIGNABLE_ROLES). */
export const TENANT_ASSIGNABLE_ROLES: UserRole[] = [
  "customer",
  "driver",
  "warehouse_staff",
  "warehouse_manager",
  "logistics_manager",
  "manufacturer",
  "dispatch_manager",
  "dispatcher",
  "sales_manager",
  "sales_agent",
  "org_admin",
  "admin",
];

/** UI role picker — one option per logical role (no legacy duplicates). */
export const TENANT_ROLE_PICKER_OPTIONS: UserRole[] = [
  "customer",
  "driver",
  "warehouse_staff",
  "warehouse_manager",
  "logistics_manager",
  "dispatch_manager",
  "dispatcher",
  "sales_manager",
  "sales_agent",
  "org_admin",
];

export function roleLabel(role: UserRole | string, t: (key: string) => string): string {
  const canonical = ROLE_LABEL_ALIASES[role as UserRole] ?? role;
  const usersKey = `users.roles.${canonical}`;
  const usersLabel = t(usersKey);
  if (usersLabel !== usersKey) return usersLabel;
  const roleKey = `role.${canonical}`;
  const roleLabelText = t(roleKey);
  if (roleLabelText !== roleKey) return roleLabelText;
  return String(role).replace(/_/g, " ");
}

export function isOrgAdminLike(user: Pick<User, "role"> | null): boolean {
  if (!user) return false;
  return isOrgAdminRole(user.role) || isPlatformAdminRole(user.role);
}
