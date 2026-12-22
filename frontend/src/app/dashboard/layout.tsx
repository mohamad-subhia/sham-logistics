"use client";

import { useState } from "react";
import { ProtectedRoute } from "@/components/ProtectedRoute";
import { Sidebar } from "@/components/dashboard/Sidebar";
import { Topbar } from "@/components/dashboard/Topbar";
import { PageBackground } from "@/components/ui/PageBackground";
import { WorkspacePlanProvider } from "@/context/WorkspacePlanContext";
import { PendingActivationGate } from "@/components/auth/PendingActivationGate";

export default function DashboardLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  const [mobileNavOpen, setMobileNavOpen] = useState(false);

  return (
    <ProtectedRoute
      tenantOnly
      blockRoles={["driver"]}
      blockRedirectTo="/driver"
    >
      <WorkspacePlanProvider>
        <PendingActivationGate>
          <div className="relative flex min-h-screen min-w-0 bg-bg-primary">
            <PageBackground />
            <Sidebar
              mobileOpen={mobileNavOpen}
              onMobileClose={() => setMobileNavOpen(false)}
            />
            <div className="flex min-w-0 flex-1 flex-col">
              <Topbar onOpenMobileNav={() => setMobileNavOpen(true)} />
              <main className="flex-1 overflow-x-hidden p-3 sm:p-4 md:p-6 lg:p-8">
                {children}
              </main>
            </div>
          </div>
        </PendingActivationGate>
      </WorkspacePlanProvider>
    </ProtectedRoute>
  );
}
