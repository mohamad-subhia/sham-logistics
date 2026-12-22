import type { User, UserRole } from "@/types/index";
import {
  isCompanyTenantCustomer,
  isPlatformAdminRole,
  isRecipientPortalCustomer,
  userHasAllowedRole,
} from "@/lib/roleAccess";

/** Tenant roles that may open warehouse / storage operations UI. */
const WAREHOUSE_VIEW_ROLES: UserRole[] = [
  "org_admin",
  "admin",
  "logistics_manager",
  "warehouse_manager",
  "warehouse_staff",
  "manufacturer",
  "super_admin",
];

/** Roles that may create/edit warehouses once backend CRUD is available. */
const WAREHOUSE_MANAGE_ROLES: UserRole[] = [
  "org_admin",
  "admin",
  "logistics_manager",
  "warehouse_manager",
  "manufacturer",
  "super_admin",
];

export function canAccessWarehousesPage(
  user: Pick<User, "role" | "tenant_id"> | null,
): boolean {
  if (!user) return false;
  if (user.role === "driver") return false;
  if (isRecipientPortalCustomer(user)) return false;
  if (isCompanyTenantCustomer(user)) return false;
  if (isPlatformAdminRole(user.role)) return false;
  return userHasAllowedRole(user.role, WAREHOUSE_VIEW_ROLES);
}

export function canManageWarehouses(user: Pick<User, "role"> | null): boolean {
  if (!user) return false;
  if (user.role === "warehouse_staff") return false;
  return userHasAllowedRole(user.role, WAREHOUSE_MANAGE_ROLES);
}

export function isWarehouseStaffUser(user: Pick<User, "role"> | null): boolean {
  return user?.role === "warehouse_staff";
}
