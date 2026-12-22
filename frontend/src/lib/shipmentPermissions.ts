import type { User, UserRole } from "@/types/index";
import { userHasAllowedRole } from "@/lib/roleAccess";

/** Roles that may create shipments in the UI (warehouse staff excluded by product policy). */
const CREATE_SHIPMENT_ROLES = [
  "org_admin",
  "admin",
  "super_admin",
  "platform_admin",
  "logistics_manager",
  "manufacturer",
] as const as UserRole[];

/** Same as backend PATCH /shipments/:id/status (except UI omits platform-only edge cases). */
const STATUS_UPDATE_ROLES = [
  "org_admin",
  "admin",
  "super_admin",
  "platform_admin",
  "logistics_manager",
  "manufacturer",
  "warehouse_staff",
  "dispatch_manager",
  "dispatcher",
] as const as UserRole[];

/** Product policy: who may assign a driver in the UI. */
const ASSIGN_DRIVER_ROLES = [
  "org_admin",
  "admin",
  "super_admin",
  "platform_admin",
  "logistics_manager",
  "manufacturer",
  "dispatch_manager",
  "dispatcher",
] as const as UserRole[];

/** Notifications, QR, and editable customer contact fields. */
const MANAGE_SHIPMENT_COMMS_ROLES = ASSIGN_DRIVER_ROLES;

export function canCreateShipmentInUi(
  user: Pick<User, "role"> | null,
): boolean {
  if (!user) return false;
  return userHasAllowedRole(user.role, [...CREATE_SHIPMENT_ROLES]);
}

export function canUpdateShipmentStatusInUi(
  user: Pick<User, "role"> | null,
): boolean {
  if (!user) return false;
  return userHasAllowedRole(user.role, [...STATUS_UPDATE_ROLES]);
}

/** Tenant-scoped managers may assign drivers (see backend mismatch notes in Phase 4 report). */
export function canAssignDriverInUi(user: Pick<User, "role"> | null): boolean {
  if (!user) return false;
  return userHasAllowedRole(user.role, [...ASSIGN_DRIVER_ROLES]);
}

export function canManageShipmentCommsInUi(
  user: Pick<User, "role"> | null,
): boolean {
  if (!user) return false;
  return userHasAllowedRole(user.role, [...MANAGE_SHIPMENT_COMMS_ROLES]);
}

/** Internal UUID block — tenant managers only; hidden from drivers, warehouse staff, and customers. */
const INTERNAL_ID_VIEW_ROLES = [
  "org_admin",
  "admin",
  "logistics_manager",
  "manufacturer",
  "platform_admin",
  "super_admin",
] as const as UserRole[];

export function canViewShipmentInternalIds(
  user: Pick<User, "role"> | null,
): boolean {
  if (!user) return false;
  return userHasAllowedRole(user.role, [...INTERNAL_ID_VIEW_ROLES]);
}

/** Pricing on detail: hide for end-customer role. */
export function canViewShipmentPricingOnDetail(
  user: Pick<User, "role"> | null,
): boolean {
  if (!user) return false;
  return user.role !== "customer";
}

/** Load driver directory for filters (not for tenant customers). */
export function canUseDriverShipmentFilters(
  user: Pick<User, "role"> | null,
): boolean {
  if (!user) return false;
  if (user.role === "customer") return false;
  return true;
}
