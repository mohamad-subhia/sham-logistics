import type {
  NotificationChannel,
  NotificationStatus,
} from "@/lib/api/notificationApi";
import { sanitizeErrorTextForUser } from "@/lib/api/errors";

export type BadgeTone = "success" | "danger" | "warning" | "info" | "neutral";

const CHANNEL_I18N: Record<NotificationChannel, string> = {
  email: "notifications.channel.email",
  whatsapp: "notifications.channel.whatsapp",
  sms: "notifications.channel.sms",
  mobile: "notifications.channel.mobile",
};

const STATUS_I18N: Record<NotificationStatus, string> = {
  sent: "notifications.status.sent",
  failed: "notifications.status.failed",
  pending: "notifications.status.pending",
  mock_sent: "notifications.status.mockSent",
};

export function normalizeChannel(
  raw: string | null | undefined,
): NotificationChannel | null {
  const v = (raw || "").toLowerCase();
  if (v === "email") return "email";
  if (v === "whatsapp") return "whatsapp";
  if (v === "sms") return "sms";
  if (v === "mobile") return "mobile";
  return null;
}

export function normalizeStatus(
  raw: string | null | undefined,
): NotificationStatus | null {
  const v = (raw || "").toLowerCase();
  if (v === "sent") return "sent";
  if (v === "failed") return "failed";
  if (v === "pending") return "pending";
  if (v === "mock_sent") return "mock_sent";
  return null;
}

export function channelLabel(
  raw: string | null | undefined,
  t: (key: string) => string,
): string {
  const code = normalizeChannel(raw);
  if (!code) return raw || "—";
  const key = CHANNEL_I18N[code];
  const translated = t(key);
  return translated !== key ? translated : code;
}

export function statusLabel(
  raw: string | null | undefined,
  t: (key: string) => string,
): string {
  const code = normalizeStatus(raw);
  if (!code) return raw || "—";
  const key = STATUS_I18N[code];
  const translated = t(key);
  return translated !== key ? translated : code;
}

export function statusTone(raw: string | null | undefined): BadgeTone {
  const code = normalizeStatus(raw);
  if (code === "sent") return "success";
  if (code === "mock_sent") return "info";
  if (code === "failed") return "danger";
  if (code === "pending") return "warning";
  return "neutral";
}

export function channelTone(raw: string | null | undefined): BadgeTone {
  const code = normalizeChannel(raw);
  if (code === "email") return "info";
  if (code === "whatsapp") return "success";
  if (code === "sms") return "warning";
  if (code === "mobile") return "neutral";
  return "neutral";
}

/** Strip provider secrets and long stack traces from backend error_message. */
export function sanitizeNotificationError(
  raw: string | null | undefined,
  channel: string | null | undefined,
  t: (key: string) => string,
): string | null {
  if (!raw?.trim()) return null;
  const text = raw.trim();
  const lower = text.toLowerCase();
  const ch = normalizeChannel(channel);

  if (ch === "email" || lower.includes("smtp") || lower.includes("email")) {
    return t("notifications.error.emailFailed");
  }
  if (
    ch === "whatsapp" ||
    ch === "sms" ||
    ch === "mobile" ||
    lower.includes("twilio") ||
    lower.includes("whatsapp") ||
    lower.includes("sms")
  ) {
    return t("notifications.error.mobileFailed");
  }
  if (lower.includes("configuration") || lower.includes("not enabled")) {
    return t("notifications.error.providerConfig");
  }

  const brief = sanitizeErrorTextForUser(text.split("\n")[0] ?? "");
  if (brief) return brief;
  return t("notifications.error.generic");
}
