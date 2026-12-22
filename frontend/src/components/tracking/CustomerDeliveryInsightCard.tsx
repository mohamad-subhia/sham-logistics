"use client";

import { Sparkles } from "lucide-react";
import { AiRiskFactorsList } from "@/components/ai/AiRiskFactorsList";
import { Badge } from "@/components/ui/Badge";
import { useLanguage } from "@/context/LanguageContext";
import type {
  PublicDeliveryInsight,
  PublicRiskLevel,
} from "@/types/publicTracking";

function normalizeRiskLevel(level: string | undefined): PublicRiskLevel {
  const v = (level || "low").toLowerCase();
  if (v === "high" || v === "medium") return v;
  return "low";
}

function MiniMeter({
  label,
  valuePct,
  tone,
}: {
  label: string;
  valuePct: number;
  tone: "success" | "warning" | "danger";
}) {
  const color =
    tone === "success"
      ? "bg-status-success"
      : tone === "warning"
        ? "bg-status-warning"
        : "bg-status-danger";
  return (
    <div>
      <div className="flex items-center justify-between text-[11px] text-text-muted mb-0.5">
        <span>{label}</span>
        <span className="font-semibold text-text-primary">{valuePct}%</span>
      </div>
      <div className="h-1.5 rounded-full bg-bg-secondary overflow-hidden">
        <div
          className={`${color} h-full transition-all`}
          style={{ width: `${Math.min(100, Math.max(0, valuePct))}%` }}
        />
      </div>
    </div>
  );
}

interface CustomerDeliveryInsightCardProps {
  insight: PublicDeliveryInsight;
  compact?: boolean;
}

export function CustomerDeliveryInsightCard({
  insight,
  compact = false,
}: CustomerDeliveryInsightCardProps) {
  const { t } = useLanguage();
  const riskLevel = normalizeRiskLevel(String(insight.risk_level));
  const delayPct = Math.round((insight.delay_probability ?? 0) * 100);

  const riskLabel =
    riskLevel === "high"
      ? t("track.deliveryInsight.risk.high")
      : riskLevel === "medium"
        ? t("track.deliveryInsight.risk.medium")
        : t("track.deliveryInsight.risk.low");

  const delayTone =
    delayPct >= 60 ? "danger" : delayPct >= 35 ? "warning" : "success";

  const statusHint =
    delayPct >= 60
      ? t("track.deliveryInsight.status.delayLikely")
      : delayPct >= 35
        ? t("track.deliveryInsight.status.caution")
        : t("track.deliveryInsight.status.onTrack");

  return (
    <div
      className={
        compact
          ? "mt-3 rounded-lg border border-accent/25 bg-accent/5 p-3"
          : "rounded-xl border border-accent/30 bg-accent/5 p-4"
      }
    >
      <div className="flex flex-wrap items-center gap-2 mb-2">
        <Sparkles
          size={compact ? 14 : 16}
          className="text-accent shrink-0"
          aria-hidden
        />
        <span className="text-xs font-semibold text-accent uppercase tracking-wide">
          {t("track.deliveryInsight.title")}
        </span>
        <Badge
          variant={
            riskLevel === "high"
              ? "warning"
              : riskLevel === "medium"
                ? "info"
                : "success"
          }
        >
          {riskLabel}
        </Badge>
      </div>

      <p className="text-xs text-text-secondary mb-3 leading-relaxed">
        {statusHint}
      </p>

      <MiniMeter
        label={t("track.deliveryInsight.delayLabel")}
        valuePct={delayPct}
        tone={delayTone}
      />

      {insight.summary ? (
        <p className="mt-2 text-xs text-text-secondary leading-relaxed">
          {insight.summary}
        </p>
      ) : null}

      <div className="mt-2 pt-2 border-t border-accent/15">
        <AiRiskFactorsList
          factors={insight.factors}
          compact
          title={t("track.deliveryInsight.factors")}
        />
      </div>
    </div>
  );
}
