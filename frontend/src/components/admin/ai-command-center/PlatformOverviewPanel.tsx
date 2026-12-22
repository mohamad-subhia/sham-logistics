"use client";

import { motion } from "framer-motion";
import { useLanguage } from "@/context/LanguageContext";
import type {
  AiCommandCenterOverview,
  TopRiskShipment,
} from "@/types/aiCommandCenter";
import { riskSignalColor } from "@/lib/aiCommandCenterUi";
import { adminInsetSurface, adminPanelSurface } from "@/lib/adminUi";

interface PlatformOverviewPanelProps {
  overview: AiCommandCenterOverview | null;
  tenantFilter: string;
  tenants: Array<{ id: string; name: string }>;
  onTenantFilter: (id: string) => void;
  onSelectShipment: (id: string) => void;
  onOpenAnalysis: (item: TopRiskShipment) => void;
  loading?: boolean;
}

export function PlatformOverviewPanel({
  overview,
  tenantFilter,
  tenants,
  onTenantFilter,
  onSelectShipment,
  onOpenAnalysis,
  loading,
}: PlatformOverviewPanelProps) {
  const { t } = useLanguage();

  const kpis = overview
    ? [
        { label: t("adminAi.kpi.active"), value: overview.active_shipments },
        {
          label: t("adminAi.kpi.analysesToday"),
          value: overview.ai_analyses_today,
        },
        {
          label: t("adminAi.kpi.costToday"),
          value: `$${overview.ai_cost_today_usd.toFixed(4)}`,
        },
        {
          label: t("adminAi.kpi.costMonth"),
          value: `$${overview.ai_cost_month_usd.toFixed(2)}`,
        },
        {
          label: t("adminAi.kpi.confidence"),
          value: `${overview.average_confidence.toFixed(0)}%`,
        },
        {
          label: t("adminAi.kpi.accuracy"),
          value: `${overview.delay_prediction_accuracy.toFixed(0)}%`,
        },
      ]
    : [];

  return (
    <div className={`flex h-full flex-col gap-4 ${adminPanelSurface}`}>
      <div>
        <p className="text-[10px] font-semibold uppercase tracking-[0.2em] text-accent">
          {t("adminAi.left.title")}
        </p>
        <label className="mt-3 block text-xs font-medium text-text-secondary">
          {t("adminAi.tenantFilter")}
          <select
            value={tenantFilter}
            onChange={(e) => onTenantFilter(e.target.value)}
            className="mt-1 w-full rounded-lg border border-border-light bg-bg-secondary px-2 py-2 text-sm"
          >
            <option value="">{t("adminAi.allTenants")}</option>
            {tenants.map((tn) => (
              <option key={tn.id} value={tn.id}>
                {tn.name}
              </option>
            ))}
          </select>
        </label>
      </div>

      {loading ? (
        <div className="flex-1 animate-pulse rounded-xl bg-bg-secondary/60" />
      ) : (
        <>
          <div className="grid grid-cols-2 gap-2">
            {kpis.map((k, i) => (
              <motion.div
                key={k.label}
                initial={{ opacity: 0, y: 8 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ delay: i * 0.04 }}
                className={`${adminInsetSurface} px-3 py-2`}
              >
                <p className="text-[10px] font-medium text-text-secondary">
                  {k.label}
                </p>
                <p className="text-lg font-semibold text-text-primary tabular-nums">
                  {k.value}
                </p>
              </motion.div>
            ))}
          </div>

          <div className="flex-1 min-h-0">
            <p className="text-xs font-semibold text-text-secondary mb-2">
              {t("adminAi.topRisk")}
            </p>
            <ul className="space-y-2 max-h-[320px] overflow-y-auto pe-1">
              {(overview?.top_risk_shipments ?? []).map((item) => {
                const color = riskSignalColor(
                  item.risk_score,
                  item.delay_probability,
                );
                return (
                  <li key={item.shipment_id}>
                    <button
                      type="button"
                      onClick={() => {
                        onSelectShipment(item.shipment_id);
                        onOpenAnalysis(item);
                      }}
                      className={`w-full ${adminInsetSurface} px-3 py-2.5 text-start transition hover:border-accent/50 hover:bg-accent/5`}
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-mono text-xs font-semibold">
                          {item.tracking_number}
                        </span>
                        <span
                          className="h-2 w-2 rounded-full shrink-0"
                          style={{
                            backgroundColor: color,
                            boxShadow: `0 0 8px ${color}`,
                          }}
                        />
                      </div>
                      <p className="text-[11px] text-text-secondary mt-0.5 truncate">
                        {item.tenant_name}
                      </p>
                      <div className="mt-1.5 flex flex-wrap gap-2 text-[11px] font-medium text-text-primary">
                        <span>
                          {t("adminAi.risk")}:{" "}
                          {(item.risk_score * 100).toFixed(0)}%
                        </span>
                        <span>
                          {t("adminAi.delay")}:{" "}
                          {(item.delay_probability * 100).toFixed(0)}%
                        </span>
                        <span>
                          {t("adminAi.conf")}:{" "}
                          {item.confidence_score.toFixed(0)}%
                        </span>
                      </div>
                    </button>
                  </li>
                );
              })}
            </ul>
          </div>
        </>
      )}
    </div>
  );
}
