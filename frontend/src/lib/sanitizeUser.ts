import type { User, UserRole } from "@/types/index";

const ALLOWED_ROLES: UserRole[] = [
  "platform_admin",
  "org_admin",
  "logistics_manager",
  "warehouse_manager",
  "warehouse_staff",
  "dispatch_manager",
  "dispatcher",
  "sales_manager",
  "sales_agent",
  "driver",
  "customer",
  "super_admin",
  "admin",
  "manufacturer",
];

/**
 * Persist only fields safe for client storage / React state.
 * Strips password hashes, tokens, Stripe IDs, and other server-only attributes.
 */
export function sanitizeUserForClient(raw: unknown): User {
  if (!raw || typeof raw !== "object") {
    throw new Error("Invalid user payload");
  }
  const o = raw as Record<string, unknown>;
  const roleRaw = String(o.role ?? "customer");
  const role = (
    ALLOWED_ROLES.includes(roleRaw as UserRole) ? roleRaw : "customer"
  ) as UserRole;

  return {
    id: String(o.id ?? ""),
    email: String(o.email ?? ""),
    full_name: String(o.full_name ?? ""),
    role,
    tenant_id:
      o.tenant_id === null || o.tenant_id === undefined
        ? null
        : String(o.tenant_id),
    is_active: Boolean(o.is_active ?? true),
    is_verified: Boolean(o.is_verified ?? false),
    pending_activation: Boolean(o.pending_activation ?? false),
    avatar_url:
      typeof o.avatar_url === "string" && o.avatar_url.trim()
        ? o.avatar_url.trim()
        : undefined,
    created_at: String(o.created_at ?? new Date().toISOString()),
  };
}
