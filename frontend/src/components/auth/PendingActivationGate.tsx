"use client";

import { useEffect } from "react";
import { usePathname, useRouter } from "next/navigation";
import { useAuth } from "@/context/AuthContext";
import { getRoleRedirect } from "@/lib/auth";
import { isPlatformAdminRole } from "@/lib/roleAccess";

/**
 * Redirects tenants awaiting activation away from the main dashboard.
 * Sales/platform admins are not gated.
 */
export function PendingActivationGate({
  children,
}: {
  children: React.ReactNode;
}) {
  const { user } = useAuth();
  const pathname = usePathname();
  const router = useRouter();

  useEffect(() => {
    if (!user?.pending_activation) return;
    if (isPlatformAdminRole(user.role)) return;
    if (pathname === "/dashboard/pending-activation") return;
    router.replace("/dashboard/pending-activation");
  }, [pathname, router, user]);

  useEffect(() => {
    if (!user || user.pending_activation) return;
    if (pathname === "/dashboard/pending-activation") {
      router.replace(getRoleRedirect(user));
    }
  }, [pathname, router, user]);

  return <>{children}</>;
}
