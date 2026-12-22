import type { UserRole } from "@/types/index";

/** Frontend permission keys aligned with backend Permission enum values. */
export type PermissionKey =
  | "users:view"
  | "users:create"
  | "users:edit"
  | "users:assign_role"
  | "users:deactivate"
  | "users:reset_password"
  | "billing:view"
  | "billing:manage"
  | "shipments:view"
  | "shipments:create"
  | "shipments:update_status"
  | "shipments:assign_driver"
  | "warehouse:view"
  | "warehouse:view_assigned"
  | "warehouse:manage"
  | "warehouse:package_handle"
  | "dispatch:assign_drivers"
  | "dispatch:update_notes"
  | "dispatch:manage_teams"
  | "platform:manage_crm"
  | "platform:respond_contact"
  | "audit:view"
  | "org_analytics:view";

/** Static subset for UI matrix preview (full matrix loaded from API). */
export const PERMISSION_GROUPS: {
  labelKey: string;
  permissions: PermissionKey[];
}[] = [
  {
    labelKey: "users.permissionGroup.users",
    permissions: [
      "users:view",
      "users:create",
      "users:edit",
      "users:assign_role",
      "users:deactivate",
      "users:reset_password",
    ],
  },
  {
    labelKey: "users.permissionGroup.operations",
    permissions: [
      "shipments:view",
      "shipments:create",
      "shipments:update_status",
      "shipments:assign_driver",
      "warehouse:view",
      "warehouse:package_handle",
      "dispatch:assign_drivers",
    ],
  },
  {
    labelKey: "users.permissionGroup.platform",
    permissions: ["platform:manage_crm", "platform:respond_contact"],
  },
  {
    labelKey: "users.permissionGroup.billing",
    permissions: ["billing:view", "billing:manage"],
  },
];

export const HIGHLIGHT_ROLES: UserRole[] = [
  "warehouse_staff",
  "dispatcher",
  "sales_agent",
  "org_admin",
];
