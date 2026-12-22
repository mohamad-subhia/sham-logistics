import { AuthTokens, type User, type UserRole } from "@/types/index";
import { jwtDecode } from "jwt-decode";
import { sanitizeUserForClient } from "@/lib/sanitizeUser";
import {
  isCompanyTenantCustomer,
  isOrgAdminRole,
  isPlatformAdminRole,
  isRecipientPortalCustomer,
  isLogisticsLikeRole,
} from "@/lib/roleAccess";

export function getTokens(): AuthTokens | null {
  if (typeof window === "undefined") return null;
  const tokens = localStorage.getItem("auth_tokens");
  return tokens ? JSON.parse(tokens) : null;
}

/**
 * Tokens live in localStorage (existing app pattern). Never log or render them.
 * Prefer HttpOnly cookies in a future auth hardening pass to reduce XSS impact.
 */
export function setTokens(tokens: AuthTokens): void {
  if (typeof window === "undefined") return;
  localStorage.setItem("auth_tokens", JSON.stringify(tokens));
}

export function clearTokens(): void {
  if (typeof window === "undefined") return;
  localStorage.removeItem("auth_tokens");
  localStorage.removeItem("user");
}

export function isAuthenticated(): boolean {
  const tokens = getTokens();
  if (!tokens?.access_token) return false;

  try {
    const decoded = jwtDecode<{ exp: number }>(tokens.access_token);
    return decoded.exp * 1000 > Date.now();
  } catch {
    return false;
  }
}

export function getUser(): User | null {
  if (typeof window === "undefined") return null;
  const user = localStorage.getItem("user");
  if (!user) return null;
  try {
    return sanitizeUserForClient(JSON.parse(user));
  } catch {
    return null;
  }
}

export function setUser(user: User): void {
  if (typeof window === "undefined") return;
  localStorage.setItem("user", JSON.stringify(sanitizeUserForClient(user)));
}

/**
 * Default post-login / post-register destination.
 *
 * - manufacturer (legacy): same as logistics_manager — dashboard (preserves prior UX).
 * - customer with tenant_id: dashboard (org-scoped customer; tenant APIs apply).
 * - standalone recipient customer (no tenant): /customer portal.
 */
export function getRoleRedirect(
  user: Pick<User, "role" | "tenant_id" | "pending_activation">,
): string {
  if (user.pending_activation) {
    return "/dashboard/pending-activation";
  }

  if (isRecipientPortalCustomer(user)) {
    return "/customer";
  }

  if (isPlatformAdminRole(user.role)) {
    return "/admin";
  }

  if (isOrgAdminRole(user.role)) {
    return "/dashboard";
  }

  if (user.role === "logistics_manager" || user.role === "warehouse_staff") {
    return "/dashboard";
  }

  /** Legacy alias — treated like logistics_manager for routing. */
  if (user.role === "manufacturer") {
    return "/dashboard";
  }

  if (user.role === "driver") {
    return "/driver";
  }

  if (isCompanyTenantCustomer(user)) {
    return "/dashboard";
  }

  return "/dashboard";
}

const ROUTES_ANON = [
  "/",
  "/login",
  "/register",
  "/register/customer",
  "/forbidden",
  "/auth/oauth/callback",
] as const;

/** Branded paths available to authenticated users (coarse; UX hint only). */
export function canAccessRoute(userRole: string, route: string): boolean {
  const r = userRole as UserRole;

  if (ROUTES_ANON.includes(route as (typeof ROUTES_ANON)[number])) return true;
  if (route.startsWith("/tracking/")) return true;

  if (isPlatformAdminRole(r)) {
    return (
      ["/", "/admin", "/login", "/forbidden"].includes(route) ||
      route.startsWith("/admin")
    );
  }

  if (
    isOrgAdminRole(r) ||
    r === "logistics_manager" ||
    r === "warehouse_staff" ||
    isLogisticsLikeRole(r)
  ) {
    return (
      ["/", "/dashboard", "/login", "/forbidden"].includes(route) ||
      route.startsWith("/dashboard")
    );
  }

  if (r === "driver") {
    return ["/", "/driver", "/login", "/forbidden"].includes(route);
  }

  if (r === "customer") {
    return (
      ["/", "/customer", "/dashboard", "/login", "/forbidden"].includes(
        route,
      ) ||
      route.startsWith("/customer") ||
      route.startsWith("/dashboard")
    );
  }

  return true;
}
