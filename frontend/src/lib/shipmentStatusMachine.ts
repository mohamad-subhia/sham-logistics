import type { ShipmentStatus } from "@/types/index";

/**
 * Mirrors backend `ShipmentService.VALID_STATUS_TRANSITIONS` (source of truth).
 */
export const BACKEND_SHIPMENT_STATUS_TRANSITIONS: Record<
  ShipmentStatus,
  ShipmentStatus[]
> = {
  created: ["assigned", "picked_up", "delayed", "cancelled"],
  assigned: ["picked_up", "cancelled"],
  picked_up: ["in_transit", "delayed", "cancelled"],
  in_transit: ["delivered", "delayed"],
  delivered: [],
  delayed: ["in_transit", "delivered", "cancelled"],
  cancelled: [],
};
