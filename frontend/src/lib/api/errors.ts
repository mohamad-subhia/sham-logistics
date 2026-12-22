import type { AxiosError } from "axios";
import axios from "axios";

export type ApiErrorKind =
  | "network"
  | "unauthorized"
  | "forbidden"
  | "not_found"
  | "validation"
  | "rate_limit"
  | "server"
  | "unknown";

/** Stable error type for logging/tests; keep `message` safe for end users. */
export class AppHttpError extends Error {
  readonly kind: ApiErrorKind;
  readonly status?: number;

  constructor(message: string, kind: ApiErrorKind, status?: number) {
    super(message);
    this.name = "AppHttpError";
    this.kind = kind;
    this.status = status;
  }
}

/**
 * FastAPI returns `detail` as a plain string, or as validation errors
 * `[{ type, loc, msg, input, ... }, ...]`. Never pass `detail` raw to React —
 * it will throw "Objects are not valid as a React child".
 */
export function formatApiErrorDetail(detail: unknown): string {
  if (detail == null) return "";
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    return detail
      .map((item) => formatApiErrorDetail(item))
      .filter(Boolean)
      .join("; ");
  }
  if (typeof detail === "object" && detail !== null) {
    if ("msg" in detail) {
      return String((detail as { msg: unknown }).msg);
    }
    if (
      "message" in detail &&
      typeof (detail as { message: unknown }).message === "string"
    ) {
      return String((detail as { message: string }).message);
    }
    const entries = Object.entries(detail as Record<string, unknown>);
    if (entries.length > 0) {
      return entries
        .map(([, val]) => formatApiErrorDetail(val))
        .filter(Boolean)
        .join("; ");
    }
    return "";
  }
  return "";
}

const SENSITIVE_DETAIL_HINT =
  /traceback|sqlalchemy|postgresql|integrityerror|exception in worker|node_modules|stripe|twilio|smtp|sendgrid|mailgun|api[_-]?key|secret|password|bearer\s|sk_live|sk_test|pk_live|whsec_|account_sid|auth_token|private_key|credential|oauth|webhook/i;

const MAX_USER_ERROR_LENGTH = 280;

/** Remove stack traces, provider dumps, and secrets from user-visible error text. */
export function sanitizeErrorTextForUser(detail: string): string {
  const t = detail.trim();
  if (!t) return "";
  if (t.length > MAX_USER_ERROR_LENGTH) return "";
  if (SENSITIVE_DETAIL_HINT.test(t)) return "";
  if (/^\s*[\[{]/.test(t)) return "";
  return t;
}

function sanitizeDetail(detail: string): string {
  return sanitizeErrorTextForUser(detail);
}

function kindForStatus(status: number): ApiErrorKind {
  switch (status) {
    case 401:
      return "unauthorized";
    case 403:
      return "forbidden";
    case 404:
      return "not_found";
    case 422:
      return "validation";
    case 429:
      return "rate_limit";
    default:
      if (status >= 500) return "server";
      return "unknown";
  }
}

function defaultMessageForStatus(status: number): string {
  switch (status) {
    case 401:
      return "Your session has expired. Please sign in again.";
    case 403:
      return "You do not have permission to perform this action.";
    case 404:
      return "The requested resource was not found.";
    case 422:
      return "Some fields are invalid. Please review and try again.";
    case 429:
      return "Too many requests. Please wait a moment and try again.";
    default:
      if (status >= 500) {
        return "Something went wrong on our side. Please try again later.";
      }
      return "Something went wrong. Please try again.";
  }
}

/**
 * Map an unknown error to a **user-safe** message (no stack traces).
 * `fallback` is typically an i18n string from the caller.
 */
export function resolveUserFacingApiError(
  err: unknown,
  fallback: string,
): string {
  if (axios.isAxiosError(err)) {
    const ax = err as AxiosError<{ detail?: unknown; message?: string }>;
    const status = ax.response?.status;

    if (ax.code === "ERR_NETWORK" || ax.message === "Network Error") {
      return "Network error. Check your connection and try again.";
    }

    if (status == null) {
      const base = typeof ax.message === "string" ? ax.message : "";
      if (base.toLowerCase().includes("timeout")) {
        return "Request timed out. Please try again.";
      }
      return fallback;
    }

    const rawDetail =
      ax.response?.data && typeof ax.response.data === "object"
        ? (ax.response.data as { detail?: unknown }).detail
        : undefined;

    const fromDetail = sanitizeDetail(formatApiErrorDetail(rawDetail));
    if (fromDetail) return fromDetail;

    const fromMessage =
      ax.response?.data &&
      typeof ax.response.data === "object" &&
      "message" in ax.response.data &&
      typeof (ax.response.data as { message?: unknown }).message === "string"
        ? sanitizeDetail(
            String((ax.response.data as { message: string }).message),
          )
        : "";

    if (fromMessage) return fromMessage;

    return defaultMessageForStatus(status) || fallback;
  }

  if (err instanceof AppHttpError) return err.message;
  if (
    err instanceof Error &&
    typeof err.message === "string" &&
    err.message.trim()
  ) {
    const safe = sanitizeErrorTextForUser(err.message);
    if (safe) return safe;
    return fallback;
  }
  return fallback;
}

export function toAppHttpError(err: unknown): AppHttpError | null {
  if (err instanceof AppHttpError) return err;
  if (!axios.isAxiosError(err)) return null;
  const status = err.response?.status;
  const msg = resolveUserFacingApiError(err, "Request failed.");
  return new AppHttpError(
    msg,
    status != null ? kindForStatus(status) : "unknown",
    status,
  );
}
