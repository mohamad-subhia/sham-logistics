"use client";

import { Warehouse, LayoutDashboard } from "lucide-react";
import { WarehouseManagerDashboard } from "@/components/warehouses/WarehouseManagerDashboard";
import { WarehouseTaskBoard } from "@/components/warehouses/WarehouseTaskBoard";
import { PermissionDenied } from "@/components/PermissionDenied";
import { PageHeader } from "@/components/ui/PageHeader";
import { SectionCard } from "@/components/ui/SectionCard";
import { useAuth } from "@/context/AuthContext";
import { useLanguage } from "@/context/LanguageContext";
import { getRoleRedirect } from "@/lib/auth";
import {
  canAccessWarehouseOps,
  isWarehouseStaffOnly,
  shouldShowManagerDashboard,
} from "@/lib/warehouseOpsPermissions";

export default function WarehouseOperationsPage() {
  const { user } = useAuth();
  const { t } = useLanguage();

  if (!user) {
    return (
      <div className="flex min-h-[40vh] items-center justify-center text-text-muted">
        {t("common.loadingWorkspace")}
      </div>
    );
  }

  if (!canAccessWarehouseOps(user)) {
    return <PermissionDenied reason="role" homeHref={getRoleRedirect(user)} />;
  }

  const managerView = shouldShowManagerDashboard(user);
  const staffOnly = isWarehouseStaffOnly(user);

  return (
    <div className="mx-auto max-w-[1400px] space-y-6">
      <PageHeader
        eyebrow={t("warehouse.eyebrow")}
        eyebrowIcon={Warehouse}
        title={t("warehouseOps.operationsTitle")}
        description={t("warehouseOps.operationsDesc")}
      />

      {managerView ? (
        <SectionCard
          title={t("warehouseOps.managerDashboard")}
          description={t("warehouseOps.managerDashboardDesc")}
          icon={LayoutDashboard}
        >
          <WarehouseManagerDashboard />
        </SectionCard>
      ) : null}

      {staffOnly || !managerView ? (
        <SectionCard
          title={t("warehouseOps.staffTasks")}
          description={t("warehouseOps.staffTasksDesc")}
          icon={Warehouse}
        >
          <WarehouseTaskBoard user={user} />
        </SectionCard>
      ) : null}
    </div>
  );
}
