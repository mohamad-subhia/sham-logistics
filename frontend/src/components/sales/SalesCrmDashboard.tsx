"use client";

import { useEffect, useState } from "react";
import { Loader2, Mail, Target, Users } from "lucide-react";
import { KpiCard } from "@/components/dashboard/KpiCard";
import { FormAlert } from "@/components/ui/FormAlert";
import { useLanguage } from "@/context/LanguageContext";
import { salesCrmApi, type SalesDashboard } from "@/lib/api/salesCrmApi";
import { apiErrorFromUnknown } from "@/lib/utils";

export function SalesCrmDashboard() {
  const { t } = useLanguage();
  const [data, setData] = useState<SalesDashboard | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const dash = await salesCrmApi.getDashboard();
        if (!cancelled) setData(dash);
      } catch (err) {
        if (!cancelled)
          setError(apiErrorFromUnknown(err, t("salesCrm.dashboardFailed")));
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

  if (error || !data)
    return error ? <FormAlert tone="error">{error}</FormAlert> : null;

  return (
    <div className="space-y-6">
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <KpiCard
          label={t("salesCrm.newInquiries")}
          value={data.new_inquiries}
          icon={Mail}
        />
        <KpiCard
          label={t("salesCrm.openLeads")}
          value={data.open_leads}
          icon={Target}
        />
        <KpiCard
          label={t("salesCrm.pendingActivations")}
          value={data.pending_activations}
          icon={Users}
        />
        <KpiCard
          label={t("salesCrm.convertedLeads")}
          value={data.converted_leads}
          icon={Target}
        />
      </div>
    </div>
  );
}
