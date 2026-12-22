import { http } from "@/lib/api/http";
import { rethrowBlobAxiosError } from "@/lib/api/blobErrors";

export interface AuditLogEntry {
  id: string;
  tenant_id?: string | null;
  actor_user_id?: string | null;
  actor_name?: string | null;
  actor_role?: string | null;
  entity_type: string;
  entity_id?: string | null;
  action: string;
  old_values?: Record<string, unknown> | null;
  new_values?: Record<string, unknown> | null;
  ip_address?: string | null;
  created_at: string;
}

export interface AuditLogListResponse {
  items: AuditLogEntry[];
  total: number;
  skip: number;
  limit: number;
}

export interface ShipmentTimelineEvent {
  id: string;
  source: string;
  event_type: string;
  action: string;
  occurred_at: string;
  actor_user_id?: string | null;
  actor_name?: string | null;
  actor_role?: string | null;
  field_name?: string | null;
  old_values?: Record<string, unknown> | null;
  new_values?: Record<string, unknown> | null;
}

export interface ShipmentTimelineResponse {
  shipment_id: string;
  events: ShipmentTimelineEvent[];
  total: number;
}

export type ExportFormat = "csv" | "excel" | "pdf";

export interface AuditQueryParams {
  skip?: number;
  limit?: number;
  actor_user_id?: string;
  action?: string;
  entity_type?: string;
  entity_id?: string;
  shipment_id?: string;
  warehouse_id?: string;
  date_from?: string;
  date_to?: string;
  filter_tenant_id?: string;
}

export async function listAuditLogs(
  params: AuditQueryParams = {},
): Promise<AuditLogListResponse> {
  const cleaned = Object.fromEntries(
    Object.entries(params).filter(([, v]) => v !== undefined && v !== ""),
  );
  const response = await http.get("/audit/logs", { params: cleaned });
  return response.data;
}

export async function getShipmentTimeline(
  shipmentId: string,
): Promise<ShipmentTimelineResponse> {
  const response = await http.get(
    `/audit/shipments/${encodeURIComponent(shipmentId)}/timeline`,
  );
  return response.data;
}

export async function exportAuditLogs(
  params: AuditQueryParams & { format: ExportFormat },
): Promise<Blob> {
  const cleaned = Object.fromEntries(
    Object.entries(params).filter(([, v]) => v !== undefined && v !== ""),
  );
  try {
    const response = await http.get("/audit/export", {
      params: cleaned,
      responseType: "blob",
    });
    return response.data;
  } catch (error) {
    await rethrowBlobAxiosError(error);
    throw error;
  }
}

export async function exportShipmentTimeline(
  shipmentId: string,
  format: ExportFormat,
): Promise<Blob> {
  try {
    const response = await http.get(
      `/audit/shipments/${encodeURIComponent(shipmentId)}/timeline/export`,
      { params: { format }, responseType: "blob" },
    );
    return response.data;
  } catch (error) {
    await rethrowBlobAxiosError(error);
    throw error;
  }
}

export const auditApi = {
  listAuditLogs,
  getShipmentTimeline,
  exportAuditLogs,
  exportShipmentTimeline,
};
