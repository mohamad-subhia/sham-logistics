import type { User, UserRole } from "@/types/index";
import { userHasAllowedRole } from "@/lib/roleAccess";

/** Platform operators only — CRM is not available on tenant dashboards. */
const PLATFORM_CRM_ROLES: UserRole[] = ["super_admin", "platform_admin"];

export function canAccessSalesCrm(user: Pick<User, "role"> | null): boolean {
  if (!user) return false;
  return userHasAllowedRole(user.role, PLATFORM_CRM_ROLES);
}

export function canApproveTenantActivation(
  user: Pick<User, "role"> | null,
): boolean {
  return canAccessSalesCrm(user);
}
