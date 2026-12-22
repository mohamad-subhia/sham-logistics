import { http } from "@/lib/api/http";

/** GET /api/v1/warehouses — tenant storage sites. */
export const WAREHOUSE_API_AVAILABLE = true;

export interface Warehouse {
  id: string;
  name: string;
  address?: string | null;
  city?: string | null;
  country?: string | null;
  latitude?: number | null;
  longitude?: number | null;
  capacity?: number | null;
  is_active: boolean;
  notes?: string | null;
  created_at: string;
  updated_at: string;
  shipment_count?: number;
  active_shipments?: number;
  inbound_count?: number;
  outbound_count?: number;
}

export interface WarehouseListResponse {
  items: Warehouse[];
  total: number;
  skip: number;
  limit: number;
}

export interface WarehouseMetrics {
  total: number;
  active: number;
  inactive: number;
  assigned_shipments: number;
  pending_pickup: number;
  in_transit: number;
  delayed: number;
}

export interface WarehouseCreatePayload {
  name: string;
  address?: string;
  city?: string;
  country?: string;
  latitude?: number;
  longitude?: number;
  capacity?: number;
  is_active?: boolean;
  notes?: string;
}

export type WarehouseUpdatePayload = Partial<WarehouseCreatePayload>;

export interface WarehouseListParams {
  skip?: number;
  limit?: number;
  active_only?: boolean;
}

export async function listWarehouses(
  params: WarehouseListParams = {},
): Promise<WarehouseListResponse> {
  if (!WAREHOUSE_API_AVAILABLE) {
    return {
      items: [],
      total: 0,
      skip: params.skip ?? 0,
      limit: params.limit ?? 50,
    };
  }
  const response = await http.get<WarehouseListResponse>("/warehouses", {
    params,
  });
  const data = response.data;
  return {
    items: data?.items ?? [],
    total: data?.total ?? 0,
    skip: data?.skip ?? params.skip ?? 0,
    limit: data?.limit ?? params.limit ?? 50,
  };
}

export async function getWarehouse(id: string): Promise<Warehouse> {
  const response = await http.get<Warehouse>(
    `/warehouses/${encodeURIComponent(id)}`,
  );
  return response.data;
}

export async function getWarehouseMetrics(): Promise<WarehouseMetrics> {
  const response = await http.get<WarehouseMetrics>("/warehouses/metrics");
  return response.data;
}

export async function createWarehouse(
  payload: WarehouseCreatePayload,
): Promise<Warehouse> {
  const response = await http.post<Warehouse>("/warehouses", payload);
  return response.data;
}

export async function updateWarehouse(
  id: string,
  payload: WarehouseUpdatePayload,
): Promise<Warehouse> {
  const response = await http.patch<Warehouse>(
    `/warehouses/${encodeURIComponent(id)}`,
    payload,
  );
  return response.data;
}

export async function deactivateWarehouse(id: string): Promise<Warehouse> {
  const response = await http.delete<Warehouse>(
    `/warehouses/${encodeURIComponent(id)}`,
  );
  return response.data;
}

export const warehouseApi = {
  WAREHOUSE_API_AVAILABLE,
  listWarehouses,
  getWarehouse,
  getWarehouseMetrics,
  createWarehouse,
  updateWarehouse,
  deactivateWarehouse,
};
