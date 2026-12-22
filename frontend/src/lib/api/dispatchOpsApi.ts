import { http } from "@/lib/api/http";

export interface DispatcherDashboard {
  active_drivers: number;
  delayed_shipments: number;
  ai_risk_shipments: number;
  queue_size: number;
  route_conflicts: number;
  open_escalations: number;
  queue_preview: QueueItem[];
  delayed_preview: QueueItem[];
  ai_risk_preview: QueueItem[];
}

export interface DispatchManagerDashboard {
  dispatcher_count: number;
  active_dispatchers: number;
  open_escalations: number;
  queue_size: number;
  assignments_today: number;
  on_time_rate: number;
  kpis: Record<string, number>;
  dispatchers: Array<{
    id: string;
    full_name: string;
    role: string;
    active_shipments: number;
    is_available: boolean;
  }>;
  escalations: Array<{
    id: string;
    shipment_id: string;
    tracking_number?: string | null;
    priority: string;
    status: string;
    reason: string;
  }>;
}

export interface QueueItem {
  id: string;
  tracking_number: string;
  status: string;
  description: string;
  is_urgent: boolean;
  driver_id?: string | null;
  estimated_delivery: string;
  ai_delay_probability: number;
  created_at: string;
}

export interface ActiveDriver {
  id: string;
  full_name: string;
  email: string;
  active_shipments: number;
  is_available: boolean;
  location?: { lat: number; lng: number } | null;
  shipment_ids: string[];
}

export interface RouteConflict {
  driver_id: string;
  driver_name: string;
  conflict_type: string;
  shipment_count: number;
  shipment_ids: string[];
  severity: string;
}

export interface Escalation {
  id: string;
  shipment_id: string;
  tracking_number?: string | null;
  status: string;
  priority: string;
  reason: string;
  resolution_notes?: string | null;
  created_at: string;
}

export interface DispatchActivity {
  id: string;
  activity_type: string;
  shipment_id?: string | null;
  actor_user_id?: string | null;
  details: Record<string, unknown>;
  created_at: string;
}

export interface DispatchShipmentPayload {
  customer_id: string;
  origin: {
    lat: number;
    lng: number;
    address: string;
    city: string;
    country?: string;
  };
  destination: {
    lat: number;
    lng: number;
    address: string;
    city: string;
    country?: string;
  };
  estimated_delivery: string;
  weight_kg: number;
  package_type: string;
  description: string;
  base_price: number;
  total_price: number;
  notes?: string;
  is_urgent?: boolean;
  driver_id?: string;
  warehouse_id?: string;
  notification_email?: string;
  notification_phone_e164?: string;
  mobile_notify_preference?: "auto" | "whatsapp" | "sms";
  notify_on_location_updates?: boolean;
}

export async function getDispatcherDashboard(): Promise<DispatcherDashboard> {
  const response = await http.get<DispatcherDashboard>(
    "/dispatch-ops/dashboard/dispatcher",
  );
  return response.data;
}

export async function getManagerDashboard(): Promise<DispatchManagerDashboard> {
  const response = await http.get<DispatchManagerDashboard>(
    "/dispatch-ops/dashboard/manager",
  );
  return response.data;
}

export async function getQueue(): Promise<{
  items: QueueItem[];
  total: number;
}> {
  const response = await http.get<{ items: QueueItem[]; total: number }>(
    "/dispatch-ops/queue",
  );
  return response.data;
}

export async function getActiveDrivers(): Promise<{
  drivers: ActiveDriver[];
  total: number;
}> {
  const response = await http.get<{ drivers: ActiveDriver[]; total: number }>(
    "/dispatch-ops/drivers/active",
  );
  return response.data;
}

export async function getRouteConflicts(): Promise<{
  conflicts: RouteConflict[];
  total: number;
}> {
  const response = await http.get<{
    conflicts: RouteConflict[];
    total: number;
  }>("/dispatch-ops/conflicts/route");
  return response.data;
}

export async function bulkAssign(
  assignments: Array<{ shipment_id: string; driver_id: string }>,
): Promise<{ succeeded: number; failed: number }> {
  const response = await http.post<{ succeeded: number; failed: number }>(
    "/dispatch-ops/assign/bulk",
    { assignments },
  );
  return response.data;
}

export async function reassignShipment(
  shipmentId: string,
  driverId: string,
  note?: string,
): Promise<void> {
  await http.post(`/dispatch-ops/shipments/${shipmentId}/reassign`, {
    driver_id: driverId,
    note,
  });
}

export async function overrideAssignment(
  shipmentId: string,
  driverId: string,
  reason?: string,
): Promise<void> {
  await http.post("/dispatch-ops/override-assignment", {
    shipment_id: shipmentId,
    driver_id: driverId,
    reason,
  });
}

export async function addDispatchNote(
  shipmentId: string,
  body: string,
  isInternal = true,
): Promise<void> {
  await http.post(`/dispatch-ops/shipments/${shipmentId}/notes`, {
    body,
    is_internal: isInternal,
  });
}

export async function createEscalation(payload: {
  shipment_id: string;
  reason: string;
  priority?: string;
}): Promise<Escalation> {
  const response = await http.post<Escalation>(
    "/dispatch-ops/escalations",
    payload,
  );
  return response.data;
}

export async function updateEscalation(
  escalationId: string,
  payload: {
    status?: string;
    priority?: string;
    resolution_notes?: string;
  },
): Promise<Escalation> {
  const response = await http.patch<Escalation>(
    `/dispatch-ops/escalations/${escalationId}`,
    payload,
  );
  return response.data;
}

export async function listEscalations(): Promise<{
  items: Escalation[];
  total: number;
}> {
  const response = await http.get<{ items: Escalation[]; total: number }>(
    "/dispatch-ops/escalations",
  );
  return response.data;
}

export async function resolveEscalation(
  escalationId: string,
  resolutionNotes?: string,
): Promise<Escalation> {
  const response = await http.post<Escalation>(
    `/dispatch-ops/escalations/${escalationId}/resolve`,
    null,
    { params: { resolution_notes: resolutionNotes } },
  );
  return response.data;
}

export async function createDispatchShipment(
  payload: DispatchShipmentPayload,
): Promise<any> {
  const response = await http.post("/dispatch-ops/shipments", payload);
  return response.data;
}

export async function updateDispatchShipment(
  shipmentId: string,
  payload: Partial<DispatchShipmentPayload>,
): Promise<any> {
  const response = await http.patch(
    `/dispatch-ops/shipments/${shipmentId}`,
    payload,
  );
  return response.data;
}

export async function deleteDispatchShipment(
  shipmentId: string,
): Promise<void> {
  await http.delete(`/dispatch-ops/shipments/${shipmentId}`);
}

export async function listDispatchActivity(
  params: { shipment_id?: string; limit?: number } = {},
): Promise<{ items: DispatchActivity[]; total: number }> {
  const response = await http.get<{ items: DispatchActivity[]; total: number }>(
    "/dispatch-ops/activity",
    { params },
  );
  return response.data;
}

export async function handleDelay(
  shipmentId: string,
  payload: {
    action: "note" | "reassign" | "escalate" | "resolve" | "retry";
    note?: string;
    driver_id?: string;
    escalation_reason?: string;
  },
): Promise<void> {
  await http.post(
    `/dispatch-ops/shipments/${shipmentId}/handle-delay`,
    payload,
  );
}

export const dispatchOpsApi = {
  getDispatcherDashboard,
  getManagerDashboard,
  getQueue,
  getActiveDrivers,
  getRouteConflicts,
  bulkAssign,
  reassignShipment,
  overrideAssignment,
  addDispatchNote,
  createEscalation,
  updateEscalation,
  resolveEscalation,
  listEscalations,
  createDispatchShipment,
  updateDispatchShipment,
  deleteDispatchShipment,
  listDispatchActivity,
  handleDelay,
};
