"use client";

/**
 * React hook — minute-by-minute simulated GPS for public tracking pages.
 */

import { useEffect, useMemo, useRef, useState } from "react";
import type { Location, ShipmentStatus } from "@/types/index";
import {
  computeSimulationState,
  hasValidRouteCoords,
  shouldSimulateShipmentMovement,
} from "@/lib/shipmentMovementSimulation";

/**
 * Tick interval aligned with simulation minute steps.
 */
const TICK_MS = 60_000;

interface UseSimulatedShipmentLocationOptions {
  enabled?: boolean;
  /**
   * Reset simulation session clock when tracked shipment changes.
   */
  resetKey?: string;
  status: ShipmentStatus;
  origin: Location;
  destination: Location;
  estimatedDelivery?: string | null;
  /**
   * Real GPS location from API (fallback when simulation is disabled).
   */
  apiLocation?: Location | null;
}

export function useSimulatedShipmentLocation({
  enabled = true,
  resetKey,
  status,
  origin,
  destination,
  estimatedDelivery,
  apiLocation,
}: UseSimulatedShipmentLocationOptions) {
  const sessionStartedAtRef = useRef(Date.now());
  const [tick, setTick] = useState(0);

  // Reset session clock whenever the tracked shipment identity changes.
  useEffect(() => {
    sessionStartedAtRef.current = Date.now();
    setTick(0);
  }, [resetKey]);

  const canSimulate =
    enabled &&
    shouldSimulateShipmentMovement(status) &&
    hasValidRouteCoords(origin, destination);

  useEffect(() => {
    if (!canSimulate) return;
    // Advance simulation once per minute while the page is open.
    const id = window.setInterval(() => setTick((n) => n + 1), TICK_MS);
    return () => window.clearInterval(id);
  }, [canSimulate]);

  const simulation = useMemo(
    () =>
      computeSimulationState({
        status,
        origin,
        destination,
        estimatedDelivery,
        sessionStartedAtMs: sessionStartedAtRef.current,
        nowMs: Date.now() + tick * 0,
      }),
    [
      status,
      origin,
      destination,
      estimatedDelivery,
      tick,
    ],
  );

  // Prefer simulated coords; fall back to API GPS when simulation is off.
  const displayLocation =
    canSimulate && simulation.location
      ? simulation.location
      : (apiLocation ?? null);

  return {
    displayLocation,
    isSimulated: canSimulate && simulation.active,
    routeProgress: canSimulate ? simulation.progress : undefined,
    elapsedMinutes: simulation.elapsedMinutes,
    durationMinutes: simulation.durationMinutes,
  };
}
