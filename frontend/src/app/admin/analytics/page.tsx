"use client";

/**
 * Platform analytics — cross-tenant KPIs, exports, and external cost trends.
 */

import { useEffect, useMemo, useState } from "react";
import { Activity, Building2, Download, RefreshCw, Users } from "lucide-react";
import { KpiCard } from "@/components/dashboard/KpiCard";
import { Button } from "@/components/ui/Button";
import { ConfirmDialog } from "@/components/ui/ConfirmDialog";
import { FormAlert } from "@/components/ui/FormAlert";
import { PageHeader } from "@/components/ui/PageHeader";
import { SectionCard } from "@/components/ui/SectionCard";
import {
  ExternalCostTrendChart,
  type ExternalCostTrendPoint,
} from "@/components/admin/ExternalCostTrendChart";
import { useLanguage } from "@/context/LanguageContext";
import { adminApi } from "@/lib/api/adminApi";
import { getTokens } from "@/lib/auth";
import {
  downloadCsv,
  downloadJson,
  downloadZip,
  rowsToCsv,
} from "@/lib/exportUtils";
import { apiErrorFromUnknown } from "@/lib/utils";

interface PlatformAnalytics {
  tenants_total: number;
  tenants_active: number;
  users_total: number;
  users_active: number;
  shipments_total: number;
  users_by_role: Record<string, number>;
}

interface PlatformAICostAnalytics {
  total_cost_usd: number;
  total_analyses: number;
  active_tenants_with_ai: number;
  top_tenants: Array<{
    tenant_id: string;
    tenant_name: string;
    analyses: number;
    total_cost_usd: number;
  }>;
  by_provider: Array<{
    provider: string;
    analyses: number;
    total_cost_usd: number;
  }>;
}

interface PlatformAIUsageLiveItem {
  tenant_id: string;
  tenant_name?: string;
  route_requests_minute: number;
  route_requests_day: number;
  geocode_requests_day: number;
  budget_spent_usd: number;
  budget_limit_usd: number;
  ai_calls_enabled: boolean;
}

interface PlatformExternalCostDaily {
  generated_at: string;
  global_total_cost: number;
  global_budget: number;
  global_budget_ratio: number;
  warn_mode: boolean;
  blocked: boolean;
  guard_state?: "safe" | "warning" | "blocked";
  anomalies?: Array<{
    tenant_id: string;
    tenant_name?: string;
    type: string;
    severity: string;
    value: number;
  }>;
  predictive_signals?: Array<{
    tenant_id: string;
    tenant_name?: string;
    spent_today?: number;
    risk_score: number;
    projected_end_of_day_cost: number;
    projected_ratio: number;
    decision_level: string;
    decision_action: string;
    decision_reason?: string;
  }>;
  trend_60m?: Array<{ bucket: string; cost: number }>;
  trend_24h?: Array<{ bucket: string; cost: number }>;
  items: Array<{
    tenant_id: string;
    tenant_name?: string;
    total_cost: number;
  }>;
}

interface CostHistoryPoint {
  ts: number;
  total: number;
}

function displayTenantLabel(
  tenantId: string,
  tenantName: string | undefined,
  unknownLabel: string,
): string {
  if (tenantName?.trim()) return tenantName.trim();
  if (!tenantId || tenantId === "global") return tenantId || "—";
  return unknownLabel;
}

function tenantRefTitle(tenantId: string, tenantName?: string): string {
  if (!tenantName?.trim() || tenantName === tenantId) return tenantId;
  return `${tenantName} (${tenantId})`;
}

function anomalyTone(type: string): string {
  if (type.includes("spike") || type.includes("breach"))
    return "text-status-danger";
  return "text-status-warning";
}

function decisionTone(level: string): string {
  if (level === "blocked") return "bg-status-danger/10 text-status-danger";
  if (level === "high_risk") return "bg-status-warning/10 text-status-warning";
  if (level === "warning") return "bg-status-warning/10 text-status-warning";
  return "bg-status-success/10 text-status-success";
}

export default function AdminAnalyticsPage() {
  const { t } = useLanguage();
  const [data, setData] = useState<PlatformAnalytics | null>(null);
  const [aiData, setAiData] = useState<PlatformAICostAnalytics | null>(null);
  const [aiTrend, setAiTrend] = useState<
    Array<{ bucket: string; analyses: number; total_cost_usd: number }>
  >([]);
  const [aiUsageLive, setAiUsageLive] = useState<PlatformAIUsageLiveItem[]>([]);
  const [externalCostsDaily, setExternalCostsDaily] =
    useState<PlatformExternalCostDaily | null>(null);
  const [selectedTenantId, setSelectedTenantId] = useState<string | undefined>(
    undefined,
  );
  const [trendBucket, setTrendBucket] = useState<"day" | "month">("day");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [exportToast, setExportToast] = useState<{
    tone: "success" | "error";
    message: string;
  } | null>(null);
  const [zipExporting, setZipExporting] = useState(false);
  const [zipProgress, setZipProgress] = useState(0);
  const [resettingTenantId, setResettingTenantId] = useState<string | null>(
    null,
  );
  const [resettingAll, setResettingAll] = useState(false);
  const [confirmResetAllOpen, setConfirmResetAllOpen] = useState(false);
  const [refreshingExternalCosts, setRefreshingExternalCosts] = useState(false);
  const [externalCostHistory, setExternalCostHistory] = useState<
    CostHistoryPoint[]
  >([]);
  const [costGuardLiveConnected, setCostGuardLiveConnected] = useState(false);
  const [lastLiveEventAt, setLastLiveEventAt] = useState<number | null>(null);
  const [liveLagSeconds, setLiveLagSeconds] = useState(0);
  const [predictiveLevelFilter, setPredictiveLevelFilter] = useState<
    "all" | "safe" | "warning" | "high_risk" | "blocked"
  >("all");
  const [predictiveSortBy, setPredictiveSortBy] = useState<
    "risk" | "projected_cost"
  >("risk");
  const [predictiveSortDir, setPredictiveSortDir] = useState<"desc" | "asc">(
    "desc",
  );

  useEffect(() => {
    if (!exportToast) return;
    const timer = window.setTimeout(() => setExportToast(null), 3000);
    return () => window.clearTimeout(timer);
  }, [exportToast]);

  const handleResetTenantUsage = async (tenantId: string) => {
    try {
      setResettingTenantId(tenantId);
      await adminApi.resetPlatformAIUsageLive(tenantId);
      const usageResp = await adminApi.getPlatformAIUsageLive(selectedTenantId);
      setAiUsageLive((usageResp?.items ?? []) as PlatformAIUsageLiveItem[]);
      setExportToast({
        tone: "success",
        message: t("adminNav.aiUsageResetSuccess"),
      });
    } catch {
      setExportToast({
        tone: "error",
        message: t("adminNav.aiUsageResetFailed"),
      });
    } finally {
      setResettingTenantId(null);
    }
  };

  const handleResetAllVisibleUsage = async () => {
    if (!aiUsageLive.length) return;
    try {
      setResettingAll(true);
      const tenantIds = aiUsageLive.map((row) => row.tenant_id);
      await Promise.all(
        tenantIds.map((tid) => adminApi.resetPlatformAIUsageLive(tid)),
      );
      const usageResp = await adminApi.getPlatformAIUsageLive(selectedTenantId);
      setAiUsageLive((usageResp?.items ?? []) as PlatformAIUsageLiveItem[]);
      setExportToast({
        tone: "success",
        message: t("adminNav.aiUsageResetAllSuccess"),
      });
    } catch {
      setExportToast({
        tone: "error",
        message: t("adminNav.aiUsageResetAllFailed"),
      });
    } finally {
      setResettingAll(false);
    }
  };

  const refreshExternalCosts = async () => {
    try {
      setRefreshingExternalCosts(true);
      const externalCosts = await adminApi.getPlatformExternalCostsDaily();
      const typed = externalCosts as PlatformExternalCostDaily;
      setExternalCostsDaily(typed);
      const sampleTs = typed.generated_at
        ? new Date(typed.generated_at).getTime()
        : Date.now();
      setExternalCostHistory((prev) => {
        const next = [
          ...prev,
          { ts: sampleTs, total: Number(typed.global_total_cost ?? 0) },
        ];
        const cutoff = Date.now() - 24 * 60 * 60 * 1000;
        const pruned = next.filter((p) => p.ts >= cutoff);
        return pruned.length > 0 ? pruned : next.slice(-1);
      });
    } finally {
      setRefreshingExternalCosts(false);
    }
  };

  const guardRatio = Number(externalCostsDaily?.global_budget_ratio ?? 0);
  const guardState =
    externalCostsDaily?.guard_state ??
    (guardRatio > 1
      ? "blocked"
      : guardRatio >= 0.85
        ? "danger"
        : guardRatio >= 0.7
          ? "warning"
          : "safe");
  const guardRefreshMs =
    guardState === "blocked"
      ? 5000
      : guardState === "warning" || guardState === "danger"
        ? 10000
        : 30000;

  useEffect(() => {
    if (!externalCostsDaily || costGuardLiveConnected) return;
    const timer = window.setTimeout(() => {
      void refreshExternalCosts();
    }, guardRefreshMs);
    return () => window.clearTimeout(timer);
  }, [externalCostsDaily, guardRefreshMs, costGuardLiveConnected]);

  useEffect(() => {
    const token = getTokens()?.access_token;
    if (!token) return;
    const base =
      process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api/v1";
    const sseUrl = `${base.replace(/\/$/, "")}/admin/platform/analytics/external-costs/stream?token=${encodeURIComponent(token)}`;
    const source = new EventSource(sseUrl);
    source.onopen = () => setCostGuardLiveConnected(true);
    source.onerror = () => setCostGuardLiveConnected(false);
    source.addEventListener("cost_guard_update", (ev) => {
      try {
        const parsed = JSON.parse(
          (ev as MessageEvent<string>).data,
        ) as PlatformExternalCostDaily;
        setExternalCostsDaily(parsed);
        setLastLiveEventAt(Date.now());
        const sampleTs = parsed.generated_at
          ? new Date(parsed.generated_at).getTime()
          : Date.now();
        setExternalCostHistory((prev) => {
          const next = [
            ...prev,
            { ts: sampleTs, total: Number(parsed.global_total_cost ?? 0) },
          ];
          const cutoff = Date.now() - 24 * 60 * 60 * 1000;
          return next.filter((p) => p.ts >= cutoff);
        });
      } catch {
        // ignore malformed events
      }
    });
    return () => {
      setCostGuardLiveConnected(false);
      source.close();
    };
  }, []);

  useEffect(() => {
    if (!costGuardLiveConnected || !lastLiveEventAt) return;
    const timer = window.setInterval(() => {
      setLiveLagSeconds(
        Math.max(0, Math.floor((Date.now() - lastLiveEventAt) / 1000)),
      );
    }, 1000);
    return () => window.clearInterval(timer);
  }, [costGuardLiveConnected, lastLiveEventAt]);

  const chart60m = useMemo((): ExternalCostTrendPoint[] => {
    if (externalCostsDaily?.trend_60m?.length) {
      return externalCostsDaily.trend_60m.map((p) => ({
        label: p.bucket,
        cost: Number(p.cost ?? 0),
      }));
    }
    const cutoff = Date.now() - 60 * 60 * 1000;
    return externalCostHistory
      .filter((p) => p.ts >= cutoff)
      .map((p) => ({
        label: new Date(p.ts).toLocaleTimeString(undefined, {
          hour: "2-digit",
          minute: "2-digit",
        }),
        cost: p.total,
      }));
  }, [externalCostHistory, externalCostsDaily]);

  const chart24h = useMemo((): ExternalCostTrendPoint[] => {
    if (externalCostsDaily?.trend_24h?.length) {
      return externalCostsDaily.trend_24h.map((p) => ({
        label: p.bucket,
        cost: Number(p.cost ?? 0),
      }));
    }
    return externalCostHistory.map((p) => ({
      label: new Date(p.ts).toLocaleString(undefined, {
        month: "short",
        day: "numeric",
        hour: "2-digit",
      }),
      cost: p.total,
    }));
  }, [externalCostHistory, externalCostsDaily]);

  const projectedDailyCost = useMemo(() => {
    if (!externalCostsDaily) return 0;
    if (externalCostHistory.length < 2)
      return Number(externalCostsDaily.global_total_cost ?? 0);
    const first = externalCostHistory[0];
    const last = externalCostHistory[externalCostHistory.length - 1];
    const elapsedMs = Math.max(1, last.ts - first.ts);
    const delta = Math.max(0, last.total - first.total);
    const ratePerMs = delta / elapsedMs;
    const now = new Date(externalCostsDaily.generated_at || Date.now());
    const end = new Date(now);
    end.setUTCHours(23, 59, 59, 999);
    const remainingMs = Math.max(0, end.getTime() - now.getTime());
    return (
      Number(externalCostsDaily.global_total_cost ?? 0) +
      ratePerMs * remainingMs
    );
  }, [externalCostsDaily, externalCostHistory]);

  const projectedOverBudget =
    projectedDailyCost > Number(externalCostsDaily?.global_budget ?? 0);
  const predictiveSignals = externalCostsDaily?.predictive_signals ?? [];
  const filteredPredictiveSignals = predictiveSignals.filter((sig) =>
    predictiveLevelFilter === "all"
      ? true
      : sig.decision_level === predictiveLevelFilter,
  );
  const sortedPredictiveSignals = [...filteredPredictiveSignals].sort(
    (a, b) => {
      const av =
        predictiveSortBy === "risk"
          ? a.risk_score
          : a.projected_end_of_day_cost;
      const bv =
        predictiveSortBy === "risk"
          ? b.risk_score
          : b.projected_end_of_day_cost;
      return predictiveSortDir === "desc" ? bv - av : av - bv;
    },
  );
  const predictiveCounts = {
    safe: predictiveSignals.filter((s) => s.decision_level === "safe").length,
    warning: predictiveSignals.filter((s) => s.decision_level === "warning")
      .length,
    high_risk: predictiveSignals.filter((s) => s.decision_level === "high_risk")
      .length,
    blocked: predictiveSignals.filter((s) => s.decision_level === "blocked")
      .length,
  };

  const exportTopTenantsCsv = () => {
    try {
      const rows: Array<Array<string | number>> = [
        ["tenant_id", "tenant_name", "analyses", "total_cost_usd"],
        ...(aiData?.top_tenants ?? []).map((item) => [
          item.tenant_id,
          item.tenant_name,
          item.analyses,
          item.total_cost_usd,
        ]),
      ];
      downloadCsv("admin-ai-top-tenants.csv", rows);
      setExportToast({
        tone: "success",
        message: t("adminNav.exportSuccessCsv"),
      });
    } catch {
      setExportToast({ tone: "error", message: t("adminNav.exportFailed") });
    }
  };

  const exportTrendCsv = () => {
    try {
      const rows: Array<Array<string | number>> = [
        ["bucket", "analyses", "total_cost_usd", "tenant_id", "bucket_type"],
        ...aiTrend.map((item) => [
          item.bucket,
          item.analyses,
          item.total_cost_usd,
          selectedTenantId ?? "all",
          trendBucket,
        ]),
      ];
      downloadCsv("admin-ai-cost-trend.csv", rows);
      setExportToast({
        tone: "success",
        message: t("adminNav.exportSuccessCsv"),
      });
    } catch {
      setExportToast({ tone: "error", message: t("adminNav.exportFailed") });
    }
  };

  const exportTopTenantsJson = () => {
    try {
      downloadJson("admin-ai-top-tenants.json", {
        generated_at: new Date().toISOString(),
        selected_tenant_id: selectedTenantId ?? null,
        total_cost_usd: aiData?.total_cost_usd ?? 0,
        total_analyses: aiData?.total_analyses ?? 0,
        active_tenants_with_ai: aiData?.active_tenants_with_ai ?? 0,
        top_tenants: aiData?.top_tenants ?? [],
        by_provider: aiData?.by_provider ?? [],
      });
      setExportToast({
        tone: "success",
        message: t("adminNav.exportSuccessJson"),
      });
    } catch {
      setExportToast({ tone: "error", message: t("adminNav.exportFailed") });
    }
  };

  const exportTrendJson = () => {
    try {
      downloadJson("admin-ai-cost-trend.json", {
        generated_at: new Date().toISOString(),
        selected_tenant_id: selectedTenantId ?? null,
        period_days: 30,
        bucket: trendBucket,
        points: aiTrend,
      });
      setExportToast({
        tone: "success",
        message: t("adminNav.exportSuccessJson"),
      });
    } catch {
      setExportToast({ tone: "error", message: t("adminNav.exportFailed") });
    }
  };

  const exportAllZip = async () => {
    const topTenantRows: Array<Array<string | number>> = [
      ["tenant_id", "tenant_name", "analyses", "total_cost_usd"],
      ...(aiData?.top_tenants ?? []).map((item) => [
        item.tenant_id,
        item.tenant_name,
        item.analyses,
        item.total_cost_usd,
      ]),
    ];
    const trendRows: Array<Array<string | number>> = [
      ["bucket", "analyses", "total_cost_usd", "tenant_id", "bucket_type"],
      ...aiTrend.map((item) => [
        item.bucket,
        item.analyses,
        item.total_cost_usd,
        selectedTenantId ?? "all",
        trendBucket,
      ]),
    ];
    const topTenantsJson = JSON.stringify(
      {
        generated_at: new Date().toISOString(),
        selected_tenant_id: selectedTenantId ?? null,
        total_cost_usd: aiData?.total_cost_usd ?? 0,
        total_analyses: aiData?.total_analyses ?? 0,
        active_tenants_with_ai: aiData?.active_tenants_with_ai ?? 0,
        top_tenants: aiData?.top_tenants ?? [],
        by_provider: aiData?.by_provider ?? [],
      },
      null,
      2,
    );
    const trendJson = JSON.stringify(
      {
        generated_at: new Date().toISOString(),
        selected_tenant_id: selectedTenantId ?? null,
        period_days: 30,
        bucket: trendBucket,
        points: aiTrend,
      },
      null,
      2,
    );
    try {
      setZipExporting(true);
      setZipProgress(0);
      await downloadZip(
        "admin-ai-exports.zip",
        [
          {
            name: "admin-ai-top-tenants.csv",
            content: rowsToCsv(topTenantRows),
          },
          { name: "admin-ai-cost-trend.csv", content: rowsToCsv(trendRows) },
          { name: "admin-ai-top-tenants.json", content: topTenantsJson },
          { name: "admin-ai-cost-trend.json", content: trendJson },
        ],
        (percent) => setZipProgress(percent),
      );
      setExportToast({
        tone: "success",
        message: t("adminNav.exportSuccessZip"),
      });
    } catch {
      setExportToast({ tone: "error", message: t("adminNav.exportFailed") });
    } finally {
      setZipExporting(false);
      setTimeout(() => setZipProgress(0), 600);
    }
  };

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const [analytics, aiAnalytics, externalCosts] = await Promise.all([
          adminApi.getPlatformAnalytics(),
          adminApi.getPlatformAICostAnalytics(selectedTenantId),
          adminApi.getPlatformExternalCostsDaily(),
        ]);
        const usageResp =
          await adminApi.getPlatformAIUsageLive(selectedTenantId);
        const aiTrendResp = await adminApi.getPlatformAICostTrend({
          tenantId: selectedTenantId,
          periodDays: 30,
          bucket: trendBucket,
        });
        if (!cancelled) {
          setData(analytics as PlatformAnalytics);
          setAiData(aiAnalytics as PlatformAICostAnalytics);
          setExternalCostsDaily(externalCosts as PlatformExternalCostDaily);
          setAiUsageLive((usageResp?.items ?? []) as PlatformAIUsageLiveItem[]);
          setAiTrend(
            (aiTrendResp?.points ?? []) as Array<{
              bucket: string;
              analyses: number;
              total_cost_usd: number;
            }>,
          );
        }
      } catch (err) {
        if (!cancelled)
          setError(apiErrorFromUnknown(err, t("adminNav.analyticsFailed")));
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [t, selectedTenantId, trendBucket]);

  return (
    <div className="mx-auto max-w-[1200px] space-y-6">
      <PageHeader
        eyebrow={t("adminNav.analytics")}
        eyebrowIcon={Activity}
        title={t("adminNav.analyticsTitle")}
        description={t("adminNav.analyticsDesc")}
        actions={
          <Button
            size="sm"
            variant="outline"
            onClick={exportAllZip}
            disabled={zipExporting}
          >
            <Download size={14} className="mr-1" />
            {zipExporting
              ? `${t("adminNav.exportingZip")} ${zipProgress}%`
              : t("adminNav.exportAllZip")}
          </Button>
        }
      />

      {error ? <FormAlert tone="error">{error}</FormAlert> : null}
      {exportToast ? (
        <FormAlert tone={exportToast.tone}>{exportToast.message}</FormAlert>
      ) : null}

      {loading ? (
        <p className="text-text-muted">{t("common.loading")}</p>
      ) : data ? (
        <>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <KpiCard
              label={t("adminNav.tenantsTotal")}
              value={data.tenants_total}
              icon={Building2}
            />
            <KpiCard
              label={t("adminNav.tenantsActive")}
              value={data.tenants_active}
              icon={Building2}
            />
            <KpiCard
              label={t("adminNav.usersTotal")}
              value={data.users_total}
              icon={Users}
            />
            <KpiCard
              label={t("adminNav.shipmentsTotal")}
              value={data.shipments_total}
              icon={Activity}
            />
          </div>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            <KpiCard
              label={t("adminNav.aiTotalCost")}
              value={Number(aiData?.total_cost_usd ?? 0).toFixed(6)}
              icon={Activity}
            />
            <KpiCard
              label={t("adminNav.aiTotalAnalyses")}
              value={Number(aiData?.total_analyses ?? 0)}
              icon={Activity}
            />
            <KpiCard
              label={t("adminNav.aiActiveTenants")}
              value={Number(aiData?.active_tenants_with_ai ?? 0)}
              icon={Building2}
            />
          </div>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            <KpiCard
              label={t("adminNav.externalCostToday")}
              value={`€${Number(externalCostsDaily?.global_total_cost ?? 0).toFixed(4)}`}
              icon={Activity}
            />
            <KpiCard
              label={t("adminNav.externalBudgetToday")}
              value={`€${Number(externalCostsDaily?.global_budget ?? 0).toFixed(2)}`}
              icon={Activity}
            />
            <KpiCard
              label={t("adminNav.externalBudgetUsage")}
              value={`${Math.round(Number(externalCostsDaily?.global_budget_ratio ?? 0) * 100)}%`}
              icon={Activity}
            />
          </div>

          <SectionCard
            title={t("adminNav.externalCostGuard")}
            icon={Activity}
            actions={
              <Button
                size="sm"
                variant="outline"
                onClick={refreshExternalCosts}
                disabled={
                  refreshingExternalCosts ||
                  guardState === "blocked" ||
                  costGuardLiveConnected
                }
              >
                <RefreshCw size={14} className="mr-1" />
                {refreshingExternalCosts
                  ? t("common.loading")
                  : costGuardLiveConnected
                    ? t("adminNav.externalLive")
                    : t("common.refresh")}
              </Button>
            }
          >
            <div
              className={`mb-3 rounded-lg border px-3 py-2 text-xs transition-all ${
                guardState === "blocked"
                  ? "border-status-danger/40 bg-status-danger/10"
                  : guardState === "danger"
                    ? "border-status-danger/30 bg-status-danger/5"
                    : guardState === "warning"
                      ? "border-status-warning/40 bg-status-warning/10"
                      : "border-status-success/30 bg-status-success/10"
              }`}
            >
              <div className="mb-2 flex flex-wrap items-center gap-2">
                <span
                  className={`rounded-full px-2 py-1 ${
                    externalCostsDaily?.blocked
                      ? "bg-status-danger/10 text-status-danger"
                      : externalCostsDaily?.warn_mode
                        ? "bg-status-warning/10 text-status-warning"
                        : "bg-status-success/10 text-status-success"
                  }`}
                >
                  {externalCostsDaily?.blocked
                    ? t("adminNav.externalGuardBlocked")
                    : externalCostsDaily?.warn_mode
                      ? t("adminNav.externalGuardWarn")
                      : t("adminNav.externalGuardNormal")}
                </span>
                <span className="rounded-full bg-bg-secondary px-2 py-1 text-text-muted">
                  {t("adminNav.externalGuardAutoRefresh")}{" "}
                  {Math.round(guardRefreshMs / 1000)}s
                </span>
                <span
                  className={`rounded-full px-2 py-1 ${costGuardLiveConnected ? "bg-status-success/10 text-status-success" : "bg-status-warning/10 text-status-warning"}`}
                >
                  {costGuardLiveConnected
                    ? t("adminNav.externalLiveConnected")
                    : t("adminNav.externalLiveFallback")}
                </span>
                <span
                  className={`rounded-full px-2 py-1 ${
                    costGuardLiveConnected && liveLagSeconds <= 15
                      ? "bg-status-success/10 text-status-success"
                      : costGuardLiveConnected
                        ? "bg-status-warning/10 text-status-warning"
                        : "bg-bg-secondary text-text-muted"
                  }`}
                >
                  {t("adminNav.externalLiveLag")}: {liveLagSeconds}s
                </span>
                <span className="text-text-muted">
                  {t("adminNav.externalGuardHint")}
                </span>
              </div>
              <div className="mb-3">
                <div className="mb-1 flex items-center justify-between text-xs text-text-muted">
                  <span>{t("adminNav.externalBudgetUsage")}</span>
                  <span>
                    {Math.round(
                      Number(externalCostsDaily?.global_budget_ratio ?? 0) *
                        100,
                    )}
                    %
                  </span>
                </div>
                <div className="h-2 rounded-full bg-bg-tertiary">
                  <div
                    className={`h-2 rounded-full transition-all ${
                      Number(externalCostsDaily?.global_budget_ratio ?? 0) > 1
                        ? "bg-status-danger"
                        : Number(
                              externalCostsDaily?.global_budget_ratio ?? 0,
                            ) >= 0.85
                          ? "animate-pulse bg-status-danger"
                          : Number(
                                externalCostsDaily?.global_budget_ratio ?? 0,
                              ) >= 0.7
                            ? "bg-status-warning"
                            : "bg-status-success"
                    }`}
                    style={{
                      width: `${Math.min(
                        100,
                        Math.max(
                          2,
                          Math.round(
                            Number(
                              externalCostsDaily?.global_budget_ratio ?? 0,
                            ) * 100,
                          ),
                        ),
                      )}%`,
                    }}
                  />
                </div>
              </div>
              <div className="mb-2 flex items-center justify-between text-xs">
                <span className="text-text-muted">
                  {t("adminNav.externalProjectedDaily")}
                </span>
                <span
                  className={
                    projectedOverBudget
                      ? "text-status-danger font-semibold"
                      : "text-text-secondary"
                  }
                >
                  €{projectedDailyCost.toFixed(4)}
                </span>
              </div>
              {projectedOverBudget && guardState === "safe" ? (
                <p className="text-xs text-status-warning">
                  {t("adminNav.externalProjectedWarning")}
                </p>
              ) : null}
              {(externalCostsDaily?.anomalies?.length ?? 0) > 0 ? (
                <p className="mt-1 text-xs text-status-danger">
                  {t("adminNav.externalAnomaliesDetected")}:{" "}
                  {externalCostsDaily?.anomalies?.length}
                </p>
              ) : null}
            </div>
            <div className="mb-3 grid gap-3 sm:grid-cols-2">
              <ExternalCostTrendChart
                title={t("adminNav.externalTrend60m")}
                points={chart60m}
              />
              <ExternalCostTrendChart
                title={t("adminNav.externalTrend24h")}
                points={chart24h}
              />
            </div>
            {(externalCostsDaily?.anomalies?.length ?? 0) > 0 ? (
              <div className="mb-3 rounded-lg border border-status-warning/30 bg-status-warning/10 p-2 text-xs">
                <div className="mb-1 font-medium text-status-warning">
                  {t("adminNav.externalAnomaliesDetected")}
                </div>
                <ul className="space-y-1 text-text-secondary">
                  {(externalCostsDaily?.anomalies ?? [])
                    .slice(0, 5)
                    .map((anomaly, idx) => (
                      <li
                        key={`${anomaly.tenant_id}-${anomaly.type}-${idx}`}
                        className="grid grid-cols-[1fr_auto] items-center gap-2 rounded-md border border-border-light/60 bg-bg-card/60 px-2 py-1"
                      >
                        <span
                          className="truncate text-[11px]"
                          title={tenantRefTitle(
                            anomaly.tenant_id,
                            anomaly.tenant_name,
                          )}
                        >
                          {displayTenantLabel(
                            anomaly.tenant_id,
                            anomaly.tenant_name,
                            t("adminNav.unknownTenant"),
                          )}
                        </span>
                        <span
                          className={`truncate text-[11px] ${anomalyTone(anomaly.type)}`}
                          title={anomaly.type}
                        >
                          {anomaly.type}
                        </span>
                      </li>
                    ))}
                </ul>
              </div>
            ) : null}
            {(externalCostsDaily?.predictive_signals?.length ?? 0) > 0 ? (
              <div className="mb-3 rounded-lg border border-border-light p-2 text-xs">
                <div className="mb-1 font-medium text-text-secondary">
                  {t("adminNav.externalPredictiveSignals")}
                </div>
                <div className="mb-2 flex flex-wrap items-center gap-2">
                  {(
                    [
                      ["all", t("adminNav.predictiveAll")],
                      [
                        "safe",
                        `${t("adminNav.externalGuardNormal")} (${predictiveCounts.safe})`,
                      ],
                      [
                        "warning",
                        `${t("adminNav.externalGuardWarn")} (${predictiveCounts.warning})`,
                      ],
                      [
                        "high_risk",
                        `${t("adminNav.predictiveHighRisk")} (${predictiveCounts.high_risk})`,
                      ],
                      [
                        "blocked",
                        `${t("adminNav.externalGuardBlocked")} (${predictiveCounts.blocked})`,
                      ],
                    ] as const
                  ).map(([key, label]) => (
                    <button
                      key={key}
                      type="button"
                      className={`rounded-md border px-2 py-1 ${
                        predictiveLevelFilter === key
                          ? "border-brand-primary text-brand-primary"
                          : "border-border-light text-text-muted"
                      }`}
                      onClick={() => setPredictiveLevelFilter(key)}
                    >
                      {label}
                    </button>
                  ))}
                </div>
                <div className="mb-2 flex flex-wrap items-center gap-2">
                  <button
                    type="button"
                    className={`rounded-md border px-2 py-1 ${
                      predictiveSortBy === "risk"
                        ? "border-brand-primary text-brand-primary"
                        : "border-border-light text-text-muted"
                    }`}
                    onClick={() => setPredictiveSortBy("risk")}
                  >
                    {t("adminNav.predictiveSortRisk")}
                  </button>
                  <button
                    type="button"
                    className={`rounded-md border px-2 py-1 ${
                      predictiveSortBy === "projected_cost"
                        ? "border-brand-primary text-brand-primary"
                        : "border-border-light text-text-muted"
                    }`}
                    onClick={() => setPredictiveSortBy("projected_cost")}
                  >
                    {t("adminNav.predictiveSortProjected")}
                  </button>
                  <button
                    type="button"
                    className="rounded-md border border-border-light px-2 py-1 text-text-muted"
                    onClick={() =>
                      setPredictiveSortDir((prev) =>
                        prev === "desc" ? "asc" : "desc",
                      )
                    }
                  >
                    {predictiveSortDir === "desc"
                      ? t("adminNav.predictiveSortDesc")
                      : t("adminNav.predictiveSortAsc")}
                  </button>
                </div>
                <div className="mb-1 grid grid-cols-[1fr_auto_auto_auto_auto] items-center gap-2 px-1 text-[10px] uppercase tracking-wide text-text-muted">
                  <span>{t("adminNav.costGuardTenant")}</span>
                  <span title={t("adminNav.costGuardSpentHint")}>
                    {t("adminNav.costGuardSpentToday")}
                  </span>
                  <span title={t("adminNav.costGuardEodHint")}>
                    {t("adminNav.costGuardEodProjected")}
                  </span>
                  <span>Risk</span>
                  <span>Mode</span>
                </div>
                <ul className="space-y-1">
                  {sortedPredictiveSignals.slice(0, 10).map((sig) => {
                    const spent =
                      sig.spent_today ??
                      externalCostsDaily?.items?.find(
                        (row) => row.tenant_id === sig.tenant_id,
                      )?.total_cost ??
                      0;
                    return (
                      <li
                        key={sig.tenant_id}
                        className="grid grid-cols-[1fr_auto_auto_auto_auto] items-center gap-2 rounded-md border border-border-light/60 bg-bg-card/70 px-2 py-1.5"
                      >
                        <span
                          className="truncate text-[11px]"
                          title={tenantRefTitle(sig.tenant_id, sig.tenant_name)}
                        >
                          {displayTenantLabel(
                            sig.tenant_id,
                            sig.tenant_name,
                            t("adminNav.unknownTenant"),
                          )}
                        </span>
                        <span
                          className="font-medium tabular-nums"
                          title={t("adminNav.costGuardSpentHint")}
                        >
                          €{Number(spent).toFixed(4)}
                        </span>
                        <span
                          className="font-medium tabular-nums"
                          title={`${t("adminNav.costGuardEodHint")} — ${sig.decision_action} / ${sig.decision_reason || ""}`}
                        >
                          €{sig.projected_end_of_day_cost.toFixed(4)}
                        </span>
                        <span
                          className="font-semibold tabular-nums"
                          title={sig.decision_reason || ""}
                        >
                          {sig.risk_score.toFixed(2)}
                        </span>
                        <span
                          className={`rounded-full px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wide ${decisionTone(sig.decision_level)}`}
                          title={sig.decision_reason || ""}
                        >
                          {sig.decision_level}
                        </span>
                      </li>
                    );
                  })}
                </ul>
              </div>
            ) : externalCostsDaily?.items?.length ? (
              <ul className="space-y-2">
                {externalCostsDaily.items
                  .filter((row) => row.tenant_id !== "global")
                  .slice(0, 10)
                  .map((row) => (
                    <li
                      key={row.tenant_id}
                      className="flex items-center justify-between rounded-lg border border-border-light px-3 py-2 text-sm"
                    >
                      <span
                        className="truncate text-xs"
                        title={tenantRefTitle(row.tenant_id, row.tenant_name)}
                      >
                        {displayTenantLabel(
                          row.tenant_id,
                          row.tenant_name,
                          t("adminNav.unknownTenant"),
                        )}
                      </span>
                      <span className="font-semibold tabular-nums">
                        €{row.total_cost.toFixed(4)}
                      </span>
                    </li>
                  ))}
              </ul>
            ) : (
              <p className="text-sm text-text-muted">
                {t("adminNav.aiNoData")}
              </p>
            )}
          </SectionCard>

          <SectionCard
            title={t("adminNav.aiTopTenants")}
            icon={Building2}
            actions={
              <div className="flex items-center gap-2">
                <Button
                  size="sm"
                  variant="outline"
                  onClick={exportTopTenantsCsv}
                >
                  <Download size={14} className="mr-1" />
                  {t("adminNav.exportTopTenants")}
                </Button>
                <Button
                  size="sm"
                  variant="outline"
                  onClick={exportTopTenantsJson}
                >
                  <Download size={14} className="mr-1" />
                  {t("adminNav.exportTopTenantsJson")}
                </Button>
              </div>
            }
          >
            {aiData?.top_tenants?.length ? (
              <ul className="space-y-2">
                {aiData.top_tenants.slice(0, 10).map((tenant) => (
                  <li
                    key={tenant.tenant_id}
                    className="grid grid-cols-[1fr_auto_auto] items-center gap-3 rounded-lg border border-border-light px-3 py-2 text-sm"
                  >
                    <button
                      type="button"
                      className="truncate text-left text-sm hover:text-brand-primary"
                      title={tenantRefTitle(
                        tenant.tenant_id,
                        tenant.tenant_name,
                      )}
                      onClick={() =>
                        setSelectedTenantId((prev) =>
                          prev === tenant.tenant_id
                            ? undefined
                            : tenant.tenant_id,
                        )
                      }
                    >
                      {displayTenantLabel(
                        tenant.tenant_id,
                        tenant.tenant_name,
                        t("adminNav.unknownTenant"),
                      )}
                      {selectedTenantId === tenant.tenant_id
                        ? ` (${t("adminNav.aiSelected")})`
                        : ""}
                    </button>
                    <span className="text-text-muted">{tenant.analyses}</span>
                    <span className="font-semibold">
                      ${tenant.total_cost_usd.toFixed(6)}
                    </span>
                  </li>
                ))}
              </ul>
            ) : (
              <p className="text-sm text-text-muted">
                {t("adminNav.aiNoData")}
              </p>
            )}
          </SectionCard>

          <SectionCard
            title={t("adminNav.aiUsageLive")}
            icon={Activity}
            actions={
              <Button
                size="sm"
                variant="outline"
                disabled={resettingAll || !aiUsageLive.length}
                onClick={() => setConfirmResetAllOpen(true)}
              >
                {resettingAll
                  ? t("adminNav.aiUsageResettingAll")
                  : t("adminNav.aiUsageResetAll")}
              </Button>
            }
          >
            {aiUsageLive.length ? (
              <ul className="space-y-2">
                {aiUsageLive.slice(0, 10).map((row) => (
                  <li
                    key={row.tenant_id}
                    className="grid grid-cols-[1fr_auto_auto_auto_auto_auto] items-center gap-3 rounded-lg border border-border-light px-3 py-2 text-xs"
                  >
                    <span
                      className="truncate"
                      title={tenantRefTitle(row.tenant_id, row.tenant_name)}
                    >
                      {displayTenantLabel(
                        row.tenant_id,
                        row.tenant_name,
                        t("adminNav.unknownTenant"),
                      )}
                    </span>
                    <span>{row.route_requests_minute}/min</span>
                    <span>{row.route_requests_day}/day</span>
                    <span>{row.geocode_requests_day} geocode/day</span>
                    <span
                      className={
                        row.ai_calls_enabled
                          ? "text-status-success"
                          : "text-status-danger"
                      }
                    >
                      ${row.budget_spent_usd.toFixed(4)} / $
                      {row.budget_limit_usd.toFixed(2)}
                    </span>
                    <Button
                      size="sm"
                      variant="outline"
                      disabled={
                        resettingAll || resettingTenantId === row.tenant_id
                      }
                      onClick={() => handleResetTenantUsage(row.tenant_id)}
                    >
                      {resettingTenantId === row.tenant_id
                        ? t("adminNav.aiUsageResetting")
                        : t("adminNav.aiUsageReset")}
                    </Button>
                  </li>
                ))}
              </ul>
            ) : (
              <p className="text-sm text-text-muted">
                {t("adminNav.aiNoData")}
              </p>
            )}
          </SectionCard>

          <SectionCard
            title={t("adminNav.aiTrendTitle")}
            icon={Activity}
            actions={
              <div className="flex items-center gap-2">
                <Button size="sm" variant="outline" onClick={exportTrendCsv}>
                  <Download size={14} className="mr-1" />
                  {t("adminNav.exportTrend")}
                </Button>
                <Button size="sm" variant="outline" onClick={exportTrendJson}>
                  <Download size={14} className="mr-1" />
                  {t("adminNav.exportTrendJson")}
                </Button>
                <button
                  type="button"
                  className={`rounded-md border px-2 py-1 text-xs ${trendBucket === "day" ? "border-brand-primary text-brand-primary" : "border-border-light text-text-muted"}`}
                  onClick={() => setTrendBucket("day")}
                >
                  {t("reports.aiTrendDaily")}
                </button>
                <button
                  type="button"
                  className={`rounded-md border px-2 py-1 text-xs ${trendBucket === "month" ? "border-brand-primary text-brand-primary" : "border-border-light text-text-muted"}`}
                  onClick={() => setTrendBucket("month")}
                >
                  {t("reports.aiTrendMonthly")}
                </button>
              </div>
            }
          >
            {aiTrend.length ? (
              <div className="space-y-2">
                {aiTrend.map((point) => (
                  <div
                    key={point.bucket}
                    className="grid grid-cols-[90px_1fr_140px] items-center gap-3 rounded-md border border-border-light px-3 py-2 text-xs"
                  >
                    <span className="text-text-muted">{point.bucket}</span>
                    <div className="h-2 rounded-full bg-bg-tertiary">
                      <div
                        className="h-2 rounded-full bg-brand-primary"
                        style={{
                          width: `${Math.max(
                            3,
                            Math.round(
                              (point.total_cost_usd /
                                Math.max(
                                  ...aiTrend.map((x) => x.total_cost_usd),
                                  0.000001,
                                )) *
                                100,
                            ),
                          )}%`,
                        }}
                      />
                    </div>
                    <span className="text-right font-medium">
                      ${Number(point.total_cost_usd ?? 0).toFixed(6)}
                    </span>
                  </div>
                ))}
              </div>
            ) : (
              <p className="text-sm text-text-muted">
                {t("adminNav.aiNoData")}
              </p>
            )}
          </SectionCard>

          <SectionCard title={t("adminNav.aggregatedOnly")} icon={Activity}>
            <p className="mb-4 text-sm text-text-secondary">
              {t("adminNav.noTenantDrilldown")}
            </p>
            <ul className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
              {Object.entries(data.users_by_role).map(([role, count]) => (
                <li
                  key={role}
                  className="flex items-center justify-between rounded-lg border border-border-light px-3 py-2 text-sm"
                >
                  <span className="capitalize">{role.replace(/_/g, " ")}</span>
                  <span className="font-semibold">{count}</span>
                </li>
              ))}
            </ul>
          </SectionCard>
        </>
      ) : null}
      <ConfirmDialog
        open={confirmResetAllOpen}
        title={t("adminNav.aiUsageResetAllConfirmTitle")}
        description={`${t("adminNav.aiUsageResetAllConfirmBody")} (${aiUsageLive.length})`}
        confirmLabel={t("adminNav.aiUsageResetAll")}
        cancelLabel={t("common.cancel")}
        confirmVariant="danger"
        loading={resettingAll}
        onCancel={() => setConfirmResetAllOpen(false)}
        onConfirm={async () => {
          await handleResetAllVisibleUsage();
          setConfirmResetAllOpen(false);
        }}
      />
    </div>
  );
}
