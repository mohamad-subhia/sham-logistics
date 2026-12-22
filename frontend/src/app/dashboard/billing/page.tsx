"use client";

import { useCallback, useEffect, useState } from "react";
import { useSearchParams } from "next/navigation";
import {
  AlertCircle,
  CheckCircle2,
  CreditCard,
  Crown,
  ExternalLink,
  RefreshCw,
  Receipt,
  Sparkles,
  TrendingUp,
  XCircle,
} from "lucide-react";

import { PermissionDenied } from "@/components/PermissionDenied";
import { DisplayCurrencySelector } from "@/components/pricing/DisplayCurrencySelector";
import { PlanPriceDisplay } from "@/components/pricing/PlanPriceDisplay";
import { ProtectedRoute } from "@/components/ProtectedRoute";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { ConfirmDialog } from "@/components/ui/ConfirmDialog";
import { GradientText } from "@/components/ui/GradientText";
import { PageHeader } from "@/components/ui/PageHeader";
import { SectionCard } from "@/components/ui/SectionCard";
import { StatPill } from "@/components/ui/StatPill";
import { useAuth } from "@/context/AuthContext";
import { apiClient } from "@/lib/api";
import { billingApi } from "@/lib/api/billingApi";
import {
  formatLimitDisplay,
  formatUsageLabel,
  isUnlimitedLimit,
  planIncludesAi,
  planIncludesRealtime,
  subscriptionStatusLabel,
  subscriptionStatusTone,
  usagePercent,
} from "@/lib/billingDisplay";
import {
  canAccessBillingPage,
  canManageBilling,
} from "@/lib/billingPermissions";
import { useLanguage } from "@/context/LanguageContext";
import { useWorkspacePlan } from "@/context/WorkspacePlanContext";
import { getRoleRedirect } from "@/lib/auth";
import { apiErrorFromUnknown, formatDate } from "@/lib/utils";
import { getPlanDisplayLimits, localeForLanguage } from "@/lib/pricingDisplay";
import type {
  BillingPlanDto,
  SubscriptionDto,
  UsageMetricsDto,
} from "@/lib/api/billingApi";

interface TenantSnapshot {
  ai_enabled?: boolean;
  real_time_tracking?: boolean;
}

export default function BillingPage() {
  return (
    <ProtectedRoute allowedRoles={["org_admin", "admin"]} tenantOnly>
      <BillingGate />
    </ProtectedRoute>
  );
}

function BillingGate() {
  const { user } = useAuth();
  const { t } = useLanguage();

  if (!user) {
    return (
      <div className="flex min-h-[40vh] items-center justify-center text-text-muted">
        {t("common.loadingBilling")}
      </div>
    );
  }

  if (!canAccessBillingPage(user)) {
    return <PermissionDenied reason="role" homeHref={getRoleRedirect(user)} />;
  }

  return <BillingContent canManage={canManageBilling(user)} />;
}

function BillingContent({ canManage }: { canManage: boolean }) {
  const { t, language } = useLanguage();
  const searchParams = useSearchParams();
  const locale = localeForLanguage(language);
  const { refetch: refetchWorkspacePlan } = useWorkspacePlan();
  const na = t("billing.usage.notAvailable");
  const unlimited = t("common.unlimited");

  const [plans, setPlans] = useState<BillingPlanDto[]>([]);
  const [subscription, setSubscription] = useState<SubscriptionDto | null>(
    null,
  );
  const [usage, setUsage] = useState<UsageMetricsDto | null>(null);
  const [tenant, setTenant] = useState<TenantSnapshot | null>(null);
  const [usersUsed, setUsersUsed] = useState<number | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [actioning, setActioning] = useState<string | null>(null);
  const [cycle, setCycle] = useState<"monthly" | "yearly">("monthly");
  const [message, setMessage] = useState<string | null>(null);
  const [messageTone, setMessageTone] = useState<"info" | "error">("info");
  const [confirmAction, setConfirmAction] = useState<
    "cancel" | "reactivate" | null
  >(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [p, s, u, tenantData, members] = await Promise.all([
        apiClient.getPricingPlans().catch(() => [] as BillingPlanDto[]),
        apiClient.getSubscription().catch(() => null),
        apiClient.getUsageMetrics().catch(() => null),
        apiClient.getMyTenant().catch(() => null),
        apiClient.listTenantMembers().catch(() => []),
      ]);
      setPlans(Array.isArray(p) ? p : []);
      setSubscription(s);
      setUsage(u);
      setTenant(tenantData);
      setUsersUsed(Array.isArray(members) ? members.length : null);
      void refetchWorkspacePlan();
    } catch (err: unknown) {
      setError(apiErrorFromUnknown(err, t("billing.loadFailed")));
    } finally {
      setLoading(false);
    }
  }, [t, refetchWorkspacePlan]);

  function flash(msg: string, tone: "info" | "error" = "info") {
    setMessage(msg);
    setMessageTone(tone);
  }

  useEffect(() => {
    void load();
  }, [load]);

  useEffect(() => {
    if (searchParams.get("success") === "1") {
      flash(t("billing.checkoutSuccess"));
    } else if (searchParams.get("cancelled") === "1") {
      flash(t("billing.checkoutCancelled"), "error");
    }
  }, [searchParams, t]);

  const activePlan = plans.find((p) => p.id === subscription?.plan_id);
  const usersLimit = activePlan?.max_users ?? null;
  const statusLabel = subscriptionStatusLabel(subscription?.status, t);
  const statusTone = subscriptionStatusTone(subscription?.status);
  const showOverallUsage =
    usage != null &&
    !isUnlimitedLimit(usage.shipments_limit) &&
    usage.usage_percentage >= 0;

  async function handleUpgrade(plan: BillingPlanDto) {
    if (!canManage || plan.plan_type === "free") return;
    setActioning(plan.id);
    setMessage(null);
    try {
      const session = await apiClient.createCheckout(plan.id, cycle);
      if (session?.url) {
        window.location.href = session.url;
        return;
      }
      flash(t("billing.checkoutFailed"), "error");
    } catch (err: unknown) {
      flash(apiErrorFromUnknown(err, t("billing.checkoutFailed")), "error");
    } finally {
      setActioning(null);
    }
  }

  async function handlePortal() {
    if (!canManage) return;
    setActioning("portal");
    setMessage(null);
    try {
      const session = await billingApi.createBillingPortalSession();
      const url = session?.url?.trim();
      if (url) {
        window.location.href = url;
        return;
      }
      flash(t("billing.portalFailed"), "error");
    } catch (err: unknown) {
      flash(apiErrorFromUnknown(err, t("billing.portalFailed")), "error");
    } finally {
      setActioning(null);
    }
  }

  async function handleCancel() {
    if (!canManage) return;
    setActioning("cancel");
    setMessage(null);
    try {
      await apiClient.cancelSubscription();
      await load();
      flash(t("billing.willCancel"));
      setConfirmAction(null);
    } catch (err: unknown) {
      flash(apiErrorFromUnknown(err, t("billing.cancelFailed")), "error");
    } finally {
      setActioning(null);
    }
  }

  async function handleReactivate() {
    if (!canManage) return;
    setActioning("reactivate");
    setMessage(null);
    try {
      await apiClient.reactivateSubscription();
      await load();
      flash(t("billing.reactivated"));
      setConfirmAction(null);
    } catch (err: unknown) {
      flash(apiErrorFromUnknown(err, t("billing.reactivateFailed")), "error");
    } finally {
      setActioning(null);
    }
  }

  if (loading) {
    return (
      <div className="flex items-center justify-center min-h-[60vh] text-text-muted">
        {t("common.loadingBilling")}
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-[1400px] space-y-6">
      <PageHeader
        eyebrow={t("billing.eyebrow")}
        eyebrowIcon={Receipt}
        title={
          <>
            {t("billing.title.1")}{" "}
            <GradientText>{t("billing.title.highlight")}</GradientText>
          </>
        }
        description={t("billing.desc")}
        actions={
          canManage ? (
            <div className="flex flex-wrap gap-2">
              <Button
                variant="outline"
                size="md"
                onClick={() => void load()}
                disabled={loading}
                isLoading={loading}
              >
                <RefreshCw size={16} />
                {t("billing.retry")}
              </Button>
              <Button
                variant="secondary"
                size="md"
                disabled={actioning === "portal"}
                isLoading={actioning === "portal"}
                onClick={() => void handlePortal()}
                title={t("billing.manageBilling")}
              >
                <ExternalLink size={16} />
                {t("billing.manageBilling")}
              </Button>
            </div>
          ) : undefined
        }
        meta={
          <>
            {activePlan && (
              <StatPill
                icon={Crown}
                label={t("billing.pill.plan")}
                value={activePlan.name}
                tone="accent"
              />
            )}
            {subscription && (
              <StatPill
                label={t("billing.pill.status")}
                value={statusLabel}
                tone={statusTone}
              />
            )}
            {showOverallUsage && usage && (
              <StatPill
                icon={TrendingUp}
                label={t("billing.pill.usage")}
                value={`${usage.usage_percentage.toFixed(0)}%`}
                tone={usage.usage_percentage > 80 ? "warning" : "info"}
              />
            )}
          </>
        }
      />

      {error && (
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-status-danger/30 bg-status-danger/10 px-4 py-3 text-sm text-status-danger">
          <div className="flex items-center gap-2">
            <AlertCircle size={18} />
            {error}
          </div>
          <Button variant="outline" size="sm" onClick={() => void load()}>
            {t("billing.retry")}
          </Button>
        </div>
      )}

      {message && (
        <div
          className={`flex items-center gap-3 rounded-xl border px-4 py-3 text-sm ${
            messageTone === "error"
              ? "border-status-danger/30 bg-status-danger/10 text-status-danger"
              : "border-accent/30 bg-accent/10 text-accent"
          }`}
        >
          {messageTone === "error" ? (
            <AlertCircle size={18} />
          ) : (
            <Sparkles size={18} />
          )}
          {message}
        </div>
      )}

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <SectionCard
          className="lg:col-span-2"
          title={t("billing.current")}
          description={
            activePlan
              ? activePlan.name
              : subscription
                ? t("billing.currentFallback")
                : t("billing.emptySubscription")
          }
          icon={Crown}
          tone="accent"
          actions={
            subscription ? (
              <Badge
                variant={
                  statusTone === "success"
                    ? "success"
                    : statusTone === "danger"
                      ? "danger"
                      : "warning"
                }
              >
                {statusLabel}
              </Badge>
            ) : null
          }
        >
          <div className="flex flex-col gap-4">
            {activePlan && (
              <div className="border-b border-border-light/70 pb-4">
                <PlanPriceDisplay
                  planCode={activePlan.plan_type}
                  cycle={cycle}
                  size="default"
                />
                <p className="mt-1.5 text-xs leading-relaxed text-text-muted">
                  {t("billing.usdChargeNote")}
                </p>
              </div>
            )}
            {subscription ? (
              <>
                <div className="grid grid-cols-1 gap-4 text-sm sm:grid-cols-2 lg:grid-cols-4">
                  <Stat
                    label={t("billing.periodStart")}
                    value={formatDate(
                      subscription.current_period_start,
                      "short",
                      language,
                    )}
                  />
                  <Stat
                    label={t("billing.renewalDate")}
                    value={formatDate(
                      subscription.current_period_end,
                      "short",
                      language,
                    )}
                  />
                  <Stat
                    label={t("billing.autoRenew")}
                    value={
                      subscription.auto_renew
                        ? t("common.enabled")
                        : t("common.disabled")
                    }
                  />
                  <Stat
                    label={t("billing.cycle.label")}
                    value={t("billing.cycle.monthly")}
                  />
                </div>

                {activePlan && (
                  <div className="rounded-lg border border-border-light bg-bg-secondary/40 p-4">
                    <div className="mb-2 text-xs font-semibold uppercase tracking-wider text-text-muted">
                      {t("billing.planFeatures")}
                    </div>
                    <div className="grid grid-cols-1 gap-2 sm:grid-cols-2 text-sm">
                      <FeatureFlag
                        label={t("billing.aiEnabled")}
                        enabled={
                          getPlanDisplayLimits(activePlan.plan_type)
                            .ai_enabled ||
                          Boolean(tenant?.ai_enabled) ||
                          planIncludesAi(activePlan.features)
                        }
                        t={t}
                      />
                      <FeatureFlag
                        label={t("billing.rtEnabled")}
                        enabled={
                          getPlanDisplayLimits(activePlan.plan_type)
                            .rt_enabled ||
                          Boolean(tenant?.real_time_tracking) ||
                          planIncludesRealtime(activePlan.features)
                        }
                        t={t}
                      />
                    </div>
                  </div>
                )}

                {canManage && (
                  <div className="mt-auto flex flex-wrap gap-2 border-t border-border-light pt-4">
                    {subscription.status === "active" && (
                      <Button
                        variant="secondary"
                        size="sm"
                        onClick={() => setConfirmAction("cancel")}
                        disabled={actioning === "cancel"}
                        isLoading={actioning === "cancel"}
                      >
                        <XCircle size={14} />
                        {t("billing.cancel")}
                      </Button>
                    )}
                    {(subscription.status === "cancelled" ||
                      subscription.status === "canceled") && (
                      <Button
                        size="sm"
                        onClick={() => setConfirmAction("reactivate")}
                        disabled={actioning === "reactivate"}
                        isLoading={actioning === "reactivate"}
                      >
                        <CheckCircle2 size={14} />
                        {t("billing.reactivate")}
                      </Button>
                    )}
                  </div>
                )}
              </>
            ) : (
              <p className="text-sm text-text-muted">
                {t("billing.emptySubscription")}
              </p>
            )}
          </div>
        </SectionCard>

        <SectionCard
          title={t("billing.usage.title")}
          description={t("billing.usage.desc")}
          icon={TrendingUp}
          tone="info"
        >
          {usage || usersUsed != null ? (
            <div className="space-y-4">
              {usersUsed != null && (
                <UsageBar
                  label={t("billing.usage.users")}
                  used={usersUsed}
                  limit={usersLimit}
                  locale={locale}
                  unlimitedLabel={unlimited}
                  notAvailableLabel={na}
                />
              )}
              {usage && (
                <>
                  <UsageBar
                    label={t("billing.usage.shipments")}
                    used={usage.shipments_used}
                    limit={usage.shipments_limit}
                    locale={locale}
                    unlimitedLabel={unlimited}
                    notAvailableLabel={na}
                  />
                  <UsageBar
                    label={t("billing.usage.ai")}
                    used={usage.ai_requests_used}
                    limit={usage.ai_requests_limit}
                    locale={locale}
                    unlimitedLabel={unlimited}
                    notAvailableLabel={na}
                  />
                </>
              )}
              {showOverallUsage && usage && (
                <div className="rounded-lg border border-border-light bg-bg-secondary/40 px-3 py-2 text-xs text-text-muted">
                  {t("billing.usage.overall")}{" "}
                  <span className="font-semibold text-text-primary">
                    {usage.usage_percentage.toFixed(1)}%
                  </span>
                </div>
              )}
            </div>
          ) : (
            <p className="text-sm text-text-muted">{t("billing.usage.none")}</p>
          )}
        </SectionCard>
      </div>

      <div>
        <div className="mb-4 flex flex-col gap-4 sm:flex-row sm:flex-wrap sm:items-end sm:justify-between">
          <div className="min-w-0">
            <h2 className="text-xl font-bold">{t("billing.plans.title")}</h2>
            <p className="mt-0.5 text-sm text-text-muted">
              {t("billing.plans.desc")}
            </p>
            <p className="mt-1 text-xs text-text-muted">
              {t("billing.usdChargeNote")}
            </p>
          </div>
          <div className="flex w-full flex-col gap-2 sm:w-auto sm:flex-row sm:flex-wrap sm:items-center sm:gap-3">
            <DisplayCurrencySelector />
            {canManage && plans.length > 0 && (
              <div className="flex items-center gap-1 rounded-xl border border-border-light bg-bg-secondary p-1">
                {(["monthly", "yearly"] as const).map((c) => (
                  <button
                    key={c}
                    type="button"
                    onClick={() => setCycle(c)}
                    className={`h-9 rounded-lg px-4 text-xs font-semibold transition-all ${
                      cycle === c
                        ? "bg-accent text-white shadow-soft dark:text-bg-primary"
                        : "text-text-muted hover:text-text-primary"
                    }`}
                  >
                    {c === "monthly"
                      ? t("billing.cycle.monthly")
                      : t("billing.cycle.yearly")}
                  </button>
                ))}
              </div>
            )}
          </div>
        </div>

        {plans.length === 0 ? (
          <div className="rounded-xl border border-border-light bg-bg-secondary/40 px-4 py-6 text-sm text-text-secondary">
            {t("billing.plans.unavailable")}
          </div>
        ) : (
          <div className="grid grid-cols-1 gap-5 md:grid-cols-3">
            {plans.map((plan) => (
              <PlanCard
                key={plan.id}
                plan={plan}
                cycle={cycle}
                isCurrent={plan.id === subscription?.plan_id}
                canManage={canManage}
                actioning={actioning === plan.id}
                locale={locale}
                unlimitedLabel={unlimited}
                naLabel={na}
                t={t}
                onUpgrade={() => void handleUpgrade(plan)}
              />
            ))}
          </div>
        )}
      </div>

      <ConfirmDialog
        open={confirmAction === "cancel"}
        title={t("confirm.cancelSubscription.title")}
        description={t("confirm.cancelSubscription.body")}
        confirmLabel={t("billing.cancel")}
        loading={actioning === "cancel"}
        onCancel={() => {
          if (actioning === "cancel") return;
          setConfirmAction(null);
        }}
        onConfirm={() => void handleCancel()}
      />
      <ConfirmDialog
        open={confirmAction === "reactivate"}
        title={t("confirm.reactivateSubscription.title")}
        description={t("confirm.reactivateSubscription.body")}
        confirmVariant="primary"
        confirmLabel={t("billing.reactivate")}
        loading={actioning === "reactivate"}
        onCancel={() => {
          if (actioning === "reactivate") return;
          setConfirmAction(null);
        }}
        onConfirm={() => void handleReactivate()}
      />
    </div>
  );
}

function PlanCard({
  plan,
  cycle,
  isCurrent,
  canManage,
  actioning,
  locale,
  unlimitedLabel,
  naLabel,
  t,
  onUpgrade,
}: {
  plan: BillingPlanDto;
  cycle: "monthly" | "yearly";
  isCurrent: boolean;
  canManage: boolean;
  actioning: boolean;
  locale: string;
  unlimitedLabel: string;
  naLabel: string;
  t: (key: string) => string;
  onUpgrade: () => void;
}) {
  const isHighlight = plan.plan_type === "pro";
  const displayLimits = getPlanDisplayLimits(plan.plan_type);
  const checkoutDisabled = !canManage || isCurrent || plan.plan_type === "free";

  return (
    <div
      className={`relative flex h-full flex-col overflow-hidden rounded-2xl border bg-bg-card/90 p-6 shadow-soft backdrop-blur-sm transition-all hover:-translate-y-0.5 hover:shadow-elevated ${
        isCurrent
          ? "border-accent/60 ring-2 ring-accent/30"
          : isHighlight
            ? "border-accent/40"
            : "border-border-light"
      }`}
    >
      {isHighlight && !isCurrent && (
        <div className="absolute top-4 rounded-full border border-accent/40 bg-accent/10 px-2.5 py-0.5 text-[10px] font-semibold tracking-wider text-accent ltr:left-4 rtl:right-4">
          {t("pricing.popular")}
        </div>
      )}

      <div className="relative flex flex-1 flex-col space-y-4">
        <div className="flex items-center justify-between">
          <h3 className="text-lg font-bold">{plan.name}</h3>
          {isCurrent && <Badge variant="info">{t("billing.currentTag")}</Badge>}
        </div>

        <PlanPriceDisplay planCode={plan.plan_type} cycle={cycle} size="lg" />

        <ul className="flex-1 space-y-2 text-sm">
          <LimitRow
            label={t("billing.shipmentsPerMonth")}
            value={displayLimits.max_shipments}
            locale={locale}
            unlimitedLabel={unlimitedLabel}
            naLabel={naLabel}
          />
          <LimitRow
            label={t("billing.seats")}
            value={displayLimits.max_users}
            locale={locale}
            unlimitedLabel={unlimitedLabel}
            naLabel={naLabel}
          />
          <LimitRow
            label={t("billing.aiLimit")}
            value={displayLimits.max_ai_requests}
            locale={locale}
            unlimitedLabel={unlimitedLabel}
            naLabel={naLabel}
          />
          <li>
            <FeatureFlag
              label={t("billing.aiEnabled")}
              enabled={displayLimits.ai_enabled}
              t={t}
              compact
            />
          </li>
          <li>
            <FeatureFlag
              label={t("billing.rtEnabled")}
              enabled={displayLimits.rt_enabled}
              t={t}
              compact
            />
          </li>
        </ul>

        <Button
          className="mt-auto w-full h-10"
          variant={isCurrent ? "secondary" : isHighlight ? "accent" : "primary"}
          disabled={checkoutDisabled}
          isLoading={actioning}
          onClick={onUpgrade}
          title={
            !canManage
              ? undefined
              : checkoutDisabled
                ? undefined
                : t("billing.changePlan")
          }
        >
          {isCurrent ? (
            t("billing.currentPlanLabel")
          ) : plan.plan_type === "free" ? (
            t("billing.freeTier")
          ) : !canManage ? (
            t("billing.currentPlanLabel")
          ) : (
            <>
              <CreditCard size={14} />
              {t("billing.upgradeTo")} {plan.name}
            </>
          )}
        </Button>
      </div>
    </div>
  );
}

function Stat({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-lg border border-border-light bg-bg-secondary/40 px-3 py-2.5">
      <div className="text-[10px] font-medium uppercase tracking-wider text-text-muted">
        {label}
      </div>
      <div className="mt-0.5 text-sm font-semibold text-text-primary">
        {value}
      </div>
    </div>
  );
}

function FeatureFlag({
  label,
  enabled,
  t,
  compact = false,
}: {
  label: string;
  enabled: boolean;
  t: (key: string) => string;
  compact?: boolean;
}) {
  return (
    <div
      className={
        compact
          ? "flex items-center justify-between text-text-secondary"
          : "flex items-center justify-between rounded-md border border-border-light/80 bg-bg-card/50 px-3 py-2"
      }
    >
      <span className={compact ? "" : "text-sm text-text-secondary"}>
        {label}
      </span>
      <span
        className={`text-xs font-semibold ${
          enabled ? "text-status-success" : "text-text-muted"
        }`}
      >
        {enabled ? t("common.enabled") : t("common.disabled")}
      </span>
    </div>
  );
}

function LimitRow({
  label,
  value,
  locale,
  unlimitedLabel,
  naLabel,
}: {
  label: string;
  value: number;
  locale: string;
  unlimitedLabel: string;
  naLabel: string;
}) {
  return (
    <li className="flex justify-between text-text-secondary">
      <span>{label}</span>
      <span className="font-medium text-text-primary">
        {formatLimitDisplay(value, unlimitedLabel, locale, naLabel)}
      </span>
    </li>
  );
}

function UsageBar({
  label,
  used,
  limit,
  locale,
  unlimitedLabel,
  notAvailableLabel,
}: {
  label: string;
  used: number;
  limit: number | null | undefined;
  locale: string;
  unlimitedLabel: string;
  notAvailableLabel: string;
}) {
  const unlimited = isUnlimitedLimit(limit);
  const pct = usagePercent(used, limit);
  const tone =
    pct == null
      ? "bg-accent/40"
      : pct < 60
        ? "bg-status-success"
        : pct < 85
          ? "bg-status-warning"
          : "bg-status-danger";

  return (
    <div className="space-y-1">
      <div className="flex items-center justify-between text-xs text-text-muted">
        <span>{label}</span>
        <span className="font-medium text-text-primary">
          {formatUsageLabel(
            used,
            limit,
            locale,
            unlimitedLabel,
            notAvailableLabel,
          )}
        </span>
      </div>
      <div className="h-2 overflow-hidden rounded-full bg-bg-secondary">
        <div
          className={`${tone} h-full transition-all duration-500`}
          style={{
            width: unlimited || pct == null ? "4%" : `${pct}%`,
          }}
        />
      </div>
    </div>
  );
}
