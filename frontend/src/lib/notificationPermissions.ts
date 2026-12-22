import type { User, UserRole } from "@/types/index";
import {
  isCompanyTenantCustomer,
  isPlatformAdminRole,
  isRecipientPortalCustomer,
  userHasAllowedRole,
} from "@/lib/roleAccess";

/** Tenant roles that may open the notification center (delivery history). */
const NOTIFICATION_VIEW_ROLES: UserRole[] = [
  "org_admin",
  "admin",
  "logistics_manager",
  "warehouse_staff",
  "manufacturer",
  "super_admin",
];

export function canAccessNotificationsPage(
  user: Pick<User, "role" | "tenant_id"> | null,
): boolean {
  if (!user) return false;
  if (user.role === "driver") return false;
  if (isRecipientPortalCustomer(user)) return false;
  if (isCompanyTenantCustomer(user)) return false;
  if (isPlatformAdminRole(user.role)) return false;
  return userHasAllowedRole(user.role, NOTIFICATION_VIEW_ROLES);
}

export function isNotificationReadOnlyUser(
  user: Pick<User, "role"> | null,
): boolean {
  return user?.role === "warehouse_staff";
}

/** Roles that may retry/resend failed notifications (stricter than view). */
const NOTIFICATION_RETRY_ROLES: UserRole[] = [
  "org_admin",
  "admin",
  "logistics_manager",
  "manufacturer",
  "super_admin",
];

export function canRetryNotifications(
  user: Pick<User, "role" | "tenant_id"> | null,
): boolean {
  if (!user) return false;
  if (!canAccessNotificationsPage(user)) return false;
  if (isNotificationReadOnlyUser(user)) return false;
  if (isPlatformAdminRole(user.role)) return false;
  return userHasAllowedRole(user.role, NOTIFICATION_RETRY_ROLES);
}
