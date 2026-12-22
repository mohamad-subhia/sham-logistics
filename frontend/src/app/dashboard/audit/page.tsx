"use client";

import { ProtectedRoute } from "@/components/ProtectedRoute";
import { AuditExplorerPage } from "@/components/audit/AuditExplorerPage";

export default function DashboardAuditPage() {
  return (
    <ProtectedRoute
      tenantOnly
      allowedRoles={["org_admin", "admin", "logistics_manager"]}
    >
      <AuditExplorerPage />
    </ProtectedRoute>
  );
}
