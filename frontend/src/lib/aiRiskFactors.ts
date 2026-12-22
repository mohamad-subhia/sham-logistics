export interface AiRiskFactorDisplayItem {
  id: string;
  title: string;
  impactPct: number | null;
  description: string;
}

type TranslateFn = (key: string) => string;

/** Known backend factor names → i18n keys. */
const FACTOR_NAME_KEYS: Record<string, string> = {
  long_distance: "ai.factor.longDistance",
  distance: "ai.factor.longDistance",
  border_crossing: "ai.factor.borderCrossing",
  weather: "ai.factor.weather",
  adverse_weather: "ai.factor.weather",
  heavy_traffic: "ai.factor.traffic",
  traffic: "ai.factor.traffic",
  warehouse_congestion: "ai.factor.warehouseCongestion",
  peak_hours: "ai.factor.peakHours",
  urgent_shipment: "ai.factor.urgentShipment",
  urgent: "ai.factor.urgentShipment",
};

/** Known factors with polished customer-facing copy. */
const POLISHED_DESC_KEYS: Record<string, string> = {
  long_distance: "ai.factor.desc.longDistance",
  distance: "ai.factor.desc.longDistance",
  border_crossing: "ai.factor.desc.borderCrossing",
  weather: "ai.factor.desc.weather",
  adverse_weather: "ai.factor.desc.weather",
  heavy_traffic: "ai.factor.desc.traffic",
  traffic: "ai.factor.desc.traffic",
  warehouse_congestion: "ai.factor.desc.warehouseCongestion",
  peak_hours: "ai.factor.desc.peakHours",
  urgent_shipment: "ai.factor.desc.urgentShipment",
  urgent: "ai.factor.desc.urgentShipment",
};

const DEFAULT_LOCALE = "en-US";

function snakeToSentenceLabel(raw: string): string {
  const cleaned = raw.replace(/_/g, " ").trim().toLowerCase();
  if (!cleaned) return "";
  return cleaned.charAt(0).toUpperCase() + cleaned.slice(1);
}

function resolveFactorTitle(nameRaw: string, t: TranslateFn): string {
  const key = nameRaw.trim().toLowerCase();
  if (!key) return "";
  const i18nKey = FACTOR_NAME_KEYS[key];
  if (i18nKey) {
    const translated = t(i18nKey);
    if (translated && translated !== i18nKey) return translated;
  }
  return snakeToSentenceLabel(key);
}

function applyTemplate(template: string, vars: Record<string, string>): string {
  return Object.entries(vars).reduce(
    (result, [key, value]) =>
      result.replace(new RegExp(`\\{${key}\\}`, "g"), value),
    template,
  );
}

/** Extract a distance in km from backend prose, e.g. "(2790.57km)" or "2790 km". */
export function extractKmFromDescription(desc: string): number | null {
  const match = desc.match(/([\d][\d,.\s]*)\s*km/i);
  if (!match) return null;
  const normalized = match[1].replace(/[\s,]/g, "");
  const n = Number(normalized);
  if (!Number.isFinite(n) || n < 0) return null;
  return Math.round(n);
}

/** Light cleanup for unknown backend descriptions — rounds km, softens wording. */
export function sanitizeTechnicalDescription(
  desc: string,
  locale: string,
): string {
  let out = desc;

  out = out.replace(/\(([\d][\d,.\s]*)\s*km\)/gi, (_, num: string) => {
    const km = Math.round(Number(num.replace(/[\s,]/g, "")));
    if (!Number.isFinite(km)) return "";
    const formatted = km.toLocaleString(locale);
    return locale.startsWith("ar")
      ? `(حوالي ${formatted} كم)`
      : `(about ${formatted} km)`;
  });

  out = out.replace(/([\d][\d,.\s]*)\s*km/gi, (_, num: string) => {
    const km = Math.round(Number(num.replace(/[\s,]/g, "")));
    if (!Number.isFinite(km)) return `${num.trim()} km`;
    const formatted = km.toLocaleString(locale);
    return locale.startsWith("ar") ? `${formatted} كم` : `${formatted} km`;
  });

  out = out
    .replace(/\bincreases risk\b/gi, "may increase the chance of delay")
    .replace(/\bmay impact delivery\b/gi, "may affect delivery timing")
    .replace(/\s{2,}/g, " ")
    .trim();

  return out;
}

function polishFactorDescription(
  nameRaw: string,
  rawDescription: string,
  t: TranslateFn,
  locale: string,
): string {
  const key = nameRaw.trim().toLowerCase();

  if (key === "long_distance" || key === "distance") {
    const km = extractKmFromDescription(rawDescription);
    if (km != null) {
      const formatted = km.toLocaleString(locale);
      const template = t("ai.factor.desc.longDistanceWithKm");
      if (template && template !== "ai.factor.desc.longDistanceWithKm") {
        return applyTemplate(template, { distance: formatted });
      }
    }
    const generic = t("ai.factor.desc.longDistance");
    if (generic && generic !== "ai.factor.desc.longDistance") return generic;
  }

  const descKey = POLISHED_DESC_KEYS[key];
  if (descKey) {
    const polished = t(descKey);
    if (polished && polished !== descKey) return polished;
  }

  if (!rawDescription) return "";

  if (
    /[\d.]{5,}|\(\d|km\)|increases risk|heavily loaded|peak traffic/i.test(
      rawDescription,
    )
  ) {
    return sanitizeTechnicalDescription(rawDescription, locale);
  }

  return rawDescription;
}

/** Normalize impact to 0–100 integer percent. */
export function formatImpactPercent(raw: unknown): number | null {
  if (raw === null || raw === undefined || raw === "") return null;
  const n = typeof raw === "number" ? raw : Number(raw);
  if (!Number.isFinite(n)) return null;
  if (n > 1 && n <= 100) return Math.round(n);
  if (n >= 0 && n <= 1) return Math.round(n * 100);
  return Math.min(100, Math.max(0, Math.round(n)));
}

function flattenRawInput(raw: unknown): unknown[] {
  if (raw == null) return [];

  if (typeof raw === "string") {
    const trimmed = raw.trim();
    if (!trimmed) return [];
    try {
      return flattenRawInput(JSON.parse(trimmed));
    } catch {
      return [];
    }
  }

  if (Array.isArray(raw)) return raw;

  if (typeof raw === "object") {
    const obj = raw as Record<string, unknown>;
    if (
      "name" in obj ||
      "description" in obj ||
      "impact" in obj ||
      "label" in obj
    ) {
      return [obj];
    }
    return Object.entries(obj).map(([key, value]) => {
      if (value && typeof value === "object" && !Array.isArray(value)) {
        return { name: key, ...(value as Record<string, unknown>) };
      }
      return { name: key, description: value != null ? String(value) : "" };
    });
  }

  return [];
}

function parseFactorItem(
  item: unknown,
  index: number,
  t: TranslateFn,
  locale: string,
): AiRiskFactorDisplayItem | null {
  if (typeof item === "string") {
    const trimmed = item.trim();
    if (!trimmed) return null;
    if (trimmed.startsWith("{") || trimmed.startsWith("[")) {
      try {
        return parseFactorItem(JSON.parse(trimmed), index, t, locale);
      } catch {
        return null;
      }
    }
    return {
      id: `factor-${index}`,
      title: trimmed,
      impactPct: null,
      description: "",
    };
  }

  if (!item || typeof item !== "object") return null;

  const o = item as Record<string, unknown>;
  const nameRaw = String(o.name ?? o.label ?? o.factor ?? o.type ?? "").trim();
  const rawDescription = String(
    o.description ?? o.message ?? o.detail ?? o.text ?? "",
  ).trim();
  const impactPct = formatImpactPercent(
    o.impact ?? o.weight ?? o.score ?? o.severity,
  );

  const titleFromName = nameRaw ? resolveFactorTitle(nameRaw, t) : "";

  if (!titleFromName && !rawDescription) return null;

  const polishedDescription = nameRaw
    ? polishFactorDescription(nameRaw, rawDescription, t, locale)
    : rawDescription
      ? sanitizeTechnicalDescription(rawDescription, locale)
      : "";

  return {
    id: nameRaw ? `factor-${nameRaw}-${index}` : `factor-${index}`,
    title: titleFromName || polishedDescription || rawDescription,
    impactPct,
    description:
      titleFromName &&
      polishedDescription &&
      polishedDescription !== titleFromName
        ? polishedDescription
        : !titleFromName && polishedDescription
          ? ""
          : polishedDescription,
  };
}

/**
 * Parse ai_risk_factors from API payloads into safe display items.
 * Never throws — returns [] for null, malformed JSON, or unrecognised shapes.
 */
export function formatAiRiskFactors(
  raw: unknown,
  t: TranslateFn,
  locale: string = DEFAULT_LOCALE,
): AiRiskFactorDisplayItem[] {
  try {
    const items = flattenRawInput(raw);
    const parsed: AiRiskFactorDisplayItem[] = [];
    for (let i = 0; i < items.length; i++) {
      const item = parseFactorItem(items[i], i, t, locale);
      if (item) parsed.push(item);
    }
    return parsed;
  } catch {
    return [];
  }
}
