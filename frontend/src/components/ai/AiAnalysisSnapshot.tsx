"use client";

import { Sparkles } from "lucide-react";
import { useLanguage } from "@/context/LanguageContext";
import { AiRiskFactorsList } from "@/components/ai/AiRiskFactorsList";
import { riskToneFromScore } from "@/lib/aiAnalysisMatch";
import type { AIAnalysisRecord } from "@/types/ai";

interface AiAnalysisSnapshotProps {
  analysis: AIAnalysisRecord;
  compact?: boolean;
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

export function AiAnalysisSnapshot({
  analysis,
  compact = false,
}: AiAnalysisSnapshotProps) {
  const { t, language } = useLanguage();
  const riskPct = Math.round((analysis.risk_score ?? 0) * 100);
  const delayPct = Math.round((analysis.delay_probability ?? 0) * 100);
  const confidencePct = Math.round((analysis.confidence_score ?? 0) * 100);
  const anomalyPct = Math.round((analysis.anomaly_score ?? 0) * 100);
  const riskTone = riskToneFromScore(analysis.risk_score ?? 0);
  const delayTone = riskToneFromScore(analysis.delay_probability ?? 0);

  const providerLabel = [analysis.provider, analysis.model_name]
    .filter(Boolean)
    .join(" · ");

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
          {t("detail.aiSnapshotTitle")}
        </span>
        {providerLabel ? (
          <span className="text-[10px] text-text-muted font-mono">
            {providerLabel}
          </span>
        ) : null}
      </div>

      <div
        className={
          compact
            ? "grid grid-cols-2 gap-2"
            : "grid grid-cols-2 sm:grid-cols-4 gap-3"
        }
      >
        <MiniMeter
          label={t("track.aiRisk")}
          valuePct={riskPct}
          tone={riskTone}
        />
        <MiniMeter
          label={t("track.delayProb")}
          valuePct={delayPct}
          tone={delayTone}
        />
        {!compact && (
          <>
            <MiniMeter
              label={t("detail.aiConfidence")}
              valuePct={confidencePct}
              tone={confidencePct >= 70 ? "success" : "warning"}
            />
            <MiniMeter
              label={t("detail.aiAnomaly")}
              valuePct={anomalyPct}
              tone={anomalyPct >= 50 ? "danger" : "success"}
            />
          </>
        )}
      </div>

      {analysis.explanation ? (
        <p className="mt-2 text-xs text-text-secondary leading-relaxed">
          {analysis.explanation}
        </p>
      ) : null}

      <div className="mt-2 pt-2 border-t border-accent/15">
        <AiRiskFactorsList factors={analysis.factors} compact />
      </div>

      {analysis.analyzed_at ? (
        <p className="mt-2 text-[10px] text-text-muted">
          {t("detail.aiAnalyzedAt")}:{" "}
          {new Intl.DateTimeFormat(language === "ar" ? "ar-SY" : "en-US", {
            dateStyle: "medium",
            timeStyle: "short",
          }).format(new Date(analysis.analyzed_at))}
        </p>
      ) : null}
    </div>
  );
}
