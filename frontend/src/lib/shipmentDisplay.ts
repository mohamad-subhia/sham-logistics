/** Shipment status labels for tables and badges. */
export function shipmentStatusLabel(
  status: string,
  t: (key: string) => string,
): string {
  const key = `status.${status}`;
  const translated = t(key);
  return translated === key ? status.replace(/_/g, " ") : translated;
}
