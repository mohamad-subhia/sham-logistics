"use client";

import { useDisplayCurrency } from "@/context/DisplayCurrencyContext";
import { useLanguage } from "@/context/LanguageContext";
import {
  DISPLAY_CURRENCIES,
  getCurrencyLabel,
  type DisplayCurrency,
} from "@/lib/pricingDisplay";

interface DisplayCurrencySelectorProps {
  className?: string;
}

export function DisplayCurrencySelector({
  className = "",
}: DisplayCurrencySelectorProps) {
  const { t } = useLanguage();
  const { currency, setCurrency } = useDisplayCurrency();

  return (
    <div className={`flex flex-wrap items-center gap-2 ${className}`}>
      <label
        htmlFor="display-currency"
        className="text-xs font-medium text-text-muted whitespace-nowrap"
      >
        {t("billing.displayCurrency")}
      </label>
      <select
        id="display-currency"
        value={currency}
        onChange={(e) => setCurrency(e.target.value as DisplayCurrency)}
        className="h-9 min-w-[5.5rem] rounded-lg border border-border-light bg-bg-secondary px-2.5 text-xs font-semibold text-text-primary focus:outline-none focus-visible:ring-2 focus-visible:ring-accent/50"
      >
        {DISPLAY_CURRENCIES.map((c) => (
          <option key={c} value={c}>
            {getCurrencyLabel(c, t)}
          </option>
        ))}
      </select>
    </div>
  );
}
