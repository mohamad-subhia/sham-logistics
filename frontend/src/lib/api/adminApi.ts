/**
 * HTTP client for platform-admin APIs (tenants, billing, alerts, AI overview).
 */

import { http } from "@/lib/api/http";
import type { PlatformAlertsResponse } from "@/types/platformAlerts";

export interface TenantOverview {
  id: string;
  name: string;
  slug: string;
  plan: string;
  is_active: boolean;
  max_shipments: number;
  max_users: number;
  ai_enabled: boolean;
  real_time_tracking: boolean;
  features?: Record<string, unknown>;
  created_at: string;
  user_count: number;
  subscription?: {
    status: string;
    shipments_used: number;
    ai_requests_used: number;
    monthly_price: number;
  } | null;
}

export async function listTenants(): Promise<{
  tenants: TenantOverview[];
  total: number;
}> {
  const response = await http.get("/admin/platform/tenants-overview");
  return response.data;
}

export async function getSystemHealth(): Promise<any> {
  const response = await http.get("/admin/system/health");
  return response.data;
}

export async function getPlatformAnalytics(): Promise<any> {
  const response = await http.get("/admin/platform/analytics");
  return response.data;
}

export async function getPlatformAICostAnalytics(
  tenantId?: string,
): Promise<any> {
  const response = await http.get("/admin/platform/analytics/ai-costs", {
    params: tenantId ? { tenant_id: tenantId } : undefined,
  });
  return response.data;
}

export async function getPlatformAICostTrend(params?: {
  tenantId?: string;
  periodDays?: number;
  bucket?: "day" | "month";
}): Promise<any> {
  const response = await http.get("/admin/platform/analytics/ai-costs/trend", {
    params: {
      tenant_id: params?.tenantId,
      period_days: params?.periodDays ?? 30,
      bucket: params?.bucket ?? "day",
    },
  });
  return response.data;
}

export async function getPlatformAIUsageLive(tenantId?: string): Promise<any> {
  const response = await http.get("/admin/platform/analytics/ai-usage-live", {
    params: tenantId ? { tenant_id: tenantId } : undefined,
  });
  return response.data;
}

export async function resetPlatformAIUsageLive(tenantId: string): Promise<any> {
  const response = await http.post(
    "/admin/platform/analytics/ai-usage-live/reset",
    null,
    {
      params: { tenant_id: tenantId },
    },
  );
  return response.data;
}

export async function getPlatformExternalCostsDaily(): Promise<any> {
  const response = await http.get(
    "/admin/platform/analytics/external-costs/daily",
  );
  return response.data;
}

export async function getPlatformAlerts(
  limit = 20,
): Promise<PlatformAlertsResponse> {
  const response = await http.get<PlatformAlertsResponse>(
    "/admin/platform/alerts",
    {
      params: { limit },
    },
  );
  return response.data;
}

export async function getAiCommandCenterOverview(
  tenantId?: string,
): Promise<any> {
  const response = await http.get(
    "/admin/platform/ai-command-center/overview",
    {
      params: tenantId ? { tenant_id: tenantId } : undefined,
    },
  );
  return response.data;
}

export async function getAiCommandCenterMap(
  tenantId?: string,
  limit = 250,
): Promise<any> {
  const response = await http.get("/admin/platform/ai-command-center/map", {
    params: { limit, ...(tenantId ? { tenant_id: tenantId } : {}) },
  });
  return response.data;
}

export async function getAiCommandCenterShipment(
  shipmentId: string,
): Promise<any> {
  const response = await http.get(
    `/admin/platform/ai-command-center/shipments/${shipmentId}`,
  );
  return response.data;
}

export async function suspendTenant(
  tenantId: string,
  reason?: string,
): Promise<void> {
  await http.patch(`/admin/platform/tenants/${tenantId}/suspend`, {
    reason: reason ?? null,
  });
}

export async function activateTenant(tenantId: string): Promise<void> {
  await http.patch(`/admin/platform/tenants/${tenantId}/activate`);
}

export async function deactivateTenant(
  tenantId: string,
  reason?: string,
): Promise<void> {
  await http.patch(`/admin/platform/tenants/${tenantId}/deactivate`, {
    reason: reason ?? null,
  });
}

export async function resetTenantUsage(tenantId: string): Promise<void> {
  await http.post(`/admin/platform/tenants/${tenantId}/reset-usage`);
}

export async function updateTenantPlan(
  tenantId: string,
  plan: string,
): Promise<void> {
  await http.patch(`/admin/platform/tenants/${tenantId}/plan`, { plan });
}

export async function createOrgAdmin(
  tenantId: string,
  payload: { email: string; full_name: string; password: string },
): Promise<any> {
  const response = await http.post(
    `/admin/platform/tenants/${tenantId}/org-admin`,
    payload,
  );
  return response.data;
}

export async function listBillingPlans(): Promise<any[]> {
  const response = await http.get("/billing/plans");
  return response.data;
}

export const adminApi = {
  listTenants,
  getSystemHealth,
  getPlatformAnalytics,
  getPlatformAICostAnalytics,
  getPlatformAICostTrend,
  getPlatformAIUsageLive,
  resetPlatformAIUsageLive,
  getPlatformExternalCostsDaily,
  getPlatformAlerts,
  getAiCommandCenterOverview,
  getAiCommandCenterMap,
  getAiCommandCenterShipment,
  suspendTenant,
  activateTenant,
  deactivateTenant,
  resetTenantUsage,
  updateTenantPlan,
  createOrgAdmin,
  listBillingPlans,
};
