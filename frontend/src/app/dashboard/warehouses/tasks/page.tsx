"use client";

import { ClipboardList } from "lucide-react";
import { WarehouseTaskBoard } from "@/components/warehouses/WarehouseTaskBoard";
import { PermissionDenied } from "@/components/PermissionDenied";
import { PageHeader } from "@/components/ui/PageHeader";
import { SectionCard } from "@/components/ui/SectionCard";
import { useAuth } from "@/context/AuthContext";
import { useLanguage } from "@/context/LanguageContext";
import { getRoleRedirect } from "@/lib/auth";
import { canAccessWarehouseOps } from "@/lib/warehouseOpsPermissions";

export default function WarehouseTasksPage() {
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

  return (
    <div className="mx-auto max-w-[1400px] space-y-6">
      <PageHeader
        eyebrow={t("warehouse.eyebrow")}
        eyebrowIcon={ClipboardList}
        title={t("warehouseOps.tasksTitle")}
        description={t("warehouseOps.tasksDesc")}
      />
      <SectionCard title={t("warehouseOps.taskBoard")} icon={ClipboardList}>
        <WarehouseTaskBoard user={user} />
      </SectionCard>
    </div>
  );
}
