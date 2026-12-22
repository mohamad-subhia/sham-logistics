import type { PublicDeliveryInsight } from "@/types/publicTracking";
import type { ShipmentStatus } from "@/types/index";

/** Internal / ops factor keys — never show to public customers. */
const INTERNAL_FACTOR_KEYS = new Set([
  "route_duration",
  "driver_reliability",
  "delay_history",
  "customer_sla",
  "night_driving",
  "high_risk_zones",
  "route_deviation",
  "warehouse_congestion",
  "warehouse_load",
  "border_crossing",
  "border_congestion",
  "geopolitical_risk",
  "theft_risk",
  "shipment_type_risk",
  "sla_risk",
  "anomaly_detected",
  "long_distance",
  "distance",
  "urgent_shipment",
  "urgent",
]);

const CUSTOMER_SAFE_FACTOR_KEYS = new Set([
  "weather",
  "adverse_weather",
  "heavy_traffic",
  "traffic",
  "peak_hours",
]);

export type ConfidenceTier = "high" | "medium" | "low";
export type DeliveryOutlook =
  | "on_schedule"
  | "minor_delay"
  | "moderate_delay"
  | "high_delay";
export type ArrivalPrediction = "early" | "on_time" | "late";

export function isInternalFactorKey(name: string): boolean {
  const key = name.trim().toLowerCase();
  if (CUSTOMER_SAFE_FACTOR_KEYS.has(key)) return false;
  if (INTERNAL_FACTOR_KEYS.has(key)) return true;
  return /driver|warehouse|border|sla|deviation|reliability|theft|geopolitical|anomaly|duration|risk_zone/i.test(
    key,
  );
}

export function computeAiConfidence(
  insight: PublicDeliveryInsight | null,
): number {
  if (!insight) return 72;
  const delay = Math.max(0, Math.min(1, insight.delay_probability ?? 0));
  const risk =
    insight.risk_level === "high"
      ? 0.85
      : insight.risk_level === "medium"
        ? 0.5
        : 0.15;
  const raw = Math.round(100 - delay * 55 - risk * 35);
  return Math.max(42, Math.min(98, raw));
}

export function confidenceTier(confidence: number): ConfidenceTier {
  if (confidence >= 78) return "high";
  if (confidence >= 55) return "medium";
  return "low";
}

export function computeDeliveryOutlook(
  insight: PublicDeliveryInsight | null,
): DeliveryOutlook {
  if (!insight) return "on_schedule";
  const delayPct = (insight.delay_probability ?? 0) * 100;
  if (delayPct >= 65 || insight.risk_level === "high") return "high_delay";
  if (delayPct >= 40 || insight.risk_level === "medium")
    return "moderate_delay";
  if (delayPct >= 22) return "minor_delay";
  return "on_schedule";
}

export function computeArrivalPrediction(
  insight: PublicDeliveryInsight | null,
): { kind: ArrivalPrediction; score: number } {
  const confidence = computeAiConfidence(insight);
  const outlook = computeDeliveryOutlook(insight);
  if (outlook === "high_delay" || outlook === "moderate_delay") {
    return { kind: "late", score: Math.max(55, 100 - confidence) };
  }
  if (outlook === "minor_delay") {
    return { kind: "on_time", score: confidence };
  }
  if (confidence >= 85) {
    return { kind: "early", score: confidence };
  }
  return { kind: "on_time", score: confidence };
}

export function buildCustomerInsightBullets(
  insight: PublicDeliveryInsight | null,
  t: (key: string) => string,
): string[] {
  const outlook = computeDeliveryOutlook(insight);
  const bullets: string[] = [];

  if (outlook === "on_schedule") {
    bullets.push(t("track.cinematic.bullet.normal"));
    bullets.push(t("track.cinematic.bullet.trafficOk"));
    bullets.push(t("track.cinematic.bullet.windowOk"));
  } else if (outlook === "minor_delay") {
    bullets.push(t("track.cinematic.bullet.minor"));
    bullets.push(t("track.cinematic.bullet.monitoring"));
  } else if (outlook === "moderate_delay") {
    bullets.push(t("track.cinematic.bullet.moderate"));
    bullets.push(t("track.cinematic.bullet.monitoring"));
  } else {
    bullets.push(t("track.cinematic.bullet.high"));
    bullets.push(t("track.cinematic.bullet.monitoring"));
  }

  if (insight?.summary) {
    const s = insight.summary.trim();
    if (
      s.length > 12 &&
      s.length < 200 &&
      !/driver|warehouse|border|sla|score/i.test(s)
    ) {
      bullets.push(s);
    }
  }

  return bullets.slice(0, 4);
}

export const JOURNEY_STEPS: { status: ShipmentStatus; key: string }[] = [
  { status: "created", key: "track.cinematic.step.created" },
  { status: "picked_up", key: "track.cinematic.step.pickedUp" },
  { status: "in_transit", key: "track.cinematic.step.inTransit" },
  { status: "delivered", key: "track.cinematic.step.delivered" },
];

export function journeyProgressIndex(current: ShipmentStatus): number {
  const map: Record<ShipmentStatus, number> = {
    created: 0,
    assigned: 0,
    picked_up: 1,
    in_transit: 2,
    delivered: 3,
    delayed: 2,
    cancelled: 0,
  };
  return map[current] ?? 0;
}

export function tierGlowColor(tier: ConfidenceTier): string {
  if (tier === "high") return "#34d399";
  if (tier === "medium") return "#fbbf24";
  return "#f87171";
}
