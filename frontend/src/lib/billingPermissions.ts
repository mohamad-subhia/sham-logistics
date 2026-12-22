import type { User, UserRole } from "@/types/index";
import {
  isCompanyTenantCustomer,
  isOrgAdminRole,
  isPlatformAdminRole,
  isRecipientPortalCustomer,
  userHasAllowedRole,
} from "@/lib/roleAccess";

/** Tenant roles that may open the billing page. */
const BILLING_VIEW_ROLES: UserRole[] = ["org_admin", "admin"];

/** Roles that may checkout, cancel, reactivate, or open Stripe portal. */
const BILLING_MANAGE_ROLES: UserRole[] = ["org_admin", "admin"];

export function canAccessBillingPage(
  user: Pick<User, "role" | "tenant_id"> | null,
): boolean {
  if (!user) return false;
  if (isPlatformAdminRole(user.role)) return false;
  if (isRecipientPortalCustomer(user)) return false;
  if (isCompanyTenantCustomer(user)) return false;
  if (user.role === "driver") return false;
  if (user.role === "warehouse_staff") return false;
  if (user.role === "logistics_manager") return false;
  if (user.role === "manufacturer") return false;
  if (user.role === "customer") return false;
  return userHasAllowedRole(user.role, BILLING_VIEW_ROLES);
}

export function canManageBilling(user: Pick<User, "role"> | null): boolean {
  if (!user) return false;
  return userHasAllowedRole(user.role, BILLING_MANAGE_ROLES);
}
