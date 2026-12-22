"use client";

import { GradientText } from "@/components/ui/GradientText";
import { useDisplayCurrency } from "@/context/DisplayCurrencyContext";
import { useLanguage } from "@/context/LanguageContext";
import {
  formatPlanPriceWithLocalEstimate,
  formatUsdPrice,
  getPlanUsdPrice,
  localeForLanguage,
  resolvePlanCode,
  type BillingCycle,
  type PlanCode,
} from "@/lib/pricingDisplay";

interface PlanPriceDisplayProps {
  planCode: PlanCode | string;
  cycle: BillingCycle;
  size?: "default" | "lg";
  hideLocal?: boolean;
  className?: string;
}

export function PlanPriceDisplay({
  planCode,
  cycle,
  size = "default",
  hideLocal = false,
  className = "",
}: PlanPriceDisplayProps) {
  const { t, language } = useLanguage();
  const { currency } = useDisplayCurrency();
  const locale = localeForLanguage(language);
  const code =
    typeof planCode === "string" ? resolvePlanCode(planCode) : planCode;
  const amountUsd = getPlanUsdPrice(code, cycle);

  const labels = {
    perMonth: t("billing.perMonth"),
    perYear: t("billing.perYear"),
    approxPrefix: t("billing.approxLocal"),
  };

  const { secondaryLine, showLocalEstimate, periodSuffix } =
    formatPlanPriceWithLocalEstimate(
      amountUsd,
      currency,
      cycle,
      locale,
      labels,
    );

  const primarySize = size === "lg" ? "text-3xl" : "text-2xl";
  const secondarySize = size === "lg" ? "text-sm" : "text-xs";

  return (
    <div className={`space-y-0.5 ${className}`}>
      <div className={`${primarySize} font-bold leading-tight`}>
        <GradientText>{formatUsdPrice(amountUsd, locale)}</GradientText>
        <span className="text-sm font-normal text-text-muted">
          {" "}
          {periodSuffix}
        </span>
      </div>
      {!hideLocal && showLocalEstimate && secondaryLine && (
        <div className={`${secondarySize} text-text-muted break-words`}>
          {secondaryLine}
        </div>
      )}
    </div>
  );
}
