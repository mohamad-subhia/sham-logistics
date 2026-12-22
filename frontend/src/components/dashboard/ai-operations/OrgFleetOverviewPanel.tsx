"use client";

import { motion } from "framer-motion";
import { useLanguage } from "@/context/LanguageContext";
import type { OrgAiOperationsOverview } from "@/types/orgAiOperations";
import type { TopRiskShipment } from "@/types/aiCommandCenter";
import { riskSignalColor } from "@/lib/aiCommandCenterUi";

function RingMetric({ value, label }: { value: number; label: string }) {
  const r = 40;
  const c = 2 * Math.PI * r;
  const offset = c - (value / 100) * c;
  return (
    <div className="flex flex-col items-center">
      <div className="relative h-24 w-24">
        <svg
          className="h-full w-full -rotate-90"
          viewBox="0 0 100 100"
          aria-hidden
        >
          <circle
            cx="50"
            cy="50"
            r={r}
            fill="none"
            stroke="currentColor"
            className="text-border-light/50"
            strokeWidth="7"
          />
          <circle
            cx="50"
            cy="50"
            r={r}
            fill="none"
            stroke="#34d399"
            strokeWidth="7"
            strokeLinecap="round"
            strokeDasharray={c}
            strokeDashoffset={offset}
          />
        </svg>
        <span className="absolute inset-0 flex items-center justify-center text-lg font-bold">
          {value.toFixed(0)}%
        </span>
      </div>
      <p className="mt-1 text-[10px] text-text-muted text-center">{label}</p>
    </div>
  );
}

interface OrgFleetOverviewPanelProps {
  overview: OrgAiOperationsOverview | null;
  loading?: boolean;
  onSelectShipment: (id: string) => void;
}

export function OrgFleetOverviewPanel({
  overview,
  loading,
  onSelectShipment,
}: OrgFleetOverviewPanelProps) {
  const { t } = useLanguage();

  const kpis = overview
    ? [
        { label: t("orgOps.kpi.active"), value: overview.active_shipments },
        { label: t("orgOps.kpi.delivered"), value: overview.delivered_today },
        { label: t("orgOps.kpi.delayed"), value: overview.delayed_shipments },
        { label: t("orgOps.kpi.drivers"), value: overview.drivers_online },
        {
          label: t("orgOps.kpi.warehouses"),
          value: overview.warehouses_active,
        },
        {
          label: t("orgOps.kpi.notifications"),
          value: overview.notifications_today,
        },
      ]
    : [];

  return (
    <div className="flex h-full flex-col gap-4 rounded-2xl border border-white/10 bg-bg-card/60 p-4 backdrop-blur-xl">
      <p className="text-[10px] font-semibold uppercase tracking-[0.2em] text-accent">
        {t("orgOps.left.title")}
      </p>

      {loading ? (
        <div className="flex-1 animate-pulse rounded-xl bg-bg-secondary/50" />
      ) : overview ? (
        <>
          <div className="grid grid-cols-2 gap-2">
            {kpis.map((k, i) => (
              <motion.div
                key={k.label}
                initial={{ opacity: 0, y: 6 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ delay: i * 0.03 }}
                className="rounded-xl border border-border-light/60 bg-bg-secondary/40 px-2 py-2"
              >
                <p className="text-[10px] text-text-muted">{k.label}</p>
                <p className="text-base font-semibold tabular-nums">
                  {k.value}
                </p>
              </motion.div>
            ))}
          </div>

          <div className="flex justify-around gap-2 py-2">
            <RingMetric
              value={overview.operations_health_score}
              label={t("orgOps.health")}
            />
            <RingMetric
              value={overview.eta_accuracy_percent}
              label={t("orgOps.etaAccuracy")}
            />
            <RingMetric
              value={overview.ai_prediction_accuracy_percent}
              label={t("orgOps.aiAccuracy")}
            />
          </div>

          <div className="rounded-xl border border-accent/20 bg-accent/5 p-3">
            <p className="text-[10px] uppercase tracking-wider text-accent mb-1">
              {t("orgOps.dailyBrief")}
            </p>
            <p className="text-xs text-text-secondary leading-relaxed">
              {overview.daily_briefing}
            </p>
          </div>

          <div className="flex-1 min-h-0">
            <p className="text-xs font-semibold mb-2">
              {t("orgOps.topPriority")}
            </p>
            <ul className="space-y-2 max-h-[220px] overflow-y-auto">
              {overview.top_priority_shipments.map((item: TopRiskShipment) => {
                const color = riskSignalColor(
                  item.risk_score,
                  item.delay_probability,
                );
                return (
                  <li key={item.shipment_id}>
                    <button
                      type="button"
                      onClick={() => onSelectShipment(item.shipment_id)}
                      className="w-full rounded-lg border border-border-light/70 bg-bg-secondary/30 px-3 py-2 text-start hover:border-accent/40"
                    >
                      <div className="flex justify-between gap-2">
                        <span className="font-mono text-xs font-semibold">
                          {item.tracking_number}
                        </span>
                        <span
                          className="h-2 w-2 rounded-full shrink-0"
                          style={{ backgroundColor: color }}
                        />
                      </div>
                      <p className="text-[10px] text-text-muted mt-1">
                        {t("orgOps.risk")}: {(item.risk_score * 100).toFixed(0)}
                        % · {t("orgOps.delay")}:{" "}
                        {(item.delay_probability * 100).toFixed(0)}%
                      </p>
                    </button>
                  </li>
                );
              })}
            </ul>
          </div>
        </>
      ) : null}
    </div>
  );
}
