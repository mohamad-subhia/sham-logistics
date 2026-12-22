import type { BillingPlanDto, SubscriptionDto } from "@/lib/api/billingApi";
import { resolvePlanCode, type PlanCode } from "@/lib/pricingDisplay";

export type WorkspacePlanSource = "subscription" | "tenant" | "none";

export interface WorkspacePlanSnapshot {
  planCode: PlanCode | null;
  planName: string | null;
  source: WorkspacePlanSource;
}

export const PLAN_LABEL_KEYS: Record<PlanCode, string> = {
  free: "sidebar.plan.free",
  pro: "sidebar.plan.pro",
  enterprise: "sidebar.plan.enterprise",
};

/**
 * Resolve the workspace's current SaaS plan:
 * 1. Active subscription → matched catalog plan
 * 2. Tenant.plan field
 * 3. Unavailable
 */
export function resolveWorkspacePlan(
  subscription: Pick<SubscriptionDto, "plan_id"> | null | undefined,
  plans: BillingPlanDto[],
  tenantPlan: string | null | undefined,
): WorkspacePlanSnapshot {
  if (subscription?.plan_id && plans.length > 0) {
    const matched = plans.find((p) => p.id === subscription.plan_id);
    if (matched) {
      return {
        planCode: resolvePlanCode(matched.plan_type),
        planName: matched.name,
        source: "subscription",
      };
    }
  }

  if (tenantPlan) {
    const code = resolvePlanCode(tenantPlan);
    const catalog = plans.find((p) => p.plan_type === code);
    return {
      planCode: code,
      planName: catalog?.name ?? null,
      source: "tenant",
    };
  }

  return {
    planCode: null,
    planName: null,
    source: "none",
  };
}

export function getWorkspacePlanLabel(
  snapshot: WorkspacePlanSnapshot,
  t: (key: string) => string,
): string {
  if (!snapshot.planCode) {
    return t("workspace.planUnavailable");
  }
  const key = PLAN_LABEL_KEYS[snapshot.planCode];
  const translated = t(key);
  if (translated !== key) return translated;
  return snapshot.planName ?? snapshot.planCode;
}

export function formatTenantPlanLabel(
  tenantPlan: string | null | undefined,
  t: (key: string) => string,
): string {
  if (!tenantPlan) return t("workspace.planUnavailable");
  const code = resolvePlanCode(tenantPlan);
  const key = PLAN_LABEL_KEYS[code];
  const translated = t(key);
  return translated !== key ? translated : tenantPlan;
}

/** Workspace plan snapshot in sidebar is for tenant operators only — not customers or drivers. */
export function shouldShowWorkspacePlanInSidebar(
  user: Pick<{ role: string }, "role"> | null | undefined,
): boolean {
  if (!user) return false;
  return user.role !== "customer" && user.role !== "driver";
}
