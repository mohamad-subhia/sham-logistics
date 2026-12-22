import type { User, UserRole } from "@/types/index";

/** Backend platform-wide operators. Legacy: `super_admin` is treated the same. */
export function isPlatformAdminRole(role: UserRole): boolean {
  return role === "platform_admin" || role === "super_admin";
}

/** Tenant directory members only — excludes platform operators. */
export function isTenantDirectoryMember(role: UserRole): boolean {
  return !isPlatformAdminRole(role);
}

/** Tenant organization administrators. Legacy: `admin` maps here for UX. */
export function isOrgAdminRole(role: UserRole): boolean {
  return role === "org_admin" || role === "admin";
}

/**
 * Operational shipping roles (dashboard ops, not portal recipient).
 * Legacy: `manufacturer` behaved like logistics in the previous UI — keep that for navigation/redirects.
 */
export function isLogisticsLikeRole(role: UserRole): boolean {
  return role === "logistics_manager" || role === "manufacturer";
}

/**
 * Returns true if `userRole` satisfies an entry in `allowed` (including legacy aliases).
 */
export function userHasAllowedRole(
  userRole: UserRole,
  allowed: UserRole[],
): boolean {
  return allowed.some((required) =>
    roleFulfillsRequirement(userRole, required),
  );
}

function roleFulfillsRequirement(
  userRole: UserRole,
  required: UserRole,
): boolean {
  if (userRole === required) return true;
  if (required === "platform_admin" && userRole === "super_admin") return true;
  if (required === "super_admin" && userRole === "platform_admin") return true;
  if (required === "org_admin" && userRole === "admin") return true;
  if (required === "admin" && userRole === "org_admin") return true;
  if (required === "logistics_manager" && userRole === "manufacturer")
    return true;
  if (required === "manufacturer" && userRole === "logistics_manager")
    return true;
  return false;
}

/**
 * `tenantOnly` layouts: organization-scoped users need `tenant_id`.
 * Platform admins use `/admin` only — they must not stay on tenant dashboards.
 */
export function resolveTenantOnlyConflict(
  user: User,
): "admin" | "customer" | "forbidden-tenant" | null {
  if (isPlatformAdminRole(user.role)) return "admin";
  if (user.tenant_id) return null;
  if (user.role === "customer") return "customer";
  return "forbidden-tenant";
}

export function resolvePortalOnlyConflict(
  user: User,
): "dashboard" | "forbidden-portal" | null {
  const companyScoped = Boolean(user.tenant_id);
  if (user.role !== "customer") return "dashboard";
  if (companyScoped) return "dashboard";
  return null;
}

export function isRecipientPortalCustomer(
  user: Pick<User, "role" | "tenant_id">,
): boolean {
  return (
    user.role === "customer" &&
    (user.tenant_id === null || user.tenant_id === undefined)
  );
}

export function isCompanyTenantCustomer(
  user: Pick<User, "role" | "tenant_id">,
): boolean {
  return user.role === "customer" && Boolean(user.tenant_id);
}

/** Which home experience to render on `/dashboard` for tenant-scoped users. */
export type TenantDashboardAudience =
  | "org_admin"
  | "logistics"
  | "warehouse"
  | "tenant_customer";

export function getTenantDashboardAudience(
  user: Pick<User, "role" | "tenant_id">,
): TenantDashboardAudience {
  if (isCompanyTenantCustomer(user)) return "tenant_customer";
  if (user.role === "warehouse_staff") return "warehouse";
  if (isOrgAdminRole(user.role)) return "org_admin";
  return "logistics";
}
