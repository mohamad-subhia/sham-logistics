import type { User, UserRole } from "@/types/index";
import { userHasAllowedRole } from "@/lib/roleAccess";

const DISPATCH_VIEW_ROLES: UserRole[] = [
  "org_admin",
  "admin",
  "logistics_manager",
  "dispatch_manager",
  "dispatcher",
  "manufacturer",
  "super_admin",
];

const DISPATCH_EXECUTE_ROLES: UserRole[] = [
  "org_admin",
  "admin",
  "logistics_manager",
  "dispatch_manager",
  "dispatcher",
  "manufacturer",
  "super_admin",
];

const DISPATCH_MANAGE_ROLES: UserRole[] = [
  "org_admin",
  "admin",
  "logistics_manager",
  "dispatch_manager",
  "manufacturer",
  "super_admin",
];

export function canAccessDispatchOps(user: Pick<User, "role"> | null): boolean {
  if (!user) return false;
  return userHasAllowedRole(user.role, DISPATCH_VIEW_ROLES);
}

export function canExecuteDispatchOps(user: Pick<User, "role"> | null): boolean {
  if (!user) return false;
  return userHasAllowedRole(user.role, DISPATCH_EXECUTE_ROLES);
}

export function canManageDispatchOps(user: Pick<User, "role"> | null): boolean {
  if (!user) return false;
  return userHasAllowedRole(user.role, DISPATCH_MANAGE_ROLES);
}

export function isDispatcherOnly(user: Pick<User, "role"> | null): boolean {
  return user?.role === "dispatcher";
}

export function shouldShowDispatchManagerDashboard(
  user: Pick<User, "role"> | null,
): boolean {
  if (!user) return false;
  if (user.role === "dispatcher") return false;
  return canManageDispatchOps(user);
}
