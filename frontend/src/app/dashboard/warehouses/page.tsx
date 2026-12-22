"use client";

import Link from "next/link";
import { ChevronRight, Package, Warehouse } from "lucide-react";

import { WarehousesPanel } from "@/components/warehouses/WarehousesPanel";
import { PermissionDenied } from "@/components/PermissionDenied";
import { Button } from "@/components/ui/Button";
import { PageHeader } from "@/components/ui/PageHeader";
import { SectionCard } from "@/components/ui/SectionCard";
import { StatPill } from "@/components/ui/StatPill";
import { useAuth } from "@/context/AuthContext";
import { useLanguage } from "@/context/LanguageContext";
import { getRoleRedirect } from "@/lib/auth";
import { WAREHOUSE_API_AVAILABLE } from "@/lib/api/warehouseApi";
import {
  canAccessWarehousesPage,
  canManageWarehouses,
  isWarehouseStaffUser,
} from "@/lib/warehousePermissions";
import { WarehouseUnavailablePanel } from "@/components/warehouses/WarehouseUnavailablePanel";

export default function WarehousesPage() {
  const { user } = useAuth();
  const { t, language } = useLanguage();
  const chev = language === "ar" ? "rotate-180" : "";

  if (!user) {
    return (
      <div className="flex min-h-[40vh] items-center justify-center text-text-muted">
        {t("common.loadingWorkspace")}
      </div>
    );
  }

  if (!canAccessWarehousesPage(user)) {
    return <PermissionDenied reason="role" homeHref={getRoleRedirect(user)} />;
  }

  const readOnly = isWarehouseStaffUser(user) || !canManageWarehouses(user);

  return (
    <div className="mx-auto max-w-[1400px] space-y-6">
      <PageHeader
        eyebrow={t("warehouse.eyebrow")}
        eyebrowIcon={Warehouse}
        title={t("warehouse.title")}
        description={t("warehouse.descLive")}
        meta={
          readOnly ? (
            <StatPill
              label={t("common.status")}
              value={t("warehouse.readOnly")}
              tone="info"
            />
          ) : undefined
        }
        actions={
          <Link href="/dashboard/shipments">
            <Button variant="outline" size="md">
              <Package size={16} />
              {t("warehouse.viewShipments")}
              <ChevronRight size={16} className={chev} />
            </Button>
          </Link>
        }
      />

      <SectionCard
        title={t("warehouse.listTitle")}
        description={t("warehouse.listDescLive")}
        icon={Warehouse}
        tone="accent"
      >
        {WAREHOUSE_API_AVAILABLE ? (
          <WarehousesPanel readOnly={readOnly} />
        ) : (
          <WarehouseUnavailablePanel />
        )}
      </SectionCard>
    </div>
  );
}
