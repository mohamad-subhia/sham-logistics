"use client";

/**
 * Platform admin shell — sidebar, topbar, role-gated layout for super-admin routes.
 */

import { useState } from "react";
import { AdminSidebar } from "@/components/admin/AdminSidebar";
import { Topbar } from "@/components/dashboard/Topbar";
import { PageBackground } from "@/components/ui/PageBackground";
import { ProtectedRoute } from "@/components/ProtectedRoute";

export default function AdminLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  const [mobileNavOpen, setMobileNavOpen] = useState(false);

  return (
    <ProtectedRoute allowedRoles={["platform_admin", "super_admin"]}>
      <div className="relative flex min-h-screen min-w-0 bg-bg-primary">
        <PageBackground />
        <AdminSidebar
          mobileOpen={mobileNavOpen}
          onMobileClose={() => setMobileNavOpen(false)}
        />
        <div className="flex min-w-0 flex-1 flex-col">
          <Topbar onOpenMobileNav={() => setMobileNavOpen(true)} />
          <main className="flex-1 overflow-x-hidden p-4 md:p-6 lg:p-8">
            {children}
          </main>
        </div>
      </div>
    </ProtectedRoute>
  );
}
