import type { Location, ShipmentStatus } from "@/types/index";

/**
 * Public tracking route simulation — progress math along origin→destination.
 */

/**
 * Statuses eligible for session-based public route simulation.
 */
export const SIMULATED_MOVEMENT_STATUSES: ShipmentStatus[] = [
  "assigned",
  "picked_up",
  "in_transit",
  "delayed",
];

const MIN_DURATION_MIN = 15;
const MAX_DURATION_MIN = 180;
const DEFAULT_DURATION_MIN = 45;

/**
 * Whether the shipment status qualifies for movement simulation.
 */
export function shouldSimulateShipmentMovement(
  status: ShipmentStatus,
): boolean {
  return SIMULATED_MOVEMENT_STATUSES.includes(status);
}

/**
 * Both endpoints must have finite non-zero coordinates.
 */
export function hasValidRouteCoords(
  origin: Location,
  destination: Location,
): boolean {
  const ok = (loc: Location) =>
    Number.isFinite(loc.lat) &&
    Number.isFinite(loc.lng) &&
    !(loc.lat === 0 && loc.lng === 0);
  return ok(origin) && ok(destination);
}

/**
 * Initial route position when the page opens (by shipment status).
 */
export function initialRouteProgress(status: ShipmentStatus): number {
  switch (status) {
    case "assigned":
      return 0.1;
    case "picked_up":
      return 0.22;
    case "in_transit":
      return 0.48;
    case "delayed":
      return 0.38;
    default:
      return 0;
  }
}

/**
 * Duration (minutes) for simulated completion, bounded and ETA-aware.
 */
export function simulationDurationMinutes(
  estimatedDelivery?: string | null,
): number {
  if (estimatedDelivery) {
    const eta = new Date(estimatedDelivery).getTime();
    if (!Number.isNaN(eta)) {
      const mins = Math.ceil((eta - Date.now()) / 60_000);
      if (mins >= MIN_DURATION_MIN) {
        return Math.min(mins, MAX_DURATION_MIN);
      }
    }
  }
  return DEFAULT_DURATION_MIN;
}

/**
 * Linear interpolation between two geo points at progress t ∈ [0,1].
 */
export function interpolateAlongRoute(
  origin: Location,
  destination: Location,
  progress: number,
): Location {
  const t = Math.max(0, Math.min(1, progress));
  return {
    lat: origin.lat + (destination.lat - origin.lat) * t,
    lng: origin.lng + (destination.lng - origin.lng) * t,
    address: origin.address || "",
    city: origin.city,
    country: origin.country,
  };
}

/**
 * Inputs for one simulation tick (session clock + shipment snapshot).
 */
export interface SimulationStateInput {
  status: ShipmentStatus;
  origin: Location;
  destination: Location;
  estimatedDelivery?: string | null;
  sessionStartedAtMs: number;
  nowMs?: number;
}

/**
 * Output — active flag, route progress, interpolated location, timing.
 */
export interface SimulationState {
  active: boolean;
  progress: number;
  location: Location | null;
  elapsedMinutes: number;
  durationMinutes: number;
}

/**
 * Core simulation step — advances progress each minute from session start.
 */
export function computeSimulationState(
  input: SimulationStateInput,
): SimulationState {
  const {
    status,
    origin,
    destination,
    estimatedDelivery,
    sessionStartedAtMs,
    nowMs = Date.now(),
  } = input;

  if (status === "delivered") {
    return {
      active: false,
      progress: 1,
      location: hasValidRouteCoords(origin, destination)
        ? { ...destination, address: destination.address || "" }
        : null,
      elapsedMinutes: 0,
      durationMinutes: 0,
    };
  }

  if (
    !shouldSimulateShipmentMovement(status) ||
    !hasValidRouteCoords(origin, destination)
  ) {
    return {
      active: false,
      progress: 0,
      location: null,
      elapsedMinutes: 0,
      durationMinutes: 0,
    };
  }

  const initial = initialRouteProgress(status);
  const durationMinutes = simulationDurationMinutes(estimatedDelivery);
  const elapsedMinutes = Math.max(
    0,
    Math.floor((nowMs - sessionStartedAtMs) / 60_000),
  );
  const step = (1 - initial) / durationMinutes;
  const progress = Math.min(1, initial + step * elapsedMinutes);

  return {
    active: true,
    progress,
    location: interpolateAlongRoute(origin, destination, progress),
    elapsedMinutes,
    durationMinutes,
  };
}
