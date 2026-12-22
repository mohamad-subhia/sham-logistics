"use client";

/**
 * Super-admin billing console — plan catalog, tenant subscriptions, usage reset.
 */

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { Receipt, RefreshCw } from "lucide-react";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { FormAlert } from "@/components/ui/FormAlert";
import { PageHeader } from "@/components/ui/PageHeader";
import { SectionCard } from "@/components/ui/SectionCard";
import { useLanguage } from "@/context/LanguageContext";
import { adminApi, type TenantOverview } from "@/lib/api/adminApi";
import { apiErrorFromUnknown } from "@/lib/utils";

interface BillingPlan {
  id: string;
  name: string;
  plan_type: string;
  price_monthly: number;
  price_yearly: number;
  max_shipments: number;
  max_users: number;
  is_active: boolean;
}

/**
 * Assignable tenant plan slugs.
 */
const PLAN_OPTIONS = ["free", "pro", "enterprise"] as const;

/**
 * Display shipment/user caps; negative or huge values mean unlimited.
 */
function formatLimit(value: number, unlimitedLabel: string): string {
  return value < 0 || value >= 999_999 ? unlimitedLabel : String(value);
}

export default function AdminBillingPage() {
  const { t, language } = useLanguage();
  const [plans, setPlans] = useState<BillingPlan[]>([]);
  const [tenants, setTenants] = useState<TenantOverview[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);

  // Fetch billing plans and tenant list in parallel.
  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [p, tn] = await Promise.all([
        adminApi.listBillingPlans(),
        adminApi.listTenants(),
      ]);
      setPlans(p);
      setTenants(tn.tenants);
    } catch (err) {
      setError(apiErrorFromUnknown(err, t("adminNav.billingFailed")));
    } finally {
      setLoading(false);
    }
  }, [t]);

  useEffect(() => {
    void load();
  }, [load]);

  // PATCH tenant plan then refresh table state.
  async function changePlan(tenantId: string, plan: string) {
    setBusyId(tenantId);
    setError(null);
    try {
      await adminApi.updateTenantPlan(tenantId, plan);
      await load();
    } catch (err) {
      setError(apiErrorFromUnknown(err, t("admin.actions.failed")));
    } finally {
      setBusyId(null);
    }
  }

  // Reset monthly shipment counter for a tenant (support/billing ops).
  async function resetUsage(tenantId: string) {
    setBusyId(tenantId);
    setError(null);
    try {
      await adminApi.resetTenantUsage(tenantId);
      await load();
    } catch (err) {
      setError(apiErrorFromUnknown(err, t("admin.actions.failed")));
    } finally {
      setBusyId(null);
    }
  }

  const tenantsByPlan = (planType: string) =>
    tenants.filter((tn) => tn.plan === planType).length;

  return (
    <div className="mx-auto max-w-[1200px] space-y-6">
      <PageHeader
        eyebrow={t("adminNav.billing")}
        eyebrowIcon={Receipt}
        title={t("adminNav.billingTitle")}
        description={t("adminNav.billingDesc")}
        actions={
          <Button
            variant="outline"
            size="md"
            onClick={() => void load()}
            disabled={loading}
          >
            <RefreshCw size={16} /> {t("admin.retry")}
          </Button>
        }
      />

      {error ? <FormAlert tone="error">{error}</FormAlert> : null}

      {/* Plan cards with pricing, limits, and subscriber count per tier. */}
      <SectionCard title={t("adminNav.billingPlans")} icon={Receipt}>
        {loading ? (
          <p className="text-text-muted">{t("common.loading")}</p>
        ) : (
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {plans.map((plan) => (
              <div
                key={plan.id}
                className="rounded-xl border border-border-light bg-bg-secondary/40 p-4"
              >
                <div className="mb-2 flex items-center justify-between gap-2">
                  <span className="font-semibold">{plan.name}</span>
                  <Badge variant={plan.is_active ? "success" : "default"}>
                    {plan.plan_type}
                  </Badge>
                </div>
                <p className="text-sm text-text-secondary">
                  ${plan.price_monthly.toFixed(2)} / {t("admin.billing.month")}
                </p>
                <p className="mt-1 text-xs text-text-muted">
                  {formatLimit(
                    plan.max_shipments,
                    t("admin.limit.unlimitedShipments"),
                  )}{" "}
                  {t("admin.limit.shipments")} ·{" "}
                  {formatLimit(plan.max_users, t("admin.limit.unlimitedUsers"))}{" "}
                  {t("admin.limit.users")}
                </p>
                <p className="mt-3 text-xs font-medium text-accent">
                  {tenantsByPlan(plan.plan_type)}{" "}
                  {t("admin.billing.subscriberCount")}
                </p>
              </div>
            ))}
          </div>
        )}
      </SectionCard>

      {/* Per-tenant plan selector, subscription status, usage, and reset action. */}
      <SectionCard
        title={t("admin.billing.subscribers")}
        description={t("admin.billing.subscribersDesc")}
      >
        <p className="mb-4 text-xs text-text-muted">
          {t("admin.billing.manageHint")}{" "}
          <Link href="/admin" className="text-accent hover:underline">
            {t("adminNav.controlCenter")}
          </Link>
        </p>
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-border-light text-[10px] uppercase tracking-wider text-text-muted">
                <th className="px-3 py-2 text-start">{t("admin.col.name")}</th>
                <th className="px-3 py-2 text-start">{t("admin.col.plan")}</th>
                <th className="px-3 py-2 text-start">
                  {t("admin.col.subscription")}
                </th>
                <th className="px-3 py-2 text-start">
                  {t("admin.billing.usage")}
                </th>
                <th className="px-3 py-2 text-start">
                  {t("admin.col.status")}
                </th>
                <th className="px-3 py-2 text-end">{t("admin.col.actions")}</th>
              </tr>
            </thead>
            <tbody>
              {tenants.map((tn) => (
                <tr key={tn.id} className="border-b border-border-light/50">
                  <td className="px-3 py-2 font-medium">{tn.name}</td>
                  <td className="px-3 py-2">
                    <select
                      className="rounded-lg border border-border bg-surface px-2 py-1 text-xs capitalize"
                      value={tn.plan}
                      disabled={busyId === tn.id}
                      onChange={(e) => void changePlan(tn.id, e.target.value)}
                    >
                      {PLAN_OPTIONS.map((p) => (
                        <option key={p} value={p}>
                          {p}
                        </option>
                      ))}
                    </select>
                  </td>
                  <td className="px-3 py-2 capitalize">
                    {tn.subscription?.status ?? "—"}
                  </td>
                  <td className="px-3 py-2 text-xs text-text-muted">
                    {tn.subscription
                      ? `${tn.subscription.shipments_used} / ${formatLimit(tn.max_shipments, "∞")} ${t("admin.limit.shipments")}`
                      : "—"}
                  </td>
                  <td className="px-3 py-2">
                    {tn.is_active ? (
                      <Badge variant="success">{t("common.active")}</Badge>
                    ) : (
                      <Badge variant="danger">{t("common.suspended")}</Badge>
                    )}
                  </td>
                  <td className="px-3 py-2 text-end">
                    <Button
                      size="sm"
                      variant="outline"
                      disabled={busyId === tn.id}
                      onClick={() => void resetUsage(tn.id)}
                    >
                      {t("admin.actions.resetUsage")}
                    </Button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </SectionCard>
    </div>
  );
}
