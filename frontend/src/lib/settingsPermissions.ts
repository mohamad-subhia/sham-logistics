import type { User, UserRole } from "@/types/index";
import { canAccessBillingPage } from "@/lib/billingPermissions";
import { roleLabel, TENANT_ROLE_PICKER_OPTIONS } from "@/lib/userPermissions";
import {
  isCompanyTenantCustomer,
  isOrgAdminRole,
  isPlatformAdminRole,
  isRecipientPortalCustomer,
  userHasAllowedRole,
} from "@/lib/roleAccess";

/** Tenant workspace roles that may open organisation settings (read-only or edit). */
const SETTINGS_ACCESS_ROLES: UserRole[] = [
  "org_admin",
  "admin",
  "logistics_manager",
  "warehouse_staff",
  "manufacturer",
  "super_admin",
];

/**
 * Backend `PATCH /tenants/me` — tenant administrators (legacy `admin` included).
 */
const TENANT_EDIT_ROLES: UserRole[] = ["org_admin", "admin", "super_admin"];

/** Backend `POST /tenants/me/members` — tenant management roles. */
const MEMBER_INVITE_ROLES: UserRole[] = [
  "org_admin",
  "admin",
  "logistics_manager",
  "super_admin",
];

/** Roles tenant admins can choose in the quick invite form. */
export const INVITABLE_MEMBER_ROLES: UserRole[] = [...TENANT_ROLE_PICKER_OPTIONS];
export type InvitableMemberRole = UserRole;

export function canAccessSettingsPage(
  user: Pick<User, "role" | "tenant_id"> | null,
): boolean {
  if (!user) return false;
  if (user.role === "driver") return false;
  if (isRecipientPortalCustomer(user)) return false;
  if (isCompanyTenantCustomer(user)) return false;
  if (isPlatformAdminRole(user.role)) return false;
  return userHasAllowedRole(user.role, SETTINGS_ACCESS_ROLES);
}

export function canEditTenantSettings(
  user: Pick<User, "role"> | null,
): boolean {
  if (!user) return false;
  return userHasAllowedRole(user.role, TENANT_EDIT_ROLES);
}

/** Team directory — hidden from warehouse staff per product policy. */
export function canViewTeamMembers(user: Pick<User, "role"> | null): boolean {
  if (!user || !canAccessSettingsPage(user)) return false;
  if (user.role === "warehouse_staff") return false;
  return true;
}

export function canInviteTenantMembers(
  user: Pick<User, "role"> | null,
): boolean {
  if (!user) return false;
  return userHasAllowedRole(user.role, MEMBER_INVITE_ROLES);
}

export function canViewBillingInSettings(
  user: Pick<User, "role"> | null,
): boolean {
  return canAccessBillingPage(user as Pick<User, "role" | "tenant_id">);
}

/** i18n key for role badge (legacy aliases mapped to canonical labels). */
export function getRoleLabelKey(role: string): string {
  if (role === "manufacturer") return "role.logistics_manager";
  if (role === "admin") return "role.org_admin";
  return `role.${role}`;
}

export function translateRoleLabel(
  role: string,
  t: (key: string) => string,
): string {
  return roleLabel(role, t);
}
