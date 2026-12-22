"use client";

import { useEffect, useState } from "react";
import {
  AlertTriangle,
  ArrowDownToLine,
  ArrowUpFromLine,
  Loader2,
  Users,
} from "lucide-react";
import { KpiCard } from "@/components/dashboard/KpiCard";
import { Badge } from "@/components/ui/Badge";
import { FormAlert } from "@/components/ui/FormAlert";
import { useLanguage } from "@/context/LanguageContext";
import {
  warehouseOpsApi,
  type ManagerDashboard,
} from "@/lib/api/warehouseOpsApi";
import { apiErrorFromUnknown } from "@/lib/utils";

export function WarehouseManagerDashboard() {
  const { t } = useLanguage();
  const [data, setData] = useState<ManagerDashboard | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      setLoading(true);
      try {
        const dash = await warehouseOpsApi.getManagerDashboard();
        if (!cancelled) setData(dash);
      } catch (err) {
        if (!cancelled)
          setError(apiErrorFromUnknown(err, t("warehouseOps.dashboardFailed")));
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [t]);

  if (loading) {
    return (
      <div className="flex items-center justify-center gap-2 py-12 text-text-muted">
        <Loader2 size={18} className="animate-spin" />
        {t("common.loading")}
      </div>
    );
  }

  if (error || !data) {
    return error ? <FormAlert tone="danger">{error}</FormAlert> : null;
  }

  return (
    <div className="space-y-6">
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <KpiCard
          label={t("warehouseOps.inbound")}
          value={String(data.inbound_shipments)}
          icon={ArrowDownToLine}
          accent="info"
        />
        <KpiCard
          label={t("warehouseOps.outbound")}
          value={String(data.outbound_shipments)}
          icon={ArrowUpFromLine}
          accent="accent"
        />
        <KpiCard
          label={t("warehouseOps.delayed")}
          value={String(data.delayed_shipments)}
          icon={AlertTriangle}
          accent="warning"
        />
        <KpiCard
          label={t("warehouseOps.staff")}
          value={String(data.assigned_staff)}
          icon={Users}
          accent="success"
        />
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <div className="rounded-xl border border-border-light bg-bg-card p-4">
          <h3 className="font-semibold">{t("warehouseOps.capacity")}</h3>
          <p className="mt-2 text-2xl font-bold">
            {data.capacity_used} / {data.capacity_total || "—"}
          </p>
          <p className="text-sm text-text-muted">
            {t("warehouseOps.pendingTasks")}: {data.pending_tasks}
          </p>
        </div>
        <div className="rounded-xl border border-border-light bg-bg-card p-4">
          <h3 className="font-semibold">{t("warehouseOps.alerts")}</h3>
          <ul className="mt-3 space-y-2">
            {data.alerts.length === 0 ? (
              <li className="text-sm text-text-muted">
                {t("warehouseOps.noAlerts")}
              </li>
            ) : (
              data.alerts.map((a, i) => (
                <li key={i} className="flex items-center gap-2 text-sm">
                  <Badge
                    variant={a.severity === "danger" ? "danger" : "warning"}
                  >
                    {a.type}
                  </Badge>
                  {a.count ?? a.utilization_pct}
                </li>
              ))
            )}
          </ul>
        </div>
      </div>

      <div className="overflow-x-auto rounded-xl border border-border-light">
        <table className="min-w-full text-sm">
          <thead>
            <tr className="border-b border-border-light bg-bg-secondary/50 text-text-muted">
              <th className="px-4 py-3 text-start">
                {t("warehouse.listTitle")}
              </th>
              <th className="px-4 py-3 text-start">
                {t("warehouseOps.inbound")}
              </th>
              <th className="px-4 py-3 text-start">
                {t("warehouseOps.outbound")}
              </th>
              <th className="px-4 py-3 text-start">
                {t("warehouseOps.utilization")}
              </th>
            </tr>
          </thead>
          <tbody>
            {data.warehouses.map((wh) => (
              <tr key={wh.id} className="border-t border-border-light/70">
                <td className="px-4 py-3 font-medium">{wh.name}</td>
                <td className="px-4 py-3">{wh.inbound}</td>
                <td className="px-4 py-3">{wh.outbound}</td>
                <td className="px-4 py-3">
                  {wh.utilization_pct != null ? `${wh.utilization_pct}%` : "—"}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
