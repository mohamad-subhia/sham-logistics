import type { User, UserRole } from "@/types/index";
import { userHasAllowedRole } from "@/lib/roleAccess";

const OPS_VIEW_ROLES: UserRole[] = [
  "org_admin",
  "admin",
  "logistics_manager",
  "warehouse_manager",
  "warehouse_staff",
  "manufacturer",
  "super_admin",
];

const OPS_MANAGE_ROLES: UserRole[] = [
  "org_admin",
  "admin",
  "logistics_manager",
  "warehouse_manager",
  "manufacturer",
  "super_admin",
];

export function canAccessWarehouseOps(
  user: Pick<User, "role"> | null,
): boolean {
  if (!user) return false;
  return userHasAllowedRole(user.role, OPS_VIEW_ROLES);
}

export function canManageWarehouseOps(
  user: Pick<User, "role"> | null,
): boolean {
  if (!user) return false;
  return userHasAllowedRole(user.role, OPS_MANAGE_ROLES);
}

export function isWarehouseStaffOnly(user: Pick<User, "role"> | null): boolean {
  return user?.role === "warehouse_staff";
}

export function isWarehouseManagerUser(
  user: Pick<User, "role"> | null,
): boolean {
  return (
    user?.role === "warehouse_manager" ||
    user?.role === "org_admin" ||
    user?.role === "admin"
  );
}

export function shouldShowManagerDashboard(
  user: Pick<User, "role"> | null,
): boolean {
  if (!user) return false;
  if (user.role === "warehouse_staff") return false;
  return canManageWarehouseOps(user);
}
