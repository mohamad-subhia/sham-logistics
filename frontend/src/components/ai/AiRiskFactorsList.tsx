"use client";

import { useMemo } from "react";
import { useLanguage } from "@/context/LanguageContext";
import { formatAiRiskFactors } from "@/lib/aiRiskFactors";

interface AiRiskFactorsListProps {
  factors: unknown;
  /** Section heading — defaults to ai.riskFactors. */
  title?: string;
  /** Shown when the list is empty. */
  emptyMessage?: string;
  className?: string;
  /** Tighter spacing for sidebars / tracking panels. */
  compact?: boolean;
}

export function AiRiskFactorsList({
  factors,
  title,
  emptyMessage,
  className = "",
  compact = false,
}: AiRiskFactorsListProps) {
  const { t, language } = useLanguage();
  const locale = language === "en" ? "en-US" : "ar-SY";

  const items = useMemo(
    () => formatAiRiskFactors(factors, t, locale),
    [factors, t, locale],
  );
  const heading = title ?? t("ai.riskFactors");
  const empty = emptyMessage ?? t("ai.riskFactors.empty");

  return (
    <div className={className}>
      <p
        className={
          compact
            ? "text-xs font-medium text-text-muted mb-2"
            : "text-xs font-medium text-text-muted mb-3"
        }
      >
        {heading}
      </p>

      {items.length === 0 ? (
        <p className="text-xs text-text-muted leading-relaxed">{empty}</p>
      ) : (
        <ul className={compact ? "space-y-2" : "space-y-2.5"}>
          {items.map((item) => (
            <li
              key={item.id}
              className="rounded-lg border border-border-light bg-bg-secondary/40 px-3 py-2.5"
            >
              <div className="flex flex-wrap items-center gap-x-2 gap-y-1">
                <span className="text-sm font-medium text-text-primary">
                  {item.title}
                </span>
                {item.impactPct != null && (
                  <span className="inline-flex items-center rounded-md bg-accent/10 px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-accent">
                    {item.impactPct}% {t("ai.riskFactors.impact")}
                  </span>
                )}
              </div>
              {item.description && item.description !== item.title && (
                <p className="mt-1 text-xs text-text-secondary leading-relaxed">
                  {item.description}
                </p>
              )}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
