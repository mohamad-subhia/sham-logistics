import { http } from "@/lib/api/http";

export interface WarehouseTask {
  id: string;
  warehouse_id: string;
  shipment_id?: string | null;
  task_type: string;
  status: string;
  priority: number;
  title: string;
  notes?: string | null;
  assigned_to_user_id?: string | null;
  due_at?: string | null;
  completed_at?: string | null;
  created_at: string;
}

export interface ManagerDashboard {
  inbound_shipments: number;
  outbound_shipments: number;
  delayed_shipments: number;
  total_shipments: number;
  capacity_used: number;
  capacity_total: number;
  assigned_staff: number;
  pending_tasks: number;
  warehouses: Array<{
    id: string;
    name: string;
    inbound: number;
    outbound: number;
    delayed: number;
    total: number;
    capacity: number;
    utilization_pct?: number | null;
  }>;
  alerts: Array<{
    type: string;
    severity: string;
    count?: number;
    utilization_pct?: number;
  }>;
}

export interface StaffDashboard {
  assigned_tasks: WarehouseTask[];
  task_count: number;
}

export interface ScanResult {
  shipment_id: string;
  tracking_number: string;
  status: string;
  warehouse_id?: string | null;
  warehouse_name?: string | null;
  description?: string;
  is_urgent?: boolean;
  verified?: boolean;
}

export interface WarehouseAnalytics {
  warehouse_id: string;
  name: string;
  inbound: number;
  outbound: number;
  delayed: number;
  total: number;
  capacity: number;
  utilization_pct?: number | null;
  activity_count: number;
}

export interface WarehouseShipmentRow {
  id: string;
  tracking_number: string;
  status: string;
  description: string;
  is_urgent: boolean;
  created_at: string;
}

export async function getManagerDashboard(
  warehouseId?: string,
): Promise<ManagerDashboard> {
  const response = await http.get<ManagerDashboard>(
    "/warehouse-ops/dashboard/manager",
    {
      params: warehouseId ? { warehouse_id: warehouseId } : {},
    },
  );
  return response.data;
}

export async function getStaffDashboard(): Promise<StaffDashboard> {
  const response = await http.get<StaffDashboard>(
    "/warehouse-ops/dashboard/staff",
  );
  return response.data;
}

export async function listWarehouseTasks(params?: {
  warehouse_id?: string;
  assigned_to_me?: boolean;
  status_filter?: string;
}): Promise<{ items: WarehouseTask[]; total: number }> {
  const response = await http.get("/warehouse-ops/tasks", {
    params: params ?? {},
  });
  return response.data;
}

export async function createWarehouseTask(payload: {
  warehouse_id: string;
  task_type: string;
  title: string;
  shipment_id?: string;
  assigned_to_user_id?: string;
  notes?: string;
  priority?: number;
}): Promise<WarehouseTask> {
  const response = await http.post<WarehouseTask>(
    "/warehouse-ops/tasks",
    payload,
  );
  return response.data;
}

export async function updateWarehouseTaskStatus(
  taskId: string,
  status: string,
): Promise<WarehouseTask> {
  const response = await http.patch<WarehouseTask>(
    `/warehouse-ops/tasks/${taskId}`,
    { status },
  );
  return response.data;
}

export async function scanLookup(
  tracking_number: string,
  warehouse_id?: string,
): Promise<ScanResult> {
  const response = await http.post<ScanResult>("/warehouse-ops/scan/lookup", {
    tracking_number,
    warehouse_id,
  });
  return response.data;
}

export async function scanVerify(
  warehouse_id: string,
  tracking_number: string,
): Promise<ScanResult> {
  const response = await http.post<ScanResult>("/warehouse-ops/scan/verify", {
    warehouse_id,
    tracking_number,
  });
  return response.data;
}

export async function receiveShipment(
  warehouse_id: string,
  shipment_id: string,
  notes?: string,
): Promise<{ shipment_id: string; status: string }> {
  const response = await http.post("/warehouse-ops/operations/receive", {
    warehouse_id,
    shipment_id,
    notes,
  });
  return response.data;
}

export async function getWarehouseAnalytics(
  warehouseId: string,
): Promise<WarehouseAnalytics> {
  const response = await http.get<WarehouseAnalytics>(
    `/warehouse-ops/warehouses/${encodeURIComponent(warehouseId)}/analytics`,
  );
  return response.data;
}

export async function listWarehouseShipments(
  warehouseId: string,
  direction?: "inbound" | "outbound" | "delayed",
): Promise<WarehouseShipmentRow[]> {
  const response = await http.get<WarehouseShipmentRow[]>(
    `/warehouse-ops/warehouses/${encodeURIComponent(warehouseId)}/shipments`,
    { params: direction ? { direction } : {} },
  );
  return response.data;
}

export const warehouseOpsApi = {
  getManagerDashboard,
  getStaffDashboard,
  listWarehouseTasks,
  createWarehouseTask,
  updateWarehouseTaskStatus,
  scanLookup,
  scanVerify,
  receiveShipment,
  getWarehouseAnalytics,
  listWarehouseShipments,
};
