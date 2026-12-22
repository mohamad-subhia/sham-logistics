"use client";

import Link from "next/link";
import { useMemo } from "react";
import { motion } from "framer-motion";
import {
  AlertTriangle,
  Brain,
  Building2,
  CheckCircle2,
  ChevronRight,
  Clock,
  Gauge,
  MapPin,
  Package,
  Plus,
  RefreshCw,
  TrendingUp,
  Truck,
  Warehouse,
  Zap,
} from "lucide-react";
import { KpiCard } from "@/components/dashboard/KpiCard";
import { PlanPriceDisplay } from "@/components/pricing/PlanPriceDisplay";
import { ShipmentsTable } from "@/components/dashboard/ShipmentsTable";
import { ShipmentVolumeChart } from "@/components/dashboard/ShipmentVolumeChart";
import { Button } from "@/components/ui/Button";
import { GradientText } from "@/components/ui/GradientText";
import { PageHeader } from "@/components/ui/PageHeader";
import { SectionCard } from "@/components/ui/SectionCard";
import { StatPill } from "@/components/ui/StatPill";
import { useWorkspaceDashboardData } from "@/hooks/useWorkspaceDashboardData";
import {
  getTenantDashboardAudience,
  type TenantDashboardAudience,
  userHasAllowedRole,
} from "@/lib/roleAccess";
import { canAccessWarehousesPage } from "@/lib/warehousePermissions";
import { formatUsageLabel } from "@/lib/billingDisplay";
import { buildDashboardKpis, formatKpiPercent } from "@/lib/dashboardMetrics";
import { useAuth } from "@/context/AuthContext";
import { useLanguage } from "@/context/LanguageContext";
import { useWorkspacePlan } from "@/context/WorkspacePlanContext";
import type { Shipment, ShipmentStatus, User } from "@/types/index";

function isTerminalStatus(status: ShipmentStatus): boolean {
  return status === "delivered" || status === "cancelled";
}

function isDueToday(iso: string): boolean {
  const d = new Date(iso);
  if (isNaN(d.getTime())) return false;
  const now = new Date();
  return d.toDateString() === now.toDateString();
}

function audienceDescriptionKey(audience: TenantDashboardAudience): string {
  switch (audience) {
    case "org_admin":
      return "dashboard.audience.orgAdmin.desc";
    case "logistics":
      return "dashboard.audience.logistics.desc";
    case "warehouse":
      return "dashboard.audience.warehouse.desc";
    default:
      return "dashboard.audience.customerOrg.desc";
  }
}

function QuickActions({
  user,
  audience,
  language,
}: {
  user: User;
  audience: TenantDashboardAudience;
  language: string;
}) {
  const { t } = useLanguage();
  const chev = language === "ar" ? "rotate-180" : "";
  const canBill = userHasAllowedRole(user.role, ["org_admin", "admin"]);
  const canCreateOps = userHasAllowedRole(user.role, [
    "org_admin",
    "admin",
    "super_admin",
    "platform_admin",
    "logistics_manager",
    "manufacturer",
  ]);
  const canViewWarehouses = canAccessWarehousesPage(user);

  if (audience === "tenant_customer") {
    return (
      <div className="flex flex-wrap gap-2 [&_a]:w-full sm:[&_a]:w-auto">
        <Link href="/dashboard/shipments">
          <Button variant="outline" size="md" className="w-full sm:w-auto">
            {t("dashboard.customerOrg.viewShipments")}
            <ChevronRight size={16} className={chev} />
          </Button>
        </Link>
      </div>
    );
  }

  if (audience === "warehouse") {
    return (
      <div className="flex flex-wrap gap-2 [&_a]:w-full sm:[&_a]:w-auto">
        <Link href="/dashboard/warehouses">
          <Button variant="primary" size="md">
            <Warehouse size={16} /> {t("dashboard.warehouse.openStorage")}
          </Button>
        </Link>
        <Link href="/dashboard/shipments">
          <Button variant="outline" size="md">
            <Package size={16} /> {t("dashboard.ops.shipments")}
          </Button>
        </Link>
      </div>
    );
  }

  return (
    <div className="flex flex-wrap gap-2 [&_a]:w-full sm:[&_a]:w-auto">
      {canCreateOps && (
        <Link href="/dashboard/shipments">
          <Button variant="primary" size="md">
            <Plus size={16} /> {t("dashboard.newShipment")}
          </Button>
        </Link>
      )}
      <Link href="/dashboard/shipments">
        <Button variant="outline" size="md">
          {t("common.viewAll")}
          <ChevronRight size={16} className={chev} />
        </Button>
      </Link>
      {audience === "org_admin" && canBill && (
        <Link href="/dashboard/billing">
          <Button variant="outline" size="md">
            {t("sidebar.billing")}
          </Button>
        </Link>
      )}
      {audience === "org_admin" && (
        <Link href="/dashboard/settings">
          <Button variant="ghost" size="md">
            {t("sidebar.settings")}
          </Button>
        </Link>
      )}
      {audience === "logistics" && (
        <Link href="/dashboard/shipments">
          <Button variant="ghost" size="md">
            <MapPin size={16} /> {t("dashboard.ops.tracking")}
          </Button>
        </Link>
      )}
      {canViewWarehouses && (
        <Link href="/dashboard/warehouses">
          <Button variant="ghost" size="md">
            <Warehouse size={16} /> {t("dashboard.warehouse.openStorage")}
          </Button>
        </Link>
      )}
    </div>
  );
}

export function TenantDashboardHome() {
  const { user } = useAuth();
  const { t, language } = useLanguage();
  const locale = language === "en" ? "en-US" : "ar-SY";
  const audience = user ? getTenantDashboardAudience(user) : "logistics";

  const {
    overview,
    shipments,
    volume,
    tenant,
    subscription,
    usage,
    membersCount,
    loading,
    error,
    partialFailure,
    refetch,
  } = useWorkspaceDashboardData(audience, locale, t);
  const { planCode, planLabel } = useWorkspacePlan();

  const kpis = useMemo(
    () => buildDashboardKpis(overview, shipments),
    [overview, shipments],
  );

  const ops = useMemo(() => {
    const active = shipments.filter((s) => !isTerminalStatus(s.status));
    const unassigned = active.filter((s) => !s.driver_id).length;
    const delayed = shipments.filter((s) => s.status === "delayed").length;
    const dueToday = shipments.filter(
      (s) => s.estimated_delivery && isDueToday(s.estimated_delivery),
    ).length;
    return { unassigned, delayed, dueToday, active: active.length };
  }, [shipments]);

  const firstName =
    user?.full_name?.split(" ")[0] || t("dashboard.welcomeGuest");
  const riskTone =
    kpis.avgRisk > 60 ? "warning" : kpis.avgRisk > 30 ? "info" : "success";
  const insight =
    kpis.avgRisk > 60
      ? t("dashboard.insight.high")
      : kpis.delivered > 0
        ? t("dashboard.insight.healthy")
        : t("dashboard.insight.empty");

  const showVolumeChart = audience !== "tenant_customer";
  const showAiPills = audience !== "tenant_customer" && !kpis.fromList;

  if (!user) return null;

  return (
    <div className="mx-auto max-w-[1400px] space-y-6">
      <PageHeader
        eyebrow={t("dashboard.eyebrow")}
        eyebrowIcon={Gauge}
        title={
          <>
            {t("dashboard.welcome")} <GradientText>{firstName}</GradientText>
          </>
        }
        description={t(audienceDescriptionKey(audience))}
        meta={
          audience === "tenant_customer" ? (
            <>
              <StatPill
                icon={Package}
                label={t("dashboard.customerOrg.myShipments")}
                value={shipments.length.toLocaleString(locale)}
                tone="accent"
              />
              <StatPill
                icon={Truck}
                label={t("dashboard.pill.inTransit")}
                value={kpis.inTransit.toLocaleString(locale)}
                tone="info"
              />
              <StatPill
                icon={AlertTriangle}
                label={t("dashboard.ops.delayed")}
                value={ops.delayed.toString()}
                tone="warning"
              />
            </>
          ) : (
            <>
              <StatPill
                icon={Truck}
                label={t("dashboard.pill.inTransit")}
                value={kpis.inTransit.toLocaleString(locale)}
                tone="info"
              />
              {showAiPills && (
                <>
                  <StatPill
                    icon={CheckCircle2}
                    label={t("dashboard.pill.onTime")}
                    value={formatKpiPercent(kpis.onTimeRate)}
                    tone="success"
                  />
                  <StatPill
                    icon={Brain}
                    label={t("dashboard.pill.aiRisk")}
                    value={formatKpiPercent(kpis.avgRisk)}
                    tone={riskTone}
                  />
                </>
              )}
            </>
          )
        }
        actions={
          <div className="flex w-full flex-col gap-2 sm:flex-row sm:flex-wrap sm:items-stretch sm:justify-end">
            <Button
              variant="outline"
              size="md"
              className="w-full sm:w-auto"
              onClick={() => void refetch()}
              disabled={loading}
              isLoading={loading}
            >
              <RefreshCw size={16} /> {t("dashboard.retry")}
            </Button>
            <QuickActions user={user} audience={audience} language={language} />
          </div>
        }
      />

      {partialFailure && audience !== "tenant_customer" && (
        <div className="rounded-xl border border-border-light bg-bg-secondary/50 px-4 py-3 text-sm text-text-secondary">
          {t("dashboard.partialData")}
        </div>
      )}

      {partialFailure && audience === "tenant_customer" && (
        <div className="rounded-xl border border-border-light bg-bg-secondary/50 px-4 py-3 text-sm text-text-secondary">
          {t("dashboard.partialDataCustomer")}
        </div>
      )}

      {error && (
        <div className="rounded-xl border border-status-warning/30 bg-status-warning/10 px-4 py-3 text-sm text-status-warning flex flex-wrap items-center justify-between gap-3">
          <span>{error}</span>
          <Button variant="outline" size="sm" onClick={() => void refetch()}>
            {t("dashboard.retry")}
          </Button>
        </div>
      )}

      {audience === "org_admin" && tenant && (
        <SectionCard
          title={t("dashboard.org.snapshotTitle")}
          description={t("dashboard.org.snapshotDesc")}
          icon={Building2}
          tone="accent"
        >
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
            <div className="rounded-lg border border-border-light bg-bg-secondary/40 p-4">
              <div className="text-[10px] uppercase tracking-wider text-text-muted">
                {t("settings.aiEnable")}
              </div>
              <div className="mt-1 font-semibold text-text-primary">
                {Boolean(tenant.ai_enabled)
                  ? t("dashboard.org.yes")
                  : t("dashboard.org.no")}
              </div>
            </div>
            <div className="rounded-lg border border-border-light bg-bg-secondary/40 p-4">
              <div className="text-[10px] uppercase tracking-wider text-text-muted">
                {t("settings.rtEnable")}
              </div>
              <div className="mt-1 font-semibold text-text-primary">
                {Boolean(tenant.real_time_tracking)
                  ? t("dashboard.org.yes")
                  : t("dashboard.org.no")}
              </div>
            </div>
            <div className="rounded-lg border border-border-light bg-bg-secondary/40 p-4">
              <div className="text-[10px] uppercase tracking-wider text-text-muted">
                {t("dashboard.org.users")}
              </div>
              <div className="mt-1 font-semibold text-text-primary">
                {(membersCount ?? "—").toString()}
              </div>
            </div>
            <div className="rounded-lg border border-border-light bg-bg-secondary/40 p-4">
              <div className="text-[10px] uppercase tracking-wider text-text-muted">
                {t("dashboard.org.warehouses")}
              </div>
              <div className="mt-1">
                <Link
                  href="/dashboard/warehouses"
                  className="text-sm font-semibold text-accent hover:underline"
                >
                  {t("dashboard.warehouse.openStorage")}
                </Link>
              </div>
            </div>
          </div>
          {(subscription || usage || planCode) && (
            <div className="mt-4 rounded-lg border border-border-light/80 bg-bg-card/50 p-4 text-sm">
              <div className="font-medium text-text-primary mb-2">
                {t("dashboard.org.billingSnapshot")}
              </div>
              {planCode && (
                <div className="mb-3 space-y-1">
                  <div className="text-text-secondary">
                    {t("dashboard.org.currentPlan")}:{" "}
                    <span className="font-medium text-text-primary">
                      {planLabel}
                    </span>
                  </div>
                  <PlanPriceDisplay
                    planCode={planCode}
                    cycle="monthly"
                    size="default"
                    hideLocal
                    className="!space-y-0"
                  />
                </div>
              )}
              <div className="grid sm:grid-cols-2 gap-2 text-text-secondary">
                {subscription && typeof subscription.status === "string" && (
                  <div>
                    {t("dashboard.org.subStatus")}:{" "}
                    <span className="text-text-primary font-medium">
                      {subscription.status}
                    </span>
                  </div>
                )}
                {usage &&
                  (usage.shipments_used != null ||
                    usage.shipments_limit != null) && (
                    <div>
                      {t("dashboard.org.usage")}:{" "}
                      <span className="text-text-primary font-medium">
                        {formatUsageLabel(
                          typeof usage.shipments_used === "number"
                            ? usage.shipments_used
                            : 0,
                          typeof usage.shipments_limit === "number"
                            ? usage.shipments_limit
                            : null,
                          locale,
                          t("common.unlimited"),
                          t("billing.usage.notAvailable"),
                        )}
                      </span>
                    </div>
                  )}
              </div>
            </div>
          )}
        </SectionCard>
      )}

      {(audience === "logistics" || audience === "warehouse") && (
        <SectionCard
          title={
            audience === "logistics"
              ? t("dashboard.ops.title")
              : t("dashboard.ops.titleWarehouse")
          }
          description={t("dashboard.ops.desc")}
          icon={Truck}
          tone="info"
        >
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
            <StatPill
              icon={Package}
              label={t("dashboard.ops.unassigned")}
              value={ops.unassigned.toString()}
              tone="warning"
            />
            <StatPill
              icon={AlertTriangle}
              label={t("dashboard.ops.delayed")}
              value={ops.delayed.toString()}
              tone="warning"
            />
            <StatPill
              icon={Clock}
              label={t("dashboard.ops.dueToday")}
              value={ops.dueToday.toString()}
              tone="info"
            />
            <StatPill
              icon={Truck}
              label={t("dashboard.ops.active")}
              value={ops.active.toString()}
              tone="success"
            />
          </div>
        </SectionCard>
      )}

      {audience === "warehouse" && (
        <SectionCard
          title={t("dashboard.warehouse.placeholderTitle")}
          description={t("dashboard.warehouse.placeholderBody")}
          icon={Warehouse}
          tone="success"
          actions={
            <Link href="/dashboard/warehouses">
              <Button variant="secondary" size="sm">
                {t("dashboard.warehouse.openStorage")}
                <ChevronRight
                  size={14}
                  className={language === "ar" ? "rotate-180" : ""}
                />
              </Button>
            </Link>
          }
        >
          <p className="text-sm text-text-secondary leading-relaxed">
            {t("dashboard.warehouse.placeholderHint")}
          </p>
        </SectionCard>
      )}

      <motion.div
        initial={{ opacity: 0, y: 10 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.4, delay: 0.05 }}
        className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4"
      >
        <KpiCard
          label={t("dashboard.kpi.total")}
          value={kpis.total.toLocaleString(locale)}
          icon={Package}
          accent="accent"
          hint={t("dashboard.kpi.allTime")}
        />
        <KpiCard
          label={t("dashboard.kpi.inTransit")}
          value={kpis.inTransit.toLocaleString(locale)}
          icon={Truck}
          accent="info"
          hint={t("dashboard.kpi.liveNetwork")}
        />
        <KpiCard
          label={t("dashboard.kpi.onTime")}
          value={formatKpiPercent(kpis.onTimeRate)}
          icon={CheckCircle2}
          accent="success"
          hint={t("dashboard.kpi.basedOnDelivered").replace(
            "{count}",
            kpis.delivered.toLocaleString(locale),
          )}
        />
        <KpiCard
          label={t("dashboard.kpi.avgRisk")}
          value={formatKpiPercent(kpis.avgRisk)}
          icon={AlertTriangle}
          accent={kpis.avgRisk > 60 ? "warning" : "info"}
          hint={`${kpis.delayed} ${t("dashboard.kpi.delayedShipments")}`}
        />
      </motion.div>

      {showVolumeChart && (
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
          <div className="lg:col-span-2">
            <SectionCard
              title={t("dashboard.volume.title")}
              description={t("dashboard.volume.desc")}
              icon={TrendingUp}
              tone="info"
            >
              <ShipmentVolumeChart data={volume} />
            </SectionCard>
          </div>

          <SectionCard
            title={t("dashboard.health.title")}
            description={t("dashboard.health.desc")}
            icon={Zap}
            tone="success"
          >
            <div className="space-y-4">
              {[
                {
                  label: t("dashboard.health.delivered"),
                  value: kpis.delivered,
                  color: "bg-status-success",
                  text: "text-status-success",
                },
                {
                  label: t("dashboard.health.inTransit"),
                  value: kpis.inTransit,
                  color: "bg-status-info",
                  text: "text-status-info",
                },
                {
                  label: t("dashboard.health.delayed"),
                  value: kpis.delayed,
                  color: "bg-status-warning",
                  text: "text-status-warning",
                },
              ].map((row) => {
                const pct = (row.value / Math.max(kpis.total, 1)) * 100;
                return (
                  <div key={row.label}>
                    <div className="mb-1.5 flex items-center justify-between text-sm">
                      <span className="text-text-secondary">{row.label}</span>
                      <span className={`font-mono font-semibold ${row.text}`}>
                        {row.value.toLocaleString(locale)}
                      </span>
                    </div>
                    <div className="h-2 overflow-hidden rounded-full bg-bg-secondary">
                      <div
                        className={`h-full ${row.color} transition-all duration-700`}
                        style={{ width: `${pct}%` }}
                      />
                    </div>
                  </div>
                );
              })}
            </div>

            {showAiPills && (
              <div className="mt-5 rounded-lg border border-border-light bg-bg-secondary/50 p-3 text-xs text-text-muted">
                <div className="flex items-center gap-1.5 text-text-secondary font-medium">
                  <Brain size={12} className="text-accent" />{" "}
                  {t("dashboard.insight")}
                </div>
                <p className="mt-1">{insight}</p>
              </div>
            )}
          </SectionCard>
        </div>
      )}

      <SectionCard
        title={
          audience === "tenant_customer"
            ? t("dashboard.customerOrg.recentTitle")
            : t("dashboard.recent.title")
        }
        description={
          audience === "tenant_customer"
            ? t("dashboard.customerOrg.recentDesc")
            : t("dashboard.recent.desc")
        }
        icon={Package}
        tone="accent"
        bleed
        actions={
          <Link href="/dashboard/shipments">
            <Button variant="ghost" size="sm">
              {t("dashboard.recent.openAll")}
              <ChevronRight
                size={14}
                className={language === "ar" ? "rotate-180" : ""}
              />
            </Button>
          </Link>
        }
      >
        <ShipmentsTable
          shipments={shipments}
          isLoading={loading}
          emptyMessage={
            audience === "tenant_customer"
              ? t("dashboard.customerOrg.empty")
              : t("dashboard.recent.empty")
          }
          variant={audience === "tenant_customer" ? "customer" : "full"}
          showWarehouse={
            audience === "warehouse" ||
            audience === "logistics" ||
            audience === "org_admin"
          }
        />
      </SectionCard>
    </div>
  );
}
