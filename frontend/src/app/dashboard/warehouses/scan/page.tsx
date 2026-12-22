"use client";

import { ScanLine } from "lucide-react";
import { WarehouseScannerPanel } from "@/components/warehouses/WarehouseScannerPanel";
import { PermissionDenied } from "@/components/PermissionDenied";
import { PageHeader } from "@/components/ui/PageHeader";
import { SectionCard } from "@/components/ui/SectionCard";
import { useAuth } from "@/context/AuthContext";
import { useLanguage } from "@/context/LanguageContext";
import { getRoleRedirect } from "@/lib/auth";
import { canAccessWarehouseOps } from "@/lib/warehouseOpsPermissions";

export default function WarehouseScanPage() {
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
    <div className="mx-auto max-w-[900px] space-y-6">
      <PageHeader
        eyebrow={t("warehouse.eyebrow")}
        eyebrowIcon={ScanLine}
        title={t("warehouseOps.scanTitle")}
        description={t("warehouseOps.scanDesc")}
      />
      <SectionCard
        title={t("warehouseOps.scanTitle")}
        icon={ScanLine}
        tone="accent"
      >
        <WarehouseScannerPanel />
      </SectionCard>
    </div>
  );
}
