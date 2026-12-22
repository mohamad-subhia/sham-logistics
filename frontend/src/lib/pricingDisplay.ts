import type { Language } from "@/i18n/dictionaries";

/** Display-only currencies for approximate local estimates (not checkout). */
export type DisplayCurrency =
  | "USD"
  | "EUR"
  | "SYP"
  | "SAR"
  | "AED"
  | "TRY"
  | "GBP";

export type PlanCode = "free" | "pro" | "enterprise";
export type BillingCycle = "monthly" | "yearly";

export const STORAGE_KEY = "preferred_display_currency";

export const DISPLAY_CURRENCIES: DisplayCurrency[] = [
  "USD",
  "EUR",
  "SYP",
  "SAR",
  "AED",
  "TRY",
  "GBP",
];

/** Static display-only rates: 1 USD → local currency. */
export const USD_EXCHANGE_RATES: Record<DisplayCurrency, number> = {
  USD: 1,
  EUR: 0.92,
  GBP: 0.79,
  SAR: 3.75,
  AED: 3.67,
  TRY: 32,
  SYP: 14500,
};

/** Canonical SaaS plan prices in USD (display only; checkout uses backend plan IDs). */
export const USD_PLAN_PRICES: Record<PlanCode, Record<BillingCycle, number>> = {
  free: { monthly: 0, yearly: 0 },
  pro: { monthly: 29, yearly: 290 },
  enterprise: { monthly: 149, yearly: 1490 },
};

export interface PlanDisplayLimits {
  max_shipments: number;
  max_users: number;
  max_ai_requests: number;
  ai_enabled: boolean;
  rt_enabled: boolean;
  features: string[];
}

/** Display limits for plan cards — may differ from backend API payloads. */
export const PLAN_DISPLAY_LIMITS: Record<PlanCode, PlanDisplayLimits> = {
  free: {
    max_shipments: 100,
    max_users: 5,
    max_ai_requests: 10,
    ai_enabled: false,
    rt_enabled: false,
    features: ["basic_tracking"],
  },
  pro: {
    max_shipments: 2000,
    max_users: 25,
    max_ai_requests: 500,
    ai_enabled: true,
    rt_enabled: true,
    features: ["advanced_tracking", "ai_predictions", "api_access", "webhooks"],
  },
  enterprise: {
    max_shipments: -1,
    max_users: -1,
    max_ai_requests: -1,
    ai_enabled: true,
    rt_enabled: true,
    features: ["all_features", "dedicated_support", "sso", "custom_branding"],
  },
};

const CURRENCY_I18N: Record<DisplayCurrency, string> = {
  USD: "currency.usd",
  EUR: "currency.eur",
  SYP: "currency.syp",
  SAR: "currency.sar",
  AED: "currency.aed",
  TRY: "currency.try",
  GBP: "currency.gbp",
};

export function isDisplayCurrency(value: string): value is DisplayCurrency {
  return DISPLAY_CURRENCIES.includes(value as DisplayCurrency);
}

export function resolvePlanCode(planType: string | null | undefined): PlanCode {
  const t = (planType || "").toLowerCase();
  if (t === "free" || t === "starter") return "free";
  if (t === "pro" || t === "professional") return "pro";
  if (t === "enterprise" || t === "business") return "enterprise";
  return "free";
}

export function getPlanDisplayLimits(
  planType: string | null | undefined,
): PlanDisplayLimits {
  return PLAN_DISPLAY_LIMITS[resolvePlanCode(planType)];
}

export function getPlanUsdPrice(
  planCode: PlanCode,
  billingCycle: BillingCycle,
): number {
  return USD_PLAN_PRICES[planCode][billingCycle];
}

export function getPlanUsdPriceFromType(
  planType: string | null | undefined,
  billingCycle: BillingCycle,
): number {
  return getPlanUsdPrice(resolvePlanCode(planType), billingCycle);
}

export function localeForLanguage(language: Language): string {
  return language === "en" ? "en-US" : "ar-SY";
}

export function convertUsdToCurrency(
  amountUsd: number,
  currency: DisplayCurrency,
): number {
  return amountUsd * USD_EXCHANGE_RATES[currency];
}

export function isUnlimitedLimit(value: number | null | undefined): boolean {
  return value === -1;
}

export function formatLimit(
  value: number | null | undefined,
  unlimitedLabel: string,
  locale: string,
  notAvailableLabel = "—",
): string {
  if (value == null || Number.isNaN(value)) return notAvailableLabel;
  if (isUnlimitedLimit(value) || value < 0) return unlimitedLabel;
  return Math.round(value).toLocaleString(locale);
}

export function formatCurrencyAmount(
  amount: number,
  currency: string,
  locale: string,
): string {
  const code = currency.toUpperCase();
  try {
    return new Intl.NumberFormat(locale, {
      style: "currency",
      currency: code,
      minimumFractionDigits: 0,
      maximumFractionDigits:
        code === "USD" || code === "EUR" || code === "GBP" ? 0 : 0,
    }).format(amount);
  } catch {
    return `${Math.round(amount).toLocaleString(locale)} ${code}`;
  }
}

export function formatUsdPrice(amountUsd: number, locale: string): string {
  return formatCurrencyAmount(amountUsd, "USD", locale);
}

export function getCurrencyLabel(
  currency: DisplayCurrency,
  t: (key: string) => string,
): string {
  const key = CURRENCY_I18N[currency];
  const translated = t(key);
  return translated !== key ? translated : currency;
}

export interface PlanPriceLabels {
  perMonth: string;
  perYear: string;
  approxPrefix: string;
}

export interface PlanPriceDisplayResult {
  primaryLine: string;
  secondaryLine: string | null;
  periodSuffix: string;
  showLocalEstimate: boolean;
}

export function formatPlanPriceWithLocalEstimate(
  amountUsd: number,
  displayCurrency: DisplayCurrency,
  cycle: BillingCycle,
  locale: string,
  labels: PlanPriceLabels,
): PlanPriceDisplayResult {
  const periodSuffix = cycle === "monthly" ? labels.perMonth : labels.perYear;
  const primaryLine = `${formatUsdPrice(amountUsd, locale)} ${periodSuffix}`;

  if (displayCurrency === "USD") {
    return {
      primaryLine,
      secondaryLine: null,
      periodSuffix,
      showLocalEstimate: false,
    };
  }

  const converted = convertUsdToCurrency(amountUsd, displayCurrency);
  const localAmount = formatCurrencyAmount(converted, displayCurrency, locale);
  const secondaryLine = `${labels.approxPrefix} ${localAmount} ${periodSuffix}`;

  return {
    primaryLine,
    secondaryLine,
    periodSuffix,
    showLocalEstimate: true,
  };
}

/** Compact sidebar price lines: USD primary + optional local estimate. */
export function formatSidebarPlanPriceLines(
  planCode: PlanCode,
  cycle: BillingCycle,
  displayCurrency: DisplayCurrency,
  locale: string,
  labels: PlanPriceLabels,
): { primary: string; secondary: string | null } {
  const amountUsd = getPlanUsdPrice(planCode, cycle);
  const periodSuffix = cycle === "monthly" ? labels.perMonth : labels.perYear;
  const suffix = periodSuffix.replace(/^\s*/, "");
  const primary = `${formatUsdPrice(amountUsd, locale)}${suffix}`;

  if (displayCurrency === "USD") {
    return { primary, secondary: null };
  }

  const converted = convertUsdToCurrency(amountUsd, displayCurrency);
  const localAmount = formatCurrencyAmount(converted, displayCurrency, locale);
  return {
    primary,
    secondary: `${labels.approxPrefix} ${localAmount}${suffix}`,
  };
}

/** @deprecated Use formatSidebarPlanPriceLines for richer sidebar display. */
export function formatSidebarPlanPrice(
  planCode: PlanCode,
  cycle: BillingCycle,
  displayCurrency: DisplayCurrency,
  locale: string,
  labels: PlanPriceLabels,
): string {
  const amountUsd = getPlanUsdPrice(planCode, cycle);
  if (amountUsd === 0) return formatUsdPrice(0, locale);

  const periodSuffix = cycle === "monthly" ? labels.perMonth : labels.perYear;

  if (displayCurrency === "USD") {
    return `${formatUsdPrice(amountUsd, locale)}${periodSuffix.replace(/^\s*/, "")}`;
  }

  const converted = convertUsdToCurrency(amountUsd, displayCurrency);
  const localAmount = formatCurrencyAmount(converted, displayCurrency, locale);
  return `${labels.approxPrefix} ${localAmount}${periodSuffix.replace(/^\s*/, "")}`;
}

/** Operational shipment amounts — not SaaS plan pricing. */
export function formatShipmentMoney(
  amount: number | null | undefined,
  currency: string | null | undefined,
  language: Language,
): string {
  const locale = localeForLanguage(language);
  const code = (currency || "USD").toUpperCase();
  const value = amount ?? 0;
  return formatCurrencyAmount(value, code, locale);
}

export function getDefaultDisplayCurrency(): DisplayCurrency {
  if (typeof window === "undefined") return "USD";

  try {
    const stored = localStorage.getItem(STORAGE_KEY);
    if (stored && isDisplayCurrency(stored)) return stored;
  } catch {
    /* ignore */
  }

  const locales =
    typeof navigator !== "undefined" && navigator.languages?.length
      ? navigator.languages
      : typeof navigator !== "undefined"
        ? [navigator.language]
        : [];

  for (const loc of locales) {
    const l = loc.toLowerCase();
    if (
      l.startsWith("de") ||
      l.startsWith("fr") ||
      l.startsWith("it") ||
      l.startsWith("es") ||
      l.startsWith("nl") ||
      l.startsWith("pt") ||
      l.startsWith("fi") ||
      l.startsWith("el")
    ) {
      return "EUR";
    }
    if (l.includes("-sy") || l === "ar-sy" || l === "syr") return "SYP";
    if (l.includes("-sa") || l === "ar-sa") return "SAR";
    if (l.includes("-ae") || l.endsWith("-ae")) return "AED";
    if (l.startsWith("tr")) return "TRY";
    if (l.includes("-gb") || l.includes("-uk")) return "GBP";
  }

  return "USD";
}
