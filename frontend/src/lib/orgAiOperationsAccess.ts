import type { User } from "@/types/index";

const FULL_OPS_ROLES = new Set([
  "org_admin",
  "admin",
  "logistics_manager",
  "dispatcher",
  "dispatch_manager",
]);

const WAREHOUSE_OPS_ROLES = new Set(["warehouse_manager"]);

export function canAccessOrgAiOperations(
  user: User | null | undefined,
): boolean {
  if (!user?.role) return false;
  return FULL_OPS_ROLES.has(user.role) || WAREHOUSE_OPS_ROLES.has(user.role);
}

export function isOrgAiOperationsFullView(
  user: User | null | undefined,
): boolean {
  if (!user?.role) return false;
  return FULL_OPS_ROLES.has(user.role);
}

export function isOrgAiOperationsWarehouseOnly(
  user: User | null | undefined,
): boolean {
  if (!user?.role) return false;
  return WAREHOUSE_OPS_ROLES.has(user.role) && !FULL_OPS_ROLES.has(user.role);
}
