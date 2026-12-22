import { http } from "@/lib/api/http";

export async function getAnalyticsOverview(): Promise<any> {
  const response = await http.get("/analytics/overview");
  return response.data;
}

export async function getShipmentVolume(period = "7d"): Promise<any> {
  const response = await http.get("/analytics/volume", { params: { period } });
  const d = response.data;
  return Array.isArray(d) ? d : (d?.points ?? []);
}

export async function getDelayAnalytics(): Promise<any> {
  const response = await http.get("/analytics/delays");
  return response.data;
}

export async function getTenantReportsSummary(): Promise<
  Record<string, unknown>
> {
  const response = await http.get("/analytics/reports/summary");
  return response.data;
}

export async function getTenantRevenue(): Promise<Record<string, unknown>> {
  const response = await http.get("/analytics/tenant/revenue");
  return response.data;
}

export async function getAICostSummary(): Promise<Record<string, unknown>> {
  const response = await http.get("/ai/cost-summary");
  return response.data;
}

export async function getAICostTrend(
  periodDays = 30,
  bucket: "day" | "month" = "day",
): Promise<Record<string, unknown>> {
  const response = await http.get("/ai/cost-trend", {
    params: { period_days: periodDays, bucket },
  });
  return response.data;
}

export const analyticsApi = {
  getAnalyticsOverview,
  getShipmentVolume,
  getDelayAnalytics,
  getTenantReportsSummary,
  getTenantRevenue,
  getAICostSummary,
  getAICostTrend,
};
