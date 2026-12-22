"use client";

/**
 * AI command center — fleet map, risk overview, per-shipment intelligence (super-admin).
 */

import dynamic from "next/dynamic";
import { useCallback, useEffect, useMemo, useState } from "react";
import { useSearchParams } from "next/navigation";
import { RefreshCw, Radar } from "lucide-react";
import { motion } from "framer-motion";
import { PageHeader } from "@/components/ui/PageHeader";
import { Button } from "@/components/ui/Button";
import { PlatformOverviewPanel } from "@/components/admin/ai-command-center/PlatformOverviewPanel";
import { ShipmentIntelligencePanel } from "@/components/admin/ai-command-center/ShipmentIntelligencePanel";
import { ShipmentAnalysisModal } from "@/components/admin/ai-command-center/ShipmentAnalysisModal";
import { useLanguage } from "@/context/LanguageContext";
import { adminApi } from "@/lib/api/adminApi";
import { apiErrorFromUnknown } from "@/lib/utils";
import type {
  AiCommandCenterOverview,
  LogisticsMapData,
  ShipmentIntelligence,
  TopRiskShipment,
} from "@/types/aiCommandCenter";

const LogisticsCommandMap = dynamic(
  () =>
    import("@/components/admin/ai-command-center/LogisticsCommandMap").then(
      (m) => m.LogisticsCommandMap,
    ),
  { ssr: false, loading: () => <CommandMapSkeleton /> },
);

const POLL_MS = 25_000;

export default function AiCommandCenterPage() {
  const { t } = useLanguage();
  const searchParams = useSearchParams();
  const [tenantFilter, setTenantFilter] = useState("");
  const [overview, setOverview] = useState<AiCommandCenterOverview | null>(
    null,
  );
  const [mapData, setMapData] = useState<LogisticsMapData | null>(null);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [detail, setDetail] = useState<ShipmentIntelligence | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [modalOpen, setModalOpen] = useState(false);
  const [modalPreview, setModalPreview] = useState<TopRiskShipment | null>(
    null,
  );

  const tenants = useMemo(() => {
    const rows = overview?.tenant_comparison ?? [];
    return rows.map((r) => ({ id: r.tenant_id, name: r.tenant_name }));
  }, [overview]);

  const loadOverview = useCallback(async () => {
    const tid = tenantFilter || undefined;
    const [ov, mp] = await Promise.all([
      adminApi.getAiCommandCenterOverview(tid),
      adminApi.getAiCommandCenterMap(tid),
    ]);
    setOverview(ov as AiCommandCenterOverview);
    setMapData(mp as LogisticsMapData);
  }, [tenantFilter]);

  const refresh = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      await loadOverview();
    } catch (err: unknown) {
      setError(apiErrorFromUnknown(err, t("adminAi.loadFailed")));
    } finally {
      setLoading(false);
    }
  }, [loadOverview, t]);

  const loadDetail = useCallback(async (shipmentId: string) => {
    setDetailLoading(true);
    try {
      const d = await adminApi.getAiCommandCenterShipment(shipmentId);
      setDetail(d as ShipmentIntelligence);
    } catch {
      setDetail(null);
    } finally {
      setDetailLoading(false);
    }
  }, []);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  useEffect(() => {
    const id = window.setInterval(() => void loadOverview(), POLL_MS);
    return () => window.clearInterval(id);
  }, [loadOverview]);

  useEffect(() => {
    const sid = searchParams.get("shipment");
    if (sid) setSelectedId(sid);
  }, [searchParams]);

  useEffect(() => {
    if (!selectedId) {
      setDetail(null);
      return;
    }
    void loadDetail(selectedId);
  }, [selectedId, loadDetail]);

  function handleSelectShipment(id: string) {
    setSelectedId(id);
  }

  function handleOpenAnalysis(item: TopRiskShipment) {
    setModalPreview(item);
    setModalOpen(true);
    setSelectedId(item.shipment_id);
  }

  return (
    <div className="relative min-h-[calc(100vh-6rem)]">
      <div
        aria-hidden
        className="pointer-events-none fixed inset-0 -z-10 overflow-hidden"
      >
        <div className="absolute inset-0 bg-[radial-gradient(ellipse_at_20%_0%,rgba(52,211,153,0.12),transparent_50%)]" />
        <div className="absolute inset-0 bg-[radial-gradient(ellipse_at_80%_100%,rgba(200,169,81,0.08),transparent_55%)]" />
        {[...Array(24)].map((_, i) => (
          <motion.span
            key={i}
            aria-hidden
            className="absolute h-1 w-1 rounded-full bg-accent/30"
            style={{
              left: `${(i * 41) % 100}%`,
              top: `${(i * 29) % 100}%`,
            }}
            animate={{ opacity: [0.2, 0.8, 0.2], y: [0, -12, 0] }}
            transition={{
              duration: 4 + (i % 5),
              repeat: Infinity,
              delay: i * 0.15,
            }}
          />
        ))}
      </div>

      <PageHeader
        eyebrow={t("adminAi.eyebrow")}
        eyebrowIcon={Radar}
        title={t("adminAi.title")}
        description={t("adminAi.subtitle")}
        actions={
          <Button
            variant="outline"
            size="sm"
            onClick={() => void refresh()}
            isLoading={loading}
          >
            <RefreshCw size={14} /> {t("common.refresh")}
          </Button>
        }
      />

      {error ? (
        <div className="mb-4 rounded-xl border border-status-danger/30 bg-status-danger/10 px-4 py-3 text-sm text-status-danger">
          {error}
        </div>
      ) : null}

      <div className="grid grid-cols-1 gap-4 xl:grid-cols-12 xl:gap-5 min-h-[560px]">
        <div className="xl:col-span-3 xl:min-h-[640px]">
          <PlatformOverviewPanel
            overview={overview}
            tenantFilter={tenantFilter}
            tenants={tenants}
            onTenantFilter={setTenantFilter}
            onSelectShipment={handleSelectShipment}
            onOpenAnalysis={handleOpenAnalysis}
            loading={loading && !overview}
          />
        </div>

        <motion.div
          initial={{ opacity: 0, scale: 0.98 }}
          animate={{ opacity: 1, scale: 1 }}
          className="xl:col-span-6 flex flex-col gap-3 min-h-[420px] xl:min-h-[640px]"
        >
          <div className="flex flex-wrap items-center justify-between gap-2 px-1">
            <p className="text-xs font-semibold uppercase tracking-wider text-text-muted">
              {t("adminAi.center.title")}
            </p>
            <span className="text-[10px] text-text-muted font-mono">
              {mapData?.total_shipments ?? 0} {t("adminAi.center.live")} ·{" "}
              {mapData?.generated_at
                ? new Date(mapData.generated_at).toLocaleTimeString()
                : "—"}
            </span>
          </div>
          <LogisticsCommandMap
            points={mapData?.points ?? []}
            routes={mapData?.routes ?? []}
            selectedShipmentId={selectedId}
            onSelectShipment={handleSelectShipment}
            className="flex-1 min-h-[420px]"
          />
          {overview?.tenant_comparison &&
          overview.tenant_comparison.length > 1 ? (
            <div className="-mt-1 rounded-xl border border-border-light bg-bg-card p-3 shadow-sm overflow-x-auto dark:border-border-light/60 dark:bg-bg-card/50 dark:backdrop-blur-md">
              <p className="text-[10px] font-semibold uppercase tracking-wider text-text-secondary mb-2">
                {t("adminAi.tenantCompare")}
              </p>
              <table className="w-full text-[11px]">
                <thead>
                  <tr className="text-text-secondary text-start">
                    <th className="pb-1 pe-2">{t("adminAi.tenantCol")}</th>
                    <th className="pb-1 pe-2">{t("adminAi.kpi.active")}</th>
                    <th className="pb-1 pe-2">{t("adminAi.cost")}</th>
                    <th className="pb-1">{t("adminAi.risk")}</th>
                  </tr>
                </thead>
                <tbody>
                  {overview.tenant_comparison.slice(0, 6).map((row) => (
                    <tr
                      key={row.tenant_id}
                      className="border-t border-border-light text-text-primary"
                    >
                      <td className="py-1.5 pe-2 font-semibold">
                        {row.tenant_name}
                      </td>
                      <td className="py-1.5 pe-2 tabular-nums">
                        {row.active_shipments}
                      </td>
                      <td className="py-1.5 pe-2 tabular-nums">
                        ${row.total_cost_usd.toFixed(3)}
                      </td>
                      <td className="py-1.5 tabular-nums">
                        {(row.avg_risk_score * 100).toFixed(0)}%
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : null}
        </motion.div>

        <div className="xl:col-span-3 xl:min-h-[640px]">
          <ShipmentIntelligencePanel
            detail={detail}
            loading={detailLoading && !!selectedId}
          />
        </div>
      </div>

      <ShipmentAnalysisModal
        open={modalOpen}
        preview={modalPreview}
        detail={detail}
        onClose={() => setModalOpen(false)}
      />
    </div>
  );
}

function CommandMapSkeleton() {
  return (
    <div className="min-h-[420px] w-full animate-pulse rounded-2xl border border-white/10 bg-bg-secondary/40" />
  );
}
