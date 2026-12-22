"use client";

import { useEffect, useState } from "react";
import { Loader2, Shield, Users } from "lucide-react";
import { KpiCard } from "@/components/dashboard/KpiCard";
import { Badge } from "@/components/ui/Badge";
import { FormAlert } from "@/components/ui/FormAlert";
import { useLanguage } from "@/context/LanguageContext";
import {
  dispatchOpsApi,
  type DispatchManagerDashboard,
} from "@/lib/api/dispatchOpsApi";
import { apiErrorFromUnknown } from "@/lib/utils";

export function DispatchManagerDashboard() {
  const { t } = useLanguage();
  const [data, setData] = useState<DispatchManagerDashboard | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      setLoading(true);
      try {
        const dash = await dispatchOpsApi.getManagerDashboard();
        if (!cancelled) setData(dash);
      } catch (err) {
        if (!cancelled)
          setError(apiErrorFromUnknown(err, t("dispatchOps.dashboardFailed")));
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
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <KpiCard
          label={t("dispatchOps.dispatchers")}
          value={data.dispatcher_count}
          icon={Users}
        />
        <KpiCard
          label={t("dispatchOps.activeDispatchers")}
          value={data.active_dispatchers}
          icon={Users}
        />
        <KpiCard
          label={t("dispatchOps.assignmentsToday")}
          value={data.assignments_today}
          icon={Shield}
        />
        <KpiCard
          label={t("dispatchOps.onTimeRate")}
          value={`${Math.round(data.on_time_rate * 100)}%`}
          icon={Shield}
        />
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <div className="rounded-xl border border-border-light bg-bg-card p-4">
          <h3 className="mb-3 text-sm font-semibold">
            {t("dispatchOps.dispatcherMonitoring")}
          </h3>
          <ul className="space-y-2">
            {data.dispatchers.map((d) => (
              <li
                key={d.id}
                className="flex items-center justify-between text-sm"
              >
                <span>
                  {d.full_name}{" "}
                  <span className="text-xs text-text-muted">({d.role})</span>
                </span>
                <Badge variant={d.is_available ? "success" : "warning"}>
                  {d.active_shipments} {t("dispatchOps.shipments")}
                </Badge>
              </li>
            ))}
          </ul>
        </div>
        <div className="rounded-xl border border-border-light bg-bg-card p-4">
          <h3 className="mb-3 text-sm font-semibold">
            {t("dispatchOps.openEscalations")}
          </h3>
          {data.escalations.length === 0 ? (
            <p className="text-sm text-text-muted">
              {t("dispatchOps.noEscalations")}
            </p>
          ) : (
            <ul className="space-y-2">
              {data.escalations.map((e) => (
                <li key={e.id} className="text-sm">
                  <div className="font-medium">
                    {e.tracking_number ?? e.shipment_id}
                  </div>
                  <div className="text-xs text-text-muted">{e.reason}</div>
                  <Badge variant="warning" className="mt-1">
                    {e.priority}
                  </Badge>
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>
    </div>
  );
}
