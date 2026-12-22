import { type ClassValue, clsx } from "clsx";
import { twMerge } from "tailwind-merge";
import { ShipmentStatus } from "@/types/index";
import { DICTIONARIES, type Language } from "@/i18n/dictionaries";
import { resolveUserFacingApiError } from "@/lib/api/errors";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

/**
 * Resolve the active language from the <html lang="…"> attribute that the
 * LanguageProvider keeps in sync. Safe on the server: we fall back to 'ar'
 * which matches the initial SSR markup.
 */
function currentLanguage(): Language {
  if (typeof document === "undefined") return "ar";
  const attr = document.documentElement.getAttribute("lang");
  return attr === "en" ? "en" : "ar";
}

function localeFor(lang: Language): string {
  return lang === "en" ? "en-US" : "ar-SY";
}

export function formatDate(
  date: string | Date,
  format: "short" | "long" = "short",
  lang?: Language,
): string {
  const active = lang ?? currentLanguage();
  const locale = localeFor(active);
  const d = new Date(date);
  if (isNaN(d.getTime())) {
    return active === "en" ? "Invalid date" : "تاريخ غير صالح";
  }

  if (format === "short") {
    return d.toLocaleDateString(locale, {
      month: "short",
      day: "numeric",
      year: "numeric",
    });
  }

  return d.toLocaleDateString(locale, {
    weekday: "long",
    month: "long",
    day: "numeric",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export function formatCurrency(
  amount: number,
  currency = "USD",
  lang?: Language,
): string {
  const active = lang ?? currentLanguage();
  const locale = localeFor(active);
  try {
    return new Intl.NumberFormat(locale, {
      style: "currency",
      currency,
      minimumFractionDigits: 0,
      maximumFractionDigits: 2,
    }).format(amount);
  } catch {
    return `${amount.toLocaleString(locale)} ${currency}`;
  }
}

export function formatDistance(meters: number): string {
  if (meters < 1000) {
    return `${Math.round(meters)}m`;
  }
  return `${(meters / 1000).toFixed(1)}km`;
}

export function getStatusColor(status: ShipmentStatus): string {
  switch (status) {
    case "delivered":
      return "text-status-success bg-status-success/10";
    case "in_transit":
      return "text-status-info bg-status-info/10";
    case "picked_up":
      return "text-status-info bg-status-info/10";
    case "delayed":
      return "text-status-warning bg-status-warning/10";
    case "cancelled":
      return "text-status-danger bg-status-danger/10";
    case "assigned":
      return "text-status-info bg-status-info/10";
    case "created":
      return "text-text-secondary bg-text-secondary/10";
    default:
      return "text-text-secondary bg-text-secondary/10";
  }
}

export function getRiskColor(risk: "low" | "medium" | "high"): {
  text: string;
  bg: string;
  border: string;
} {
  switch (risk) {
    case "low":
      return {
        text: "text-status-success",
        bg: "bg-status-success/10",
        border: "border-status-success/30",
      };
    case "medium":
      return {
        text: "text-status-warning",
        bg: "bg-status-warning/10",
        border: "border-status-warning/30",
      };
    case "high":
      return {
        text: "text-status-danger",
        bg: "bg-status-danger/10",
        border: "border-status-danger/30",
      };
  }
}

export function getStatusLabel(
  status: ShipmentStatus,
  lang?: Language,
): string {
  const active = lang ?? currentLanguage();
  const dict = DICTIONARIES[active] || DICTIONARIES.ar;
  return dict[`status.${status}`] ?? status;
}

export function generateTrackingNumber(): string {
  const prefix = "SHAM";
  const timestamp = Date.now().toString(36).toUpperCase();
  const random = Math.random().toString(36).substring(2, 8).toUpperCase();
  return `${prefix}-${timestamp}-${random}`;
}

export function calculateDistance(
  lat1: number,
  lon1: number,
  lat2: number,
  lon2: number,
): number {
  const R = 6371; // Earth's radius in km
  const dLat = ((lat2 - lat1) * Math.PI) / 180;
  const dLon = ((lon2 - lon1) * Math.PI) / 180;
  const a =
    Math.sin(dLat / 2) * Math.sin(dLat / 2) +
    Math.cos((lat1 * Math.PI) / 180) *
      Math.cos((lat2 * Math.PI) / 180) *
      Math.sin(dLon / 2) *
      Math.sin(dLon / 2);
  const c = 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a));
  return R * c;
}

export function getRelativeTime(date: string | Date, lang?: Language): string {
  const active = lang ?? currentLanguage();
  const d = new Date(date);
  const now = new Date();
  const seconds = Math.floor((now.getTime() - d.getTime()) / 1000);

  if (active === "en") {
    if (seconds < 60) return "just now";
    if (seconds < 3600) return `${Math.floor(seconds / 60)}m ago`;
    if (seconds < 86400) return `${Math.floor(seconds / 3600)}h ago`;
    if (seconds < 2592000) return `${Math.floor(seconds / 86400)}d ago`;
    return formatDate(d, "short", active);
  }

  if (seconds < 60) return "الآن";
  if (seconds < 3600) return `قبل ${Math.floor(seconds / 60)} د`;
  if (seconds < 86400) return `قبل ${Math.floor(seconds / 3600)} س`;
  if (seconds < 2592000) return `قبل ${Math.floor(seconds / 86400)} يوم`;
  return formatDate(d, "short", active);
}

export {
  formatApiErrorDetail,
  sanitizeErrorTextForUser,
} from "@/lib/api/errors";

/**
 * Prefer server-safe `detail` when present; otherwise status-based copy (403, 404, 422, 429, 5xx) and `fallback` (i18n).
 */
export function apiErrorFromUnknown(err: unknown, fallback: string): string {
  return resolveUserFacingApiError(err, fallback);
}
