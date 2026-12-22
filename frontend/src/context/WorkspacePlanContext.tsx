"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";

import { useAuth } from "@/context/AuthContext";
import { useLanguage } from "@/context/LanguageContext";
import { apiClient } from "@/lib/api";
import type { BillingPlanDto, SubscriptionDto } from "@/lib/api/billingApi";
import {
  getWorkspacePlanLabel,
  resolveWorkspacePlan,
  type WorkspacePlanSnapshot,
} from "@/lib/workspacePlan";

interface WorkspacePlanContextValue {
  loading: boolean;
  plans: BillingPlanDto[];
  subscription: SubscriptionDto | null;
  tenantPlan: string | null;
  snapshot: WorkspacePlanSnapshot;
  refetch: () => Promise<void>;
}

const EMPTY_SNAPSHOT: WorkspacePlanSnapshot = {
  planCode: null,
  planName: null,
  source: "none",
};

const WorkspacePlanContext = createContext<WorkspacePlanContextValue | null>(
  null,
);

export function WorkspacePlanProvider({ children }: { children: ReactNode }) {
  const { user } = useAuth();
  const [loading, setLoading] = useState(true);
  const [plans, setPlans] = useState<BillingPlanDto[]>([]);
  const [subscription, setSubscription] = useState<SubscriptionDto | null>(
    null,
  );
  const [tenantPlan, setTenantPlan] = useState<string | null>(null);
  const [snapshot, setSnapshot] =
    useState<WorkspacePlanSnapshot>(EMPTY_SNAPSHOT);

  const load = useCallback(async () => {
    if (!user) {
      setPlans([]);
      setSubscription(null);
      setTenantPlan(null);
      setSnapshot(EMPTY_SNAPSHOT);
      setLoading(false);
      return;
    }

    setLoading(true);
    try {
      const [plansRes, tenantRes, subRes] = await Promise.all([
        apiClient.getPricingPlans().catch(() => [] as BillingPlanDto[]),
        apiClient.getMyTenant().catch(() => null),
        apiClient.getSubscription().catch(() => null),
      ]);

      const planList = Array.isArray(plansRes) ? plansRes : [];
      const tenantPlanValue =
        tenantRes && typeof tenantRes.plan === "string" ? tenantRes.plan : null;
      const sub =
        subRes && typeof subRes === "object" && subRes.plan_id ? subRes : null;

      setPlans(planList);
      setSubscription(sub);
      setTenantPlan(tenantPlanValue);
      setSnapshot(resolveWorkspacePlan(sub, planList, tenantPlanValue));
    } finally {
      setLoading(false);
    }
  }, [user]);

  useEffect(() => {
    void load();
  }, [load]);

  const value = useMemo(
    (): WorkspacePlanContextValue => ({
      loading,
      plans,
      subscription,
      tenantPlan,
      snapshot,
      refetch: load,
    }),
    [loading, plans, subscription, tenantPlan, snapshot, load],
  );

  return (
    <WorkspacePlanContext.Provider value={value}>
      {children}
    </WorkspacePlanContext.Provider>
  );
}

function useWorkspacePlanContext(): WorkspacePlanContextValue {
  const ctx = useContext(WorkspacePlanContext);
  if (!ctx) {
    return {
      loading: false,
      plans: [],
      subscription: null,
      tenantPlan: null,
      snapshot: EMPTY_SNAPSHOT,
      refetch: async () => {},
    };
  }
  return ctx;
}

/** Shared workspace plan — subscription first, then tenant.plan. */
export function useWorkspacePlan() {
  const { t } = useLanguage();
  const { loading, plans, subscription, tenantPlan, snapshot, refetch } =
    useWorkspacePlanContext();

  const planLabel = getWorkspacePlanLabel(snapshot, t);

  return {
    loading,
    plans,
    subscription,
    tenantPlan,
    planCode: snapshot.planCode,
    planName: snapshot.planName,
    source: snapshot.source,
    planLabel,
    refetch,
  };
}
