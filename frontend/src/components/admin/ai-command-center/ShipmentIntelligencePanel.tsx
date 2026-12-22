"use client";

import { motion } from "framer-motion";
import { Loader2, Sparkles } from "lucide-react";
import { Badge } from "@/components/ui/Badge";
import { useLanguage } from "@/context/LanguageContext";
import { deliveryStatusLabel, riskSignalColor } from "@/lib/aiCommandCenterUi";
import { formatDate, getStatusLabel } from "@/lib/utils";
import type { ShipmentIntelligence } from "@/types/aiCommandCenter";
import { adminInsetSurface, adminPanelSurface } from "@/lib/adminUi";
import { RiskRadarChart } from "./RiskRadarChart";

interface ShipmentIntelligencePanelProps {
  detail: ShipmentIntelligence | null;
  loading?: boolean;
}

export function ShipmentIntelligencePanel({
  detail,
  loading,
}: ShipmentIntelligencePanelProps) {
  const { t, language } = useLanguage();

  if (loading) {
    return (
      <div
        className={`flex h-full min-h-[420px] items-center justify-center ${adminPanelSurface}`}
      >
        <Loader2 className="h-8 w-8 animate-spin text-accent" />
      </div>
    );
  }

  if (!detail) {
    return (
      <div
        className={`flex h-full min-h-[420px] items-center justify-center border-dashed p-6 text-center text-sm text-text-secondary ${adminPanelSurface}`}
      >
        {t("adminAi.selectShipment")}
      </div>
    );
  }

  const color = riskSignalColor(detail.risk_score, detail.delay_probability);
  const statusLabel = deliveryStatusLabel(detail.delay_probability, t);

  return (
    <motion.div
      initial={{ opacity: 0, x: 12 }}
      animate={{ opacity: 1, x: 0 }}
      className={`flex h-full max-h-[calc(100vh-8rem)] flex-col gap-4 overflow-y-auto ${adminPanelSurface}`}
    >
      <div>
        <p className="text-[10px] font-semibold uppercase tracking-[0.2em] text-accent flex items-center gap-1">
          <Sparkles size={12} /> {t("adminAi.right.title")}
        </p>
        <h2 className="mt-2 font-mono text-lg font-bold">
          {detail.tracking_number}
        </h2>
        <p className="text-xs font-medium text-text-secondary">
          {detail.tenant_name}
        </p>
        <div className="mt-2 flex flex-wrap gap-2">
          <Badge status={detail.status as never}>
            {getStatusLabel(detail.status as never, language)}
          </Badge>
          <span
            className="inline-flex items-center rounded-full px-2 py-0.5 text-[10px] font-semibold"
            style={{ backgroundColor: `${color}22`, color }}
          >
            {statusLabel}
          </span>
        </div>
      </div>

      <section className={`${adminInsetSurface} text-xs space-y-1`}>
        <Row
          label={t("adminAi.customer")}
          value={detail.customer_name || "—"}
        />
        <Row
          label={t("track.origin")}
          value={String(
            (detail.origin as { city?: string }).city ||
              (detail.origin as { address?: string }).address ||
              "—",
          )}
        />
        <Row
          label={t("track.destination")}
          value={String(
            (detail.destination as { city?: string }).city ||
              (detail.destination as { address?: string }).address ||
              "—",
          )}
        />
      </section>

      <section className={adminInsetSurface}>
        <p className="text-xs font-semibold mb-2">{t("adminAi.etaEngine")}</p>
        <div className="grid grid-cols-1 gap-2 text-xs">
          <Row
            label={t("adminAi.originalEta")}
            value={
              detail.original_eta
                ? formatDate(detail.original_eta, "long", language)
                : "—"
            }
          />
          <Row
            label={t("adminAi.currentEta")}
            value={
              detail.current_eta
                ? formatDate(detail.current_eta, "long", language)
                : "—"
            }
          />
          <Row
            label={t("adminAi.etaDelta")}
            value={
              detail.eta_delta_minutes != null
                ? `${detail.eta_delta_minutes > 0 ? "+" : ""}${detail.eta_delta_minutes} min`
                : "—"
            }
          />
        </div>
      </section>

      <section>
        <p className="text-xs font-semibold mb-2">
          {t("adminAi.contributors")}
        </p>
        <div className="space-y-2">
          {detail.delay_contributors.map((c) => (
            <div key={c.key}>
              <div className="flex justify-between text-[11px] font-medium text-text-secondary mb-0.5">
                <span>{c.label}</span>
                <span>{c.percent.toFixed(0)}%</span>
              </div>
              <div className="h-1.5 rounded-full bg-bg-secondary overflow-hidden">
                <div
                  className="h-full bg-accent/80 transition-all"
                  style={{ width: `${Math.min(100, c.percent)}%` }}
                />
              </div>
            </div>
          ))}
        </div>
      </section>

      <section>
        <p className="text-xs font-semibold mb-1">{t("adminAi.riskRadar")}</p>
        <RiskRadarChart data={detail.risk_radar} />
      </section>

      <section className="rounded-xl border border-accent/20 bg-accent/5 p-3">
        <p className="text-xs font-semibold text-accent mb-1">
          {t("adminAi.narrative")}
        </p>
        <p className="text-xs text-text-secondary leading-relaxed">
          {detail.ai_narrative}
        </p>
      </section>

      <section>
        <p className="text-xs font-semibold mb-2">
          {t("adminAi.recommendations")}
        </p>
        <ul className="space-y-1.5">
          {detail.recommendations.map((r, i) => (
            <li
              key={i}
              className="text-xs text-text-secondary rounded-lg border border-border-light/50 bg-bg-secondary/30 px-2 py-1.5"
            >
              {r}
            </li>
          ))}
        </ul>
      </section>

      <section
        className={`${adminInsetSurface} text-[11px] text-text-secondary`}
      >
        <p className="font-semibold text-text-primary mb-1">
          {t("adminAi.perf30")}
        </p>
        <p>
          {t("adminAi.analyses")}: {detail.performance_30d.analyses_count ?? 0}{" "}
          · {t("adminAi.conf")}: {detail.performance_30d.avg_confidence ?? 0}% ·{" "}
          {t("adminAi.cost")}: $
          {Number(detail.performance_30d.total_cost_usd ?? 0).toFixed(4)}
        </p>
      </section>
    </motion.div>
  );
}

function Row({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex justify-between gap-2">
      <span className="font-medium text-text-secondary">{label}</span>
      <span className="text-text-primary text-end">{value}</span>
    </div>
  );
}
