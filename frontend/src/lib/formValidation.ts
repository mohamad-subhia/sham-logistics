/**
 * Shared client-side form validators. Keep dependency-free; callers pass i18n messages.
 */

const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

/** E.164: leading +, country code 1–9, 7–14 further digits (8–15 total). */
const E164_RE = /^\+[1-9]\d{7,14}$/;

export function trimValue(raw: string): string {
  return raw.trim();
}

export function isNonEmpty(raw: string): boolean {
  return trimValue(raw).length > 0;
}

export function isValidEmail(raw: string): boolean {
  const v = trimValue(raw);
  if (!v) return false;
  return EMAIL_RE.test(v);
}

export function isValidPhoneE164(raw: string): boolean {
  const v = trimValue(raw);
  if (!v) return false;
  return E164_RE.test(v);
}

export function isValidDateTimeLocal(raw: string): boolean {
  const v = trimValue(raw);
  if (!v) return false;
  const d = new Date(v);
  return !Number.isNaN(d.getTime());
}

export function isValidNumberInRange(
  value: number,
  min: number,
  max: number,
): boolean {
  return Number.isFinite(value) && value >= min && value <= max;
}

export function isPositiveNumber(value: number): boolean {
  return Number.isFinite(value) && value > 0;
}

export function isNonNegativeNumber(value: number): boolean {
  return Number.isFinite(value) && value >= 0;
}

export type CoordParseResult = "empty" | "invalid" | number;

export function parseCoordValue(
  raw: string,
  min: number,
  max: number,
  required = false,
): CoordParseResult {
  const s = trimValue(raw);
  if (!s) return required ? "invalid" : "empty";
  const n = Number(s);
  if (!Number.isFinite(n) || n < min || n > max) return "invalid";
  return n;
}

export function formatCoord(n: number): string {
  return String(Math.round(n * 1e6) / 1e6);
}

export type PriceValidation = "ok" | "negative" | "totalLtBase";

export function validatePricePair(
  base: number,
  total: number,
): PriceValidation {
  if (!isNonNegativeNumber(base) || !isNonNegativeNumber(total)) {
    return "negative";
  }
  if (total < base) return "totalLtBase";
  return "ok";
}
