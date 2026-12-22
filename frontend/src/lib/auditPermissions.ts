import type { User, UserRole } from "@/types/index";
import {
  isPlatformAdminRole,
  isRecipientPortalCustomer,
  userHasAllowedRole,
} from "@/lib/roleAccess";

const AUDIT_VIEW_ROLES: UserRole[] = [
  "org_admin",
  "admin",
  "logistics_manager",
  "super_admin",
  "platform_admin",
];

export function canAccessAuditExplorer(
  user: Pick<User, "role" | "tenant_id"> | null,
): boolean {
  if (!user) return false;
  if (isRecipientPortalCustomer(user)) return false;
  return userHasAllowedRole(user.role, AUDIT_VIEW_ROLES);
}

export function canExportAuditData(
  user: Pick<User, "role" | "tenant_id"> | null,
): boolean {
  return canAccessAuditExplorer(user);
}

export function canViewShipmentHistory(
  user: Pick<User, "role" | "tenant_id"> | null,
): boolean {
  return canAccessAuditExplorer(user);
}

export function isPlatformAuditViewer(
  user: Pick<User, "role"> | null,
): boolean {
  if (!user?.role) return false;
  return isPlatformAdminRole(user.role);
}
