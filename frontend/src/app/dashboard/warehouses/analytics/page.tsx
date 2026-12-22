"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { BarChart3, ChevronRight, Loader2 } from "lucide-react";
import { PermissionDenied } from "@/components/PermissionDenied";
import { PageHeader } from "@/components/ui/PageHeader";
import { SectionCard } from "@/components/ui/SectionCard";
import { useAuth } from "@/context/AuthContext";
import { useLanguage } from "@/context/LanguageContext";
import { getRoleRedirect } from "@/lib/auth";
import { warehouseApi } from "@/lib/api/warehouseApi";
import { warehouseOpsApi } from "@/lib/api/warehouseOpsApi";
import {
  canAccessWarehouseOps,
  canManageWarehouseOps,
} from "@/lib/warehouseOpsPermissions";
import { apiErrorFromUnknown } from "@/lib/utils";
import { FormAlert } from "@/components/ui/FormAlert";

export default function WarehouseAnalyticsPage() {
  const { user } = useAuth();
  const { t, language } = useLanguage();
  const [rows, setRows] = useState<
    Array<{
      id: string;
      name: string;
      inbound: number;
      outbound: number;
      utilization?: number | null;
    }>
  >([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const chev = language === "ar" ? "rotate-180" : "";

  useEffect(() => {
    let cancelled = false;
    (async () => {
      setLoading(true);
      try {
        const list = await warehouseApi.listWarehouses({
          limit: 100,
          active_only: true,
        });
        const analytics = await Promise.all(
          (list.items ?? []).map(async (wh) => {
            const a = await warehouseOpsApi.getWarehouseAnalytics(wh.id);
            return {
              id: wh.id,
              name: wh.name,
              inbound: a.inbound,
              outbound: a.outbound,
              utilization: a.utilization_pct,
            };
          }),
        );
        if (!cancelled) setRows(analytics);
      } catch (err) {
        if (!cancelled)
          setError(apiErrorFromUnknown(err, t("warehouseOps.analyticsFailed")));
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [t]);

  if (!user) {
    return (
      <div className="flex min-h-[40vh] items-center justify-center text-text-muted">
        {t("common.loadingWorkspace")}
      </div>
    );
  }

  if (!canAccessWarehouseOps(user) || !canManageWarehouseOps(user)) {
    return <PermissionDenied reason="role" homeHref={getRoleRedirect(user)} />;
  }

  return (
    <div className="mx-auto max-w-[1400px] space-y-6">
      <PageHeader
        eyebrow={t("warehouse.eyebrow")}
        eyebrowIcon={BarChart3}
        title={t("warehouseOps.analyticsTitle")}
        description={t("warehouseOps.analyticsDesc")}
      />
      <SectionCard title={t("warehouseOps.analyticsTitle")} icon={BarChart3}>
        {loading ? (
          <div className="flex items-center gap-2 py-12 text-text-muted">
            <Loader2 className="animate-spin" size={18} />
            {t("common.loading")}
          </div>
        ) : error ? (
          <FormAlert tone="danger">{error}</FormAlert>
        ) : (
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {rows.map((row) => (
              <Link
                key={row.id}
                href={`/dashboard/warehouses/${row.id}`}
                className="rounded-xl border border-border-light bg-bg-card p-4 transition hover:border-accent/40"
              >
                <div className="flex items-center justify-between">
                  <span className="font-semibold">{row.name}</span>
                  <ChevronRight size={16} className={chev} />
                </div>
                <div className="mt-3 grid grid-cols-2 gap-2 text-sm text-text-secondary">
                  <span>
                    {t("warehouseOps.inbound")}: {row.inbound}
                  </span>
                  <span>
                    {t("warehouseOps.outbound")}: {row.outbound}
                  </span>
                </div>
                <p className="mt-2 text-xs text-text-muted">
                  {t("warehouseOps.utilization")}:{" "}
                  {row.utilization != null ? `${row.utilization}%` : "—"}
                </p>
              </Link>
            ))}
          </div>
        )}
      </SectionCard>
    </div>
  );
}
