import { http } from "@/lib/api/http";

export async function getOrgAiOperationsOverview(): Promise<unknown> {
  const response = await http.get("/analytics/ai-operations/overview");
  return response.data;
}

export async function getOrgAiOperationsMap(limit = 250): Promise<unknown> {
  const response = await http.get("/analytics/ai-operations/map", {
    params: { limit },
  });
  return response.data;
}

export async function getOrgAiOperationsShipment(
  shipmentId: string,
): Promise<unknown> {
  const response = await http.get(
    `/analytics/ai-operations/shipments/${shipmentId}`,
  );
  return response.data;
}

export const operationsApi = {
  getOrgAiOperationsOverview,
  getOrgAiOperationsMap,
  getOrgAiOperationsShipment,
};
