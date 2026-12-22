"use client";

import { motion } from "framer-motion";
import { Loader2, Sparkles } from "lucide-react";
import { Badge } from "@/components/ui/Badge";
import { RiskRadarChart } from "@/components/admin/ai-command-center/RiskRadarChart";
import { useLanguage } from "@/context/LanguageContext";
import { deliveryStatusLabel } from "@/lib/aiCommandCenterUi";
import { formatDate, getStatusLabel } from "@/lib/utils";
import type { OrgShipmentIntelligence } from "@/types/orgAiOperations";
import type { ShipmentStatus } from "@/types/index";

function ContributorRing({
  label,
  percent,
}: {
  label: string;
  percent: number;
}) {
  const r = 28;
  const c = 2 * Math.PI * r;
  const offset = c - (percent / 100) * c;
  return (
    <div className="flex flex-col items-center gap-1">
      <div className="relative h-16 w-16">
        <svg
          className="h-full w-full -rotate-90"
          viewBox="0 0 72 72"
          aria-hidden
        >
          <circle
            cx="36"
            cy="36"
            r={r}
            fill="none"
            stroke="currentColor"
            className="text-border-light/40"
            strokeWidth="5"
          />
          <circle
            cx="36"
            cy="36"
            r={r}
            fill="none"
            stroke="#c8a951"
            strokeWidth="5"
            strokeDasharray={c}
            strokeDashoffset={offset}
            strokeLinecap="round"
          />
        </svg>
        <span className="absolute inset-0 flex items-center justify-center text-[10px] font-bold">
          {percent.toFixed(0)}%
        </span>
      </div>
      <span className="text-[9px] text-text-muted text-center leading-tight max-w-[72px]">
        {label}
      </span>
    </div>
  );
}

interface OrgShipmentIntelPanelProps {
  detail: OrgShipmentIntelligence | null;
  loading?: boolean;
}

export function OrgShipmentIntelPanel({
  detail,
  loading,
}: OrgShipmentIntelPanelProps) {
  const { t, language } = useLanguage();

  if (loading) {
    return (
      <div className="flex min-h-[420px] items-center justify-center rounded-2xl border border-white/10 bg-bg-card/60">
        <Loader2 className="h-8 w-8 animate-spin text-accent" />
      </div>
    );
  }

  if (!detail) {
    return (
      <div className="flex min-h-[420px] items-center justify-center rounded-2xl border border-dashed border-border-light p-6 text-center text-sm text-text-muted">
        {t("orgOps.selectShipment")}
      </div>
    );
  }

  const statusLabel = deliveryStatusLabel(detail.delay_probability, t);

  return (
    <motion.div
      initial={{ opacity: 0, x: 8 }}
      animate={{ opacity: 1, x: 0 }}
      className="flex max-h-[calc(100vh-8rem)] flex-col gap-3 overflow-y-auto rounded-2xl border border-white/10 bg-bg-card/60 p-4 backdrop-blur-xl"
    >
      <div>
        <p className="text-[10px] uppercase tracking-wider text-accent flex items-center gap-1">
          <Sparkles size={12} /> {t("orgOps.right.title")}
        </p>
        <h2 className="mt-1 font-mono text-lg font-bold">
          {detail.tracking_number}
        </h2>
        <div className="mt-2 flex flex-wrap gap-2">
          <Badge status={detail.status as ShipmentStatus}>
            {getStatusLabel(detail.status as ShipmentStatus, language)}
          </Badge>
          <span className="text-xs text-accent">{statusLabel}</span>
        </div>
      </div>

      <section className="rounded-xl bg-bg-secondary/40 p-3 text-xs space-y-1">
        <Row label={t("orgOps.customer")} value={detail.customer_name || "—"} />
        <Row label={t("orgOps.driver")} value={detail.driver_name || "—"} />
        <Row
          label={t("track.origin")}
          value={String((detail.origin as { city?: string }).city || "—")}
        />
        <Row
          label={t("track.destination")}
          value={String((detail.destination as { city?: string }).city || "—")}
        />
      </section>

      <section className="rounded-xl bg-bg-secondary/40 p-3">
        <p className="text-xs font-semibold mb-2">{t("orgOps.etaEngine")}</p>
        <div className="grid grid-cols-2 gap-2 text-xs">
          <div>
            <p className="text-text-muted">{t("orgOps.originalEta")}</p>
            <p className="font-medium">
              {detail.original_eta
                ? formatDate(detail.original_eta, "long", language)
                : "—"}
            </p>
          </div>
          <div>
            <p className="text-text-muted">{t("orgOps.currentEta")}</p>
            <p className="font-medium">
              {detail.current_eta
                ? formatDate(detail.current_eta, "long", language)
                : "—"}
            </p>
          </div>
        </div>
        <p className="mt-2 text-xs">
          {t("orgOps.confidence")}:{" "}
          <strong>{detail.confidence_score.toFixed(0)}%</strong>
        </p>
      </section>

      <section>
        <p className="text-xs font-semibold mb-2">
          {t("orgOps.delayAnalysis")}
        </p>
        <div className="flex flex-wrap justify-center gap-3">
          {detail.delay_contributors.slice(0, 5).map((c) => (
            <ContributorRing key={c.key} label={c.label} percent={c.percent} />
          ))}
        </div>
      </section>

      <RiskRadarChart data={detail.risk_radar} />

      <section className="rounded-xl border border-accent/20 bg-accent/5 p-3">
        <p className="text-xs font-semibold text-accent mb-1">
          {t("orgOps.narrative")}
        </p>
        <p className="text-xs text-text-secondary leading-relaxed">
          {detail.ai_narrative}
        </p>
      </section>

      <section>
        <p className="text-xs font-semibold mb-1">
          {t("orgOps.recommendations")}
        </p>
        <ul className="space-y-1">
          {detail.recommendations.map((r, i) => (
            <li
              key={i}
              className="text-xs rounded-lg bg-bg-secondary/50 px-2 py-1.5 text-text-secondary"
            >
              {r}
            </li>
          ))}
        </ul>
      </section>

      <section className="rounded-xl bg-bg-secondary/40 p-3 text-xs">
        <p className="font-semibold mb-1">{t("orgOps.customerImpact")}</p>
        <p>
          {t("orgOps.slaRisk")}:{" "}
          <strong>
            {detail.customer_sla_at_risk ? t("common.yes") : t("common.no")}
          </strong>
        </p>
        <p>
          {t("orgOps.satisfaction")}:{" "}
          <strong>{detail.customer_satisfaction_score}%</strong>
        </p>
      </section>

      <section className="rounded-xl bg-bg-secondary/40 p-3 text-xs">
        <p className="font-semibold mb-1">{t("orgOps.notifications")}</p>
        <p>
          Email: {detail.notifications.email_sent ? "✓" : "—"} · SMS:{" "}
          {detail.notifications.sms_sent ? "✓" : "—"} · WhatsApp:{" "}
          {detail.notifications.whatsapp_sent ? "✓" : "—"}
        </p>
        {detail.notifications.last_notification_at ? (
          <p className="text-text-muted mt-1 text-[10px]">
            {t("orgOps.lastNotif")}:{" "}
            {formatDate(
              detail.notifications.last_notification_at,
              "long",
              language,
            )}
          </p>
        ) : null}
      </section>

      {detail.warehouse_intel ? (
        <section className="rounded-xl border border-border-light/60 p-3 text-xs">
          <p className="font-semibold mb-1">{t("orgOps.warehouseIntel")}</p>
          <p>{detail.warehouse_intel.name}</p>
          <p className="text-text-muted">
            {t("orgOps.load")}: {detail.warehouse_intel.load_percent}% ·{" "}
            {t("orgOps.queue")}: {detail.warehouse_intel.queue_length}
          </p>
          {detail.warehouse_intel.ai_note ? (
            <p className="mt-1 text-accent">{detail.warehouse_intel.ai_note}</p>
          ) : null}
        </section>
      ) : null}
    </motion.div>
  );
}

function Row({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex justify-between gap-2">
      <span className="text-text-muted">{label}</span>
      <span className="text-text-primary">{value}</span>
    </div>
  );
}
