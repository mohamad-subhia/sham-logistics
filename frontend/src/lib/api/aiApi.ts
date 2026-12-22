import { http } from "@/lib/api/http";
import type { AIAnalysisListResult } from "@/types/ai";

export async function listShipmentAiAnalyses(
  shipmentId: string,
  limit = 50,
): Promise<AIAnalysisListResult> {
  const response = await http.get<AIAnalysisListResult>("/ai/analyses", {
    params: { shipment_id: shipmentId, limit },
  });
  const data = response.data;
  return {
    items: Array.isArray(data?.items) ? data.items : [],
    total: typeof data?.total === "number" ? data.total : 0,
  };
}

export const aiApi = {
  listShipmentAiAnalyses,
};
