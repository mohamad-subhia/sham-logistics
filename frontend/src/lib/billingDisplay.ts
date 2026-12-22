/** `-1` means unlimited in backend plan/usage payloads. */
export function isUnlimitedLimit(value: number | null | undefined): boolean {
  return value === -1;
}

export function formatLimitDisplay(
  value: number | null | undefined,
  unlimitedLabel: string,
  locale: string,
  notAvailableLabel: string,
): string {
  if (value == null || Number.isNaN(value)) return notAvailableLabel;
  if (isUnlimitedLimit(value)) return unlimitedLabel;
  if (value < 0) return unlimitedLabel;
  return Math.round(value).toLocaleString(locale);
}

export function formatUsageLabel(
  used: number,
  limit: number | null | undefined,
  locale: string,
  unlimitedLabel: string,
  notAvailableLabel: string,
): string {
  const usedDisplay = Math.max(0, used).toLocaleString(locale);
  if (limit == null || Number.isNaN(limit)) {
    return `${usedDisplay} / ${notAvailableLabel}`;
  }
  if (isUnlimitedLimit(limit)) {
    return `${usedDisplay} / ${unlimitedLabel}`;
  }
  if (limit < 0) {
    return `${usedDisplay} / ${unlimitedLabel}`;
  }
  return `${usedDisplay} / ${Math.round(limit).toLocaleString(locale)}`;
}

export function usagePercent(
  used: number,
  limit: number | null | undefined,
): number | null {
  if (
    limit == null ||
    Number.isNaN(limit) ||
    isUnlimitedLimit(limit) ||
    limit <= 0
  ) {
    return null;
  }
  return Math.min(100, Math.max(0, (used / limit) * 100));
}

const STATUS_I18N: Record<string, string> = {
  active: "billing.active",
  cancelled: "billing.cancelled",
  canceled: "billing.cancelled",
  past_due: "billing.pastDue",
  trialing: "billing.trialing",
  expired: "billing.expired",
};

export function subscriptionStatusLabel(
  status: string | null | undefined,
  t: (key: string) => string,
): string {
  if (!status) return t("billing.usage.notAvailable");
  const key = STATUS_I18N[status.toLowerCase()];
  if (key) {
    const translated = t(key);
    if (translated !== key) return translated;
  }
  return status.replace(/_/g, " ");
}

export function subscriptionStatusTone(
  status: string | null | undefined,
): "success" | "danger" | "warning" | "info" {
  const s = (status || "").toLowerCase();
  if (s === "active" || s === "trialing") return "success";
  if (s === "cancelled" || s === "canceled") return "danger";
  if (s === "past_due" || s === "expired") return "warning";
  return "info";
}

export function planIncludesAi(features: string[] | undefined): boolean {
  return (
    features?.some((f) => /\bai\b/i.test(f) || /intelligence/i.test(f)) ?? false
  );
}

export function planIncludesRealtime(features: string[] | undefined): boolean {
  return (
    features?.some(
      (f) => /real[- ]?time/i.test(f) || /live tracking/i.test(f),
    ) ?? false
  );
}
