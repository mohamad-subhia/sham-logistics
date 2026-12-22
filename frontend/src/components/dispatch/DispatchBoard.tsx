"use client";

import { useEffect, useState } from "react";
import { AlertTriangle, Loader2, Route, Truck, Users } from "lucide-react";
import { KpiCard } from "@/components/dashboard/KpiCard";
import { FormAlert } from "@/components/ui/FormAlert";
import { useLanguage } from "@/context/LanguageContext";
import {
  dispatchOpsApi,
  type DispatcherDashboard,
} from "@/lib/api/dispatchOpsApi";
import { apiErrorFromUnknown } from "@/lib/utils";

export function DispatchBoard() {
  const { t } = useLanguage();
  const [data, setData] = useState<DispatcherDashboard | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      setLoading(true);
      try {
        const dash = await dispatchOpsApi.getDispatcherDashboard();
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
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6">
        <KpiCard
          label={t("dispatchOps.activeDrivers")}
          value={data.active_drivers}
          icon={Truck}
        />
        <KpiCard
          label={t("dispatchOps.delayed")}
          value={data.delayed_shipments}
          icon={AlertTriangle}
        />
        <KpiCard
          label={t("dispatchOps.aiRisk")}
          value={data.ai_risk_shipments}
          icon={AlertTriangle}
        />
        <KpiCard
          label={t("dispatchOps.queue")}
          value={data.queue_size}
          icon={Users}
        />
        <KpiCard
          label={t("dispatchOps.conflicts")}
          value={data.route_conflicts}
          icon={Route}
        />
        <KpiCard
          label={t("dispatchOps.escalations")}
          value={data.open_escalations}
          icon={AlertTriangle}
        />
      </div>

      <div className="grid gap-4 lg:grid-cols-3">
        <PreviewList
          title={t("dispatchOps.queuePreview")}
          items={data.queue_preview}
          t={t}
        />
        <PreviewList
          title={t("dispatchOps.delayedPreview")}
          items={data.delayed_preview}
          t={t}
        />
        <PreviewList
          title={t("dispatchOps.aiRiskPreview")}
          items={data.ai_risk_preview}
          t={t}
        />
      </div>
    </div>
  );
}

function PreviewList({
  title,
  items,
  t,
}: {
  title: string;
  items: Array<{
    tracking_number: string;
    description: string;
    status: string;
  }>;
  t: (key: string) => string;
}) {
  return (
    <div className="rounded-xl border border-border-light bg-bg-card p-4">
      <h3 className="mb-3 text-sm font-semibold text-text-primary">{title}</h3>
      {items.length === 0 ? (
        <p className="text-sm text-text-muted">{t("dispatchOps.noItems")}</p>
      ) : (
        <ul className="space-y-2">
          {items.map((item) => (
            <li key={item.tracking_number} className="text-sm">
              <div className="font-medium">{item.tracking_number}</div>
              <div className="text-xs text-text-muted">{item.description}</div>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
