"use client";

import { useEffect, useState } from "react";
import { BarChart3, Download, Loader2 } from "lucide-react";
import Link from "next/link";
import { KpiCard } from "@/components/dashboard/KpiCard";
import { Button } from "@/components/ui/Button";
import { FormAlert } from "@/components/ui/FormAlert";
import { PageHeader } from "@/components/ui/PageHeader";
import { SectionCard } from "@/components/ui/SectionCard";
import { PermissionDenied } from "@/components/PermissionDenied";
import { useAuth } from "@/context/AuthContext";
import { useLanguage } from "@/context/LanguageContext";
import { getRoleRedirect } from "@/lib/auth";
import { analyticsApi } from "@/lib/api/analyticsApi";
import { downloadCsv, downloadJson } from "@/lib/exportUtils";
import { apiErrorFromUnknown } from "@/lib/utils";
import { userHasAllowedRole } from "@/lib/roleAccess";
import type { UserRole } from "@/types/index";

const REPORT_ROLES: UserRole[] = [
  "org_admin",
  "admin",
  "logistics_manager",
  "warehouse_manager",
  "manufacturer",
  "sales_manager",
];

export default function TenantReportsPage() {
  const { user } = useAuth();
  const { t } = useLanguage();
  const [aiTrendBucket, setAiTrendBucket] = useState<"day" | "month">("day");
  const [summary, setSummary] = useState<Record<string, unknown> | null>(null);
  const [revenue, setRevenue] = useState<Record<string, unknown> | null>(null);
  const [aiCostSummary, setAiCostSummary] = useState<Record<
    string,
    unknown
  > | null>(null);
  const [aiCostTrend, setAiCostTrend] = useState<Record<
    string,
    unknown
  > | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [exportToast, setExportToast] = useState<{
    tone: "success" | "error";
    message: string;
  } | null>(null);

  useEffect(() => {
    if (!exportToast) return;
    const timer = window.setTimeout(() => setExportToast(null), 3000);
    return () => window.clearTimeout(timer);
  }, [exportToast]);

  useEffect(() => {
    if (!user || !userHasAllowedRole(user.role, REPORT_ROLES)) return;
    let cancelled = false;
    (async () => {
      try {
        const [s, r, aiSummary, aiTrend] = await Promise.all([
          analyticsApi.getTenantReportsSummary(),
          analyticsApi.getTenantRevenue(),
          analyticsApi.getAICostSummary(),
          analyticsApi.getAICostTrend(30, aiTrendBucket),
        ]);
        if (!cancelled) {
          setSummary(s as Record<string, unknown>);
          setRevenue(r as Record<string, unknown>);
          setAiCostSummary(aiSummary as Record<string, unknown>);
          setAiCostTrend(aiTrend as Record<string, unknown>);
        }
      } catch (err) {
        if (!cancelled)
          setError(apiErrorFromUnknown(err, t("reports.loadFailed")));
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [user, t, aiTrendBucket]);

  if (!user) {
    return (
      <div className="flex min-h-[40vh] items-center justify-center text-text-muted">
        {t("common.loadingWorkspace")}
      </div>
    );
  }

  if (!userHasAllowedRole(user.role, REPORT_ROLES)) {
    return <PermissionDenied reason="role" homeHref={getRoleRedirect(user)} />;
  }
  const trendPoints = Array.isArray(aiCostTrend?.points)
    ? (aiCostTrend.points as Array<{
        bucket: string;
        total_cost_usd: number;
        analyses: number;
      }>)
    : [];
  const maxTrendCost = Math.max(
    0.000001,
    ...trendPoints.map((p) => Number(p.total_cost_usd ?? 0)),
  );

  const exportAiTrendCsv = () => {
    try {
      const rows: Array<Array<string | number>> = [
        ["bucket", "analyses", "total_cost_usd", "bucket_type", "period_days"],
        ...trendPoints.map((point) => [
          point.bucket,
          point.analyses,
          point.total_cost_usd,
          aiTrendBucket,
          30,
        ]),
      ];
      downloadCsv("tenant-ai-cost-trend.csv", rows);
      setExportToast({
        tone: "success",
        message: t("reports.exportSuccessCsv"),
      });
    } catch {
      setExportToast({ tone: "error", message: t("reports.exportFailed") });
    }
  };

  const exportAiTrendJson = () => {
    try {
      downloadJson("tenant-ai-cost-trend.json", {
        generated_at: new Date().toISOString(),
        bucket: aiTrendBucket,
        period_days: 30,
        points: trendPoints,
      });
      setExportToast({
        tone: "success",
        message: t("reports.exportSuccessJson"),
      });
    } catch {
      setExportToast({ tone: "error", message: t("reports.exportFailed") });
    }
  };

  return (
    <div className="mx-auto max-w-[1200px] space-y-6">
      <PageHeader
        eyebrow={t("reports.eyebrow")}
        eyebrowIcon={BarChart3}
        title={t("reports.title")}
        description={t("reports.desc")}
      />

      {error ? <FormAlert tone="error">{error}</FormAlert> : null}
      {exportToast ? (
        <FormAlert tone={exportToast.tone}>{exportToast.message}</FormAlert>
      ) : null}

      {loading ? (
        <div className="flex items-center gap-2 text-text-muted">
          <Loader2 size={18} className="animate-spin" />
          {t("common.loading")}
        </div>
      ) : (
        <>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <KpiCard
              label={t("reports.users")}
              value={Number(summary?.users_total ?? 0)}
              icon={BarChart3}
            />
            <KpiCard
              label={t("reports.shipments")}
              value={Number(summary?.total_shipments ?? 0)}
              icon={BarChart3}
            />
            <KpiCard
              label={t("reports.onTime")}
              value={`${Number(summary?.on_time_delivery_rate ?? 0).toFixed(1)}%`}
              icon={BarChart3}
            />
            <KpiCard
              label={t("reports.revenue")}
              value={Number(revenue?.total_revenue ?? 0).toFixed(2)}
              icon={BarChart3}
            />
          </div>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            <KpiCard
              label={t("reports.aiTotalCost")}
              value={Number(aiCostSummary?.total_cost_usd ?? 0).toFixed(6)}
              icon={BarChart3}
            />
            <KpiCard
              label={t("reports.aiAnalyses")}
              value={Number(aiCostSummary?.total_analyses ?? 0)}
              icon={BarChart3}
            />
            <KpiCard
              label={t("reports.aiTrendPoints")}
              value={
                Array.isArray(aiCostTrend?.points)
                  ? aiCostTrend?.points.length
                  : 0
              }
              icon={BarChart3}
            />
          </div>

          <SectionCard
            title={t("reports.aiTrendTitle")}
            icon={BarChart3}
            actions={
              <div className="flex items-center gap-2">
                <Button size="sm" variant="outline" onClick={exportAiTrendCsv}>
                  <Download size={14} className="mr-1" />
                  {t("reports.exportTrendCsv")}
                </Button>
                <Button size="sm" variant="outline" onClick={exportAiTrendJson}>
                  <Download size={14} className="mr-1" />
                  {t("reports.exportTrendJson")}
                </Button>
                <Button
                  size="sm"
                  variant={aiTrendBucket === "day" ? "primary" : "outline"}
                  onClick={() => setAiTrendBucket("day")}
                >
                  {t("reports.aiTrendDaily")}
                </Button>
                <Button
                  size="sm"
                  variant={aiTrendBucket === "month" ? "primary" : "outline"}
                  onClick={() => setAiTrendBucket("month")}
                >
                  {t("reports.aiTrendMonthly")}
                </Button>
              </div>
            }
          >
            {trendPoints.length === 0 ? (
              <p className="text-sm text-text-muted">
                {t("reports.aiTrendNoData")}
              </p>
            ) : (
              <div className="space-y-2">
                {trendPoints.map((point) => {
                  const cost = Number(point.total_cost_usd ?? 0);
                  const widthPct = Math.max(
                    3,
                    Math.round((cost / maxTrendCost) * 100),
                  );
                  return (
                    <div
                      key={point.bucket}
                      className="grid grid-cols-[110px_1fr_150px] items-center gap-3"
                    >
                      <div className="text-xs text-text-muted">
                        {point.bucket}
                      </div>
                      <div className="h-2 w-full rounded-full bg-bg-tertiary">
                        <div
                          className="h-2 rounded-full bg-brand-primary transition-all"
                          style={{ width: `${widthPct}%` }}
                        />
                      </div>
                      <div className="text-right text-xs text-text-secondary">
                        ${cost.toFixed(6)} · {point.analyses}{" "}
                        {t("reports.aiAnalyses")}
                      </div>
                    </div>
                  );
                })}
              </div>
            )}
          </SectionCard>

          <SectionCard title={t("reports.exports")} icon={Download}>
            <p className="mb-4 text-sm text-text-secondary">
              {t("reports.exportsDesc")}
            </p>
            <div className="flex flex-wrap gap-3">
              <Link href="/dashboard/audit">
                <Button variant="outline">{t("reports.auditExport")}</Button>
              </Link>
              <Link href="/dashboard/warehouses/analytics">
                <Button variant="outline">
                  {t("reports.warehouseAnalytics")}
                </Button>
              </Link>
            </div>
          </SectionCard>
        </>
      )}
    </div>
  );
}
