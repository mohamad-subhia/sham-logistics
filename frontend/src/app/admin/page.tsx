"use client";

/**
 * Platform control center — tenant overview, KPIs, and infrastructure health.
 */

import { useEffect, useState } from "react";
import {
  Activity,
  Building2,
  Database,
  Radio,
  RefreshCw,
  Server,
  Shield,
  Users,
} from "lucide-react";
import { KpiCard } from "@/components/dashboard/KpiCard";
import { Badge } from "@/components/ui/Badge";
import { GradientText } from "@/components/ui/GradientText";
import { PageHeader } from "@/components/ui/PageHeader";
import { SectionCard } from "@/components/ui/SectionCard";
import { Button } from "@/components/ui/Button";
import { StatPill } from "@/components/ui/StatPill";
import { apiClient } from "@/lib/api";
import { useLanguage } from "@/context/LanguageContext";
import { apiErrorFromUnknown } from "@/lib/utils";
import { TenantManagementTable } from "@/components/admin/TenantManagementTable";
import type { TenantOverview } from "@/lib/api/adminApi";

interface SystemHealth {
  status?: string;
  database?: { status?: string; latency_ms?: number };
  redis?: { status?: string };
  websocket?: {
    total_connections?: number;
    total_tenants?: number;
    total_shipments_subscribed?: number;
  };
}

export default function AdminPage() {
  const { t, language } = useLanguage();
  const [tenants, setTenants] = useState<TenantOverview[]>([]);
  const [total, setTotal] = useState(0);
  const [health, setHealth] = useState<SystemHealth | null>(null);
  const [loading, setLoading] = useState(true);
  const [tenantsError, setTenantsError] = useState<string | null>(null);
  const [healthError, setHealthError] = useState<string | null>(null);

  const locale = language === "en" ? "en-US" : "ar-SY";
  const textAlign = language === "ar" ? "text-right" : "text-left";

  // Load tenants and system health independently (partial failure tolerated).
  async function load() {
    setLoading(true);
    setTenantsError(null);
    setHealthError(null);
    try {
      const [tenantsRes, healthRes] = await Promise.allSettled([
        apiClient.listTenants(),
        apiClient.getSystemHealth(),
      ]);
      if (tenantsRes.status === "fulfilled") {
        setTenants(tenantsRes.value?.tenants ?? []);
        setTotal(tenantsRes.value?.total ?? 0);
      } else {
        setTenants([]);
        setTotal(0);
        setTenantsError(
          apiErrorFromUnknown(tenantsRes.reason, t("admin.loadFailed")),
        );
      }
      if (healthRes.status === "fulfilled") {
        setHealth(healthRes.value ?? null);
      } else {
        setHealth(null);
        setHealthError(
          apiErrorFromUnknown(healthRes.reason, t("admin.healthFailed")),
        );
      }
    } catch (err: unknown) {
      setTenantsError(apiErrorFromUnknown(err, t("admin.genericFail")));
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [t]);

  const activeTenants = tenants.filter((tn) => tn.is_active).length;
  const healthy = health?.status === "healthy";
  const dbOk = health?.database?.status === "ok";
  const redisOk = health?.redis?.status === "ok";

  return (
    <div className="mx-auto max-w-[1400px] space-y-6">
      <PageHeader
        eyebrow={t("admin.eyebrow")}
        eyebrowIcon={Shield}
        title={
          <>
            <GradientText variant="forest">{t("admin.title.1")}</GradientText>{" "}
            {t("admin.title.2")}
          </>
        }
        description={t("admin.desc")}
        meta={
          <>
            <StatPill
              icon={Building2}
              label={t("admin.tenants")}
              value={total.toLocaleString(locale)}
              tone="accent"
            />
            <StatPill
              icon={Activity}
              label={t("admin.live")}
              value={health?.websocket?.total_connections ?? 0}
              tone="info"
            />
            <StatPill
              icon={Server}
              label={t("common.status")}
              value={
                healthy ? t("admin.status.healthy") : health?.status || "—"
              }
              tone={healthy ? "success" : "warning"}
            />
          </>
        }
        actions={
          <Button
            variant="outline"
            size="md"
            onClick={() => void load()}
            disabled={loading}
            isLoading={loading}
          >
            <RefreshCw size={16} /> {t("admin.retry")}
          </Button>
        }
      />

      {tenantsError && (
        <div className="rounded-xl border border-status-warning/30 bg-status-warning/10 px-4 py-3 text-sm text-status-warning flex flex-wrap items-center justify-between gap-3">
          <span>{tenantsError}</span>
          <Button variant="outline" size="sm" onClick={() => void load()}>
            {t("admin.retry")}
          </Button>
        </div>
      )}
      {healthError && (
        <div className="rounded-xl border border-status-info/30 bg-status-info/10 px-4 py-3 text-sm text-text-secondary flex flex-wrap items-center justify-between gap-3">
          <span>{healthError}</span>
          <Button variant="outline" size="sm" onClick={() => void load()}>
            {t("admin.retry")}
          </Button>
        </div>
      )}

      {/* KPI row — tenants, live WebSocket connections, shipment subs, DB latency. */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <KpiCard
          label={t("admin.kpi.totalTenants")}
          value={total.toLocaleString(locale)}
          icon={Building2}
          accent="accent"
          hint={`${activeTenants} ${t("admin.kpi.activeShort")}`}
        />
        <KpiCard
          label={t("admin.kpi.liveWs")}
          value={health?.websocket?.total_connections ?? 0}
          icon={Radio}
          accent="info"
          hint={`${health?.websocket?.total_tenants ?? 0} ${t("admin.kpi.tenantsOnline")}`}
        />
        <KpiCard
          label={t("admin.kpi.shipmentSubs")}
          value={health?.websocket?.total_shipments_subscribed ?? 0}
          icon={Users}
          accent="success"
        />
        <KpiCard
          label={t("admin.kpi.database")}
          value={dbOk ? t("admin.kpi.dbOnline") : t("admin.kpi.dbDegraded")}
          icon={Database}
          accent={dbOk ? "success" : "warning"}
          hint={
            health?.database?.latency_ms != null
              ? `${health.database.latency_ms.toFixed(0)} ${t("admin.kpi.latency")}`
              : undefined
          }
        />
      </div>

      {/* Tenant table + infrastructure status panel. */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        <div className="lg:col-span-2">
          <SectionCard
            title={t("admin.tenantsCard.title")}
            description={t("admin.tenantsCard.desc")}
            icon={Building2}
            tone="accent"
            bleed
          >
            <div className="overflow-x-auto">
              <TenantManagementTable
                tenants={tenants}
                loading={loading}
                onChanged={load}
                textAlign={textAlign}
                locale={locale}
              />
            </div>
          </SectionCard>
        </div>

        <SectionCard
          title={t("admin.infra.title")}
          description={t("admin.infra.desc")}
          icon={Server}
          tone="info"
        >
          <ul className="space-y-3 text-sm">
            <li className="flex items-center justify-between rounded-lg border border-border-light bg-bg-secondary/40 px-3 py-2.5">
              <div className="flex items-center gap-2">
                <Database size={15} className="text-status-info" />
                <span className="text-text-secondary">
                  {t("admin.infra.db")}
                </span>
              </div>
              <div className="flex items-center gap-2">
                <span className="font-mono text-xs text-text-muted">
                  {health?.database?.latency_ms != null
                    ? `${health.database.latency_ms.toFixed(0)} ${language === "en" ? "ms" : "م.ث"}`
                    : "—"}
                </span>
                <span
                  className={`h-2 w-2 rounded-full ${dbOk ? "bg-status-success" : "bg-status-warning"}`}
                />
              </div>
            </li>
            <li className="flex items-center justify-between rounded-lg border border-border-light bg-bg-secondary/40 px-3 py-2.5">
              <div className="flex items-center gap-2">
                <Server size={15} className="text-status-info" />
                <span className="text-text-secondary">
                  {t("admin.infra.redis")}
                </span>
              </div>
              <span
                className={`h-2 w-2 rounded-full ${redisOk ? "bg-status-success" : "bg-status-warning"}`}
              />
            </li>
            <li className="flex items-center justify-between rounded-lg border border-border-light bg-bg-secondary/40 px-3 py-2.5">
              <div className="flex items-center gap-2">
                <Radio size={15} className="text-status-info" />
                <span className="text-text-secondary">
                  {t("admin.infra.ws")}
                </span>
              </div>
              <span className="font-mono text-xs text-text-muted">
                {(health?.websocket?.total_connections ?? 0).toLocaleString(
                  locale,
                )}{" "}
                {t("admin.infra.connections")}
              </span>
            </li>
            <li className="flex items-center justify-between rounded-lg border border-border-light bg-bg-secondary/40 px-3 py-2.5">
              <div className="flex items-center gap-2">
                <Activity size={15} className="text-status-info" />
                <span className="text-text-secondary">
                  {t("admin.infra.overall")}
                </span>
              </div>
              <Badge variant={healthy ? "success" : "warning"}>
                {health?.status === "healthy"
                  ? t("admin.status.healthy")
                  : health?.status || t("admin.infra.unknown")}
              </Badge>
            </li>
          </ul>
        </SectionCard>
      </div>
    </div>
  );
}
