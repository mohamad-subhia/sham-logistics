import { http } from "@/lib/api/http";

/** Stripe customer portal route — enabled when backend POST /billing/portal is live. */
export const BILLING_PORTAL_AVAILABLE = true;

export type BillingPlanType = "free" | "pro" | "enterprise";
export type BillingCycle = "monthly" | "yearly";

export interface BillingPlanDto {
  id: string;
  name: string;
  plan_type: BillingPlanType;
  price_monthly: number;
  price_yearly: number;
  max_shipments: number;
  max_users: number;
  max_ai_requests: number;
  features: string[];
  is_active: boolean;
}

export interface SubscriptionDto {
  id: string;
  plan_id: string;
  tenant_id: string;
  status: string;
  current_period_start: string;
  current_period_end: string;
  monthly_price: number;
  auto_renew: boolean;
  shipments_used: number;
  ai_requests_used: number;
  stripe_subscription_id?: string | null;
  stripe_customer_id?: string | null;
  created_at?: string;
  updated_at?: string;
}

export interface UsageMetricsDto {
  shipments_used: number;
  shipments_limit: number;
  ai_requests_used: number;
  ai_requests_limit: number;
  usage_percentage: number;
}

export interface CheckoutSessionDto {
  session_id: string;
  url: string;
  expires_at: string;
}

export async function getPricingPlans(): Promise<BillingPlanDto[]> {
  const response = await http.get<BillingPlanDto[]>("/billing/plans");
  return response.data ?? [];
}

export async function getSubscription(): Promise<SubscriptionDto> {
  const response = await http.get<SubscriptionDto>("/billing/subscription");
  return response.data;
}

export async function createCheckout(
  plan_id: string,
  billing_cycle: BillingCycle = "monthly",
): Promise<CheckoutSessionDto> {
  const response = await http.post<CheckoutSessionDto>("/billing/checkout", {
    plan_id,
    billing_cycle,
  });
  return response.data;
}

export async function cancelSubscription(): Promise<Record<string, unknown>> {
  const response = await http.post<Record<string, unknown>>("/billing/cancel");
  return response.data;
}

export async function reactivateSubscription(): Promise<
  Record<string, unknown>
> {
  const response = await http.post<Record<string, unknown>>(
    "/billing/reactivate",
  );
  return response.data;
}

export async function getUsageMetrics(): Promise<UsageMetricsDto> {
  const response = await http.get<UsageMetricsDto>("/billing/usage");
  return response.data;
}

export async function createBillingPortalSession(): Promise<{ url: string }> {
  const response = await http.post<{ url: string }>("/billing/portal");
  return response.data;
}

export const billingApi = {
  BILLING_PORTAL_AVAILABLE,
  getPricingPlans,
  getSubscription,
  createCheckout,
  cancelSubscription,
  reactivateSubscription,
  getUsageMetrics,
  createBillingPortalSession,
};
