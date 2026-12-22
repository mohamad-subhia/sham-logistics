"use client";

import { useRouter } from "next/navigation";
import { ReactNode, useEffect } from "react";
import { useAuth } from "@/context/AuthContext";
import { useLanguage } from "@/context/LanguageContext";
import { getRoleRedirect } from "@/lib/auth";
import {
  resolvePortalOnlyConflict,
  resolveTenantOnlyConflict,
  userHasAllowedRole,
} from "@/lib/roleAccess";
import { PermissionDenied } from "@/components/PermissionDenied";
import type { UserRole } from "@/types/index";

interface ProtectedRouteProps {
  children: ReactNode;
  allowedRoles?: UserRole[];
  redirectTo?: string;
  /** Logistics / company pages: require tenant, or redirect platform admins to /admin. */
  tenantOnly?: boolean;
  /** Recipient portal: only standalone customers (no tenant). */
  portalOnly?: boolean;
  blockRoles?: UserRole[];
  blockRedirectTo?: string;
}

function LoadingScreen({ label }: { label: string }) {
  return (
    <div className="min-h-screen flex items-center justify-center bg-bg-primary">
      <div className="flex flex-col items-center gap-4">
        <div className="w-10 h-10 rounded-full border-2 border-accent border-t-transparent animate-spin" />
        <p className="text-text-secondary text-sm">{label}</p>
      </div>
    </div>
  );
}

export function ProtectedRoute({
  children,
  allowedRoles,
  redirectTo = "/login",
  tenantOnly = false,
  portalOnly = false,
  blockRoles,
  blockRedirectTo = "/",
}: ProtectedRouteProps) {
  const router = useRouter();
  const { user, isAuthenticated, isLoading } = useAuth();
  const { t } = useLanguage();

  useEffect(() => {
    if (isLoading) return;

    if (!isAuthenticated) {
      router.replace(redirectTo);
      return;
    }

    if (!user) return;

    if (blockRoles?.length && blockRoles.includes(user.role)) {
      router.replace(blockRedirectTo);
      return;
    }

    if (tenantOnly) {
      const tenantRes = resolveTenantOnlyConflict(user);
      if (tenantRes === "admin") router.replace("/admin");
      else if (tenantRes === "customer") router.replace("/customer");
      return;
    }

    if (portalOnly) {
      const portalRes = resolvePortalOnlyConflict(user);
      if (portalRes === "dashboard") router.replace("/dashboard");
    }
  }, [
    blockRedirectTo,
    blockRoles,
    isAuthenticated,
    isLoading,
    portalOnly,
    redirectTo,
    router,
    tenantOnly,
    user,
  ]);

  if (isLoading) {
    return <LoadingScreen label={t("common.loadingWorkspace")} />;
  }

  if (!isAuthenticated || !user) {
    return <LoadingScreen label={t("common.loadingWorkspace")} />;
  }

  if (blockRoles?.length && blockRoles.includes(user.role)) {
    return <LoadingScreen label={t("common.loadingWorkspace")} />;
  }

  if (tenantOnly) {
    const tenantRes = resolveTenantOnlyConflict(user);
    if (tenantRes === "admin" || tenantRes === "customer") {
      return <LoadingScreen label={t("common.loadingWorkspace")} />;
    }
    if (tenantRes === "forbidden-tenant") {
      return <PermissionDenied reason="tenant" homeHref="/" />;
    }
  }

  if (portalOnly) {
    const portalRes = resolvePortalOnlyConflict(user);
    if (portalRes === "dashboard") {
      return <LoadingScreen label={t("common.loadingWorkspace")} />;
    }
  }

  if (allowedRoles?.length && !userHasAllowedRole(user.role, allowedRoles)) {
    return <PermissionDenied reason="role" homeHref={getRoleRedirect(user)} />;
  }

  return <>{children}</>;
}
