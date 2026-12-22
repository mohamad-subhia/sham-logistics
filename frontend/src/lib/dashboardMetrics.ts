import type { AnalyticsOverview } from "@/hooks/useWorkspaceDashboardData";
import type { Shipment, ShipmentStatus } from "@/types/index";

const TERMINAL: ShipmentStatus[] = ["delivered", "cancelled"];

export function clampPercent(value: number): number {
  if (!Number.isFinite(value)) return 0;
  return Math.max(0, Math.min(100, value));
}

/** Backend returns on-time rate as 0–100 (percent). Clamp for display. */
export function normalizeOnTimeRatePercent(
  raw: number | null | undefined,
): number {
  return clampPercent(raw ?? 0);
}

/** AI risk from API is 0–1; convert to display percent 0–100. */
export function normalizeRiskPercent(raw: number | null | undefined): number {
  const v = raw ?? 0;
  const pct = v <= 1 ? v * 100 : v;
  return clampPercent(pct);
}

export function formatKpiPercent(value: number): string {
  const c = clampPercent(value);
  if (c === 0) return "0%";
  const rounded = Math.round(c * 10) / 10;
  return Number.isInteger(rounded) ? `${rounded}%` : `${rounded.toFixed(1)}%`;
}

function isTerminalStatus(status: ShipmentStatus): boolean {
  return TERMINAL.includes(status);
}

function isOnTimeDelivery(s: Shipment): boolean {
  if (s.status !== "delivered") return false;
  const actual = s.actual_delivery;
  if (!actual || !s.estimated_delivery) return false;
  return new Date(actual).getTime() <= new Date(s.estimated_delivery).getTime();
}

/** Customer-safe overview derived from that user's shipment list only. */
export function computeOverviewFromShipments(
  shipments: Shipment[],
): AnalyticsOverview {
  if (shipments.length === 0) {
    return {
      total_shipments: 0,
      delivered_shipments: 0,
      in_transit_shipments: 0,
      delayed_shipments: 0,
      on_time_delivery_rate: 0,
      average_ai_risk_score: 0,
    };
  }

  const delivered = shipments.filter((s) => s.status === "delivered");
  const onTime = delivered.filter(isOnTimeDelivery);
  const onTimeRate =
    delivered.length > 0
      ? clampPercent((onTime.length / delivered.length) * 100)
      : 0;

  const avgRisk =
    shipments.reduce((sum, s) => sum + (s.ai_risk_score ?? 0), 0) /
    shipments.length;

  return {
    total_shipments: shipments.length,
    delivered_shipments: delivered.length,
    in_transit_shipments: shipments.filter((s) => s.status === "in_transit")
      .length,
    delayed_shipments: shipments.filter((s) => s.status === "delayed").length,
    on_time_delivery_rate: onTimeRate,
    average_ai_risk_score: Math.max(0, Math.min(1, avgRisk)),
  };
}

export interface DashboardKpis {
  total: number;
  delivered: number;
  inTransit: number;
  delayed: number;
  onTimeRate: number;
  avgRisk: number;
  fromList: boolean;
}

export function buildDashboardKpis(
  overview: AnalyticsOverview | null,
  shipments: Shipment[],
): DashboardKpis {
  if (overview && overview.total_shipments != null) {
    return {
      total: overview.total_shipments ?? 0,
      delivered: overview.delivered_shipments ?? 0,
      inTransit:
        overview.in_transit_shipments ?? overview.active_shipments ?? 0,
      delayed: overview.delayed_shipments ?? 0,
      onTimeRate: normalizeOnTimeRatePercent(overview.on_time_delivery_rate),
      avgRisk: normalizeRiskPercent(overview.average_ai_risk_score),
      fromList: false,
    };
  }

  const total = shipments.length;
  const delivered = shipments.filter((s) => s.status === "delivered").length;
  const inTransit = shipments.filter((s) => s.status === "in_transit").length;
  const delayed = shipments.filter((s) => s.status === "delayed").length;
  const active = shipments.filter((s) => !isTerminalStatus(s.status)).length;
  const derived = computeOverviewFromShipments(shipments);

  return {
    total: total || active,
    delivered,
    inTransit,
    delayed,
    onTimeRate: derived.on_time_delivery_rate ?? 0,
    avgRisk: normalizeRiskPercent(derived.average_ai_risk_score),
    fromList: true,
  };
}
