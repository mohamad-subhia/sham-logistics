import type { Shipment } from "@/types/index";

/** Human-readable warehouse label — never returns a raw UUID. */
export function getShipmentWarehouseLabel(
  shipment: Pick<Shipment, "warehouse_name">,
  t: (key: string) => string,
): string {
  const name = shipment.warehouse_name?.trim();
  if (name) return name;
  return t("warehouse.noneAssigned");
}
