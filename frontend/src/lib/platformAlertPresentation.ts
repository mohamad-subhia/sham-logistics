/**
 * Localized labels and styling helpers for platform alert UI.
 */

import type {
  PlatformAlertAction,
  PlatformAlertCategory,
  PlatformAlertItem,
} from "@/types/platformAlerts";

/**
 * i18n category chip text with fallback to raw slug.
 */
export function alertCategoryLabel(
  category: PlatformAlertCategory,
  t: (k: string) => string,
): string {
  const key = `adminAlerts.category.${category}`;
  const translated = t(key);
  return translated === key ? category : translated;
}

/**
 * Primary CTA label keyed by backend `action` enum.
 */
export function alertActionLabel(
  action: PlatformAlertAction,
  t: (k: string) => string,
): string {
  const key = `adminAlerts.action.${action}`;
  const translated = t(key);
  return translated === key ? action : translated;
}

export function alertSeverityLabel(
  severity: PlatformAlertItem["severity"],
  t: (k: string) => string,
): string {
  const key = `adminAlerts.severity.${severity}`;
  const translated = t(key);
  return translated === key ? severity : translated;
}

/**
 * Card headline — tracking number or category-specific default title.
 */
export function alertTitle(
  alert: PlatformAlertItem,
  t: (k: string) => string,
): string {
  if (alert.tracking_number) return alert.tracking_number;
  if (alert.category === "failed_notification")
    return t("adminAlerts.title.failedDelivery");
  if (alert.category === "registration_lead")
    return t("adminAlerts.title.newRegistration");
  if (alert.category === "tenant_activation")
    return t("adminAlerts.title.activationPending");
  if (alert.category === "urgent_shipment")
    return t("adminAlerts.title.urgentShipments");
  return alert.title;
}

/**
 * Body copy rules per alert category (tenant prefix, localized hints).
 */
export function alertMessage(
  alert: PlatformAlertItem,
  t: (k: string) => string,
): string {
  switch (alert.category) {
    case "high_risk_shipment": {
      const tenant = alert.tenant_name ? `${alert.tenant_name} — ` : "";
      return `${tenant}${alert.message}`;
    }
    case "failed_notification": {
      const tenant = alert.tenant_name ? `${alert.tenant_name} — ` : "";
      return `${tenant}${alert.message}`;
    }
    case "registration_lead":
    case "tenant_activation": {
      return alert.message;
    }
    case "urgent_shipment": {
      // Backend may send a count in title; UI shows a localized description.
      return t("adminAlerts.urgentHint");
    }
    default:
      return alert.message;
  }
}

export function severityBadgeClass(
  severity: PlatformAlertItem["severity"],
): string {
  switch (severity) {
    case "danger":
      return "bg-status-danger/15 text-status-danger border-status-danger/30";
    case "warning":
      return "bg-status-warning/15 text-status-warning border-status-warning/30";
    default:
      return "bg-status-info/15 text-status-info border-status-info/30";
  }
}

export function severityDotClass(
  severity: PlatformAlertItem["severity"],
): string {
  switch (severity) {
    case "danger":
      return "bg-status-danger";
    case "warning":
      return "bg-status-warning";
    default:
      return "bg-status-info";
  }
}
