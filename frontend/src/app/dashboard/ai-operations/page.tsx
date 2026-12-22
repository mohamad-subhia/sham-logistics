"use client";

import dynamic from "next/dynamic";
import { useCallback, useEffect, useState } from "react";
import { motion } from "framer-motion";
import { RefreshCw, Radar } from "lucide-react";
import { useRouter } from "next/navigation";
import { PageHeader } from "@/components/ui/PageHeader";
import { Button } from "@/components/ui/Button";
import { OrgFleetOverviewPanel } from "@/components/dashboard/ai-operations/OrgFleetOverviewPanel";
import { OrgShipmentIntelPanel } from "@/components/dashboard/ai-operations/OrgShipmentIntelPanel";
import { OrgWarehouseOpsView } from "@/components/dashboard/ai-operations/OrgWarehouseOpsView";
import { useAuth } from "@/context/AuthContext";
import { useLanguage } from "@/context/LanguageContext";
import { operationsApi } from "@/lib/api/operationsApi";
import {
  canAccessOrgAiOperations,
  isOrgAiOperationsFullView,
  isOrgAiOperationsWarehouseOnly,
} from "@/lib/orgAiOperationsAccess";
import { apiErrorFromUnknown } from "@/lib/utils";
import type { LogisticsMapData } from "@/types/aiCommandCenter";
import type {
  OrgAiOperationsOverview,
  OrgShipmentIntelligence,
} from "@/types/orgAiOperations";

const LogisticsCommandMap = dynamic(
  () =>
    import("@/components/admin/ai-command-center/LogisticsCommandMap").then(
      (m) => m.LogisticsCommandMap,
    ),
  {
    ssr: false,
    loading: () => (
      <div className="min-h-[400px] animate-pulse rounded-2xl bg-bg-secondary/40" />
    ),
  },
);

const POLL_MS = 25_000;

export default function OrgAiOperationsPage() {
  const { user } = useAuth();
  const router = useRouter();
  const { t } = useLanguage();
  const fullView = isOrgAiOperationsFullView(user);
  const warehouseOnly = isOrgAiOperationsWarehouseOnly(user);

  const [overview, setOverview] = useState<OrgAiOperationsOverview | null>(
    null,
  );
  const [mapData, setMapData] = useState<LogisticsMapData | null>(null);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [detail, setDetail] = useState<OrgShipmentIntelligence | null>(null);
  const [loading, setLoading] = useState(true);
  const [detailLoading, setDetailLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (user && !canAccessOrgAiOperations(user)) {
      router.replace("/dashboard");
    }
  }, [user, router]);

  const load = useCallback(async () => {
    setError(null);
    try {
      const [ov, mp] = await Promise.all([
        operationsApi.getOrgAiOperationsOverview(),
        fullView
          ? operationsApi.getOrgAiOperationsMap()
          : Promise.resolve(null),
      ]);
      setOverview(ov as OrgAiOperationsOverview);
      if (mp) setMapData(mp as LogisticsMapData);
    } catch (err: unknown) {
      setError(apiErrorFromUnknown(err, t("orgOps.loadFailed")));
    } finally {
      setLoading(false);
    }
  }, [fullView, t]);

  useEffect(() => {
    if (!canAccessOrgAiOperations(user)) return;
    void load();
  }, [load, user]);

  useEffect(() => {
    if (!fullView) return;
    const id = window.setInterval(() => void load(), POLL_MS);
    return () => window.clearInterval(id);
  }, [load, fullView]);

  useEffect(() => {
    if (!selectedId || !fullView) {
      setDetail(null);
      return;
    }
    setDetailLoading(true);
    operationsApi
      .getOrgAiOperationsShipment(selectedId)
      .then((d) => setDetail(d as OrgShipmentIntelligence))
      .catch(() => setDetail(null))
      .finally(() => setDetailLoading(false));
  }, [selectedId, fullView]);

  if (!canAccessOrgAiOperations(user)) {
    return null;
  }

  return (
    <div className="relative min-h-[calc(100vh-6rem)]">
      <div aria-hidden className="pointer-events-none fixed inset-0 -z-10">
        <div className="absolute inset-0 bg-[radial-gradient(ellipse_at_15%_0%,rgba(52,211,153,0.1),transparent_50%)]" />
        <div className="absolute inset-0 bg-[radial-gradient(ellipse_at_85%_100%,rgba(200,169,81,0.07),transparent_55%)]" />
      </div>

      <PageHeader
        eyebrow={t("orgOps.eyebrow")}
        eyebrowIcon={Radar}
        title={t("orgOps.title")}
        description={t("orgOps.subtitle")}
        actions={
          <Button
            variant="outline"
            size="sm"
            onClick={() => void load()}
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

      {warehouseOnly && overview ? (
        <OrgWarehouseOpsView overview={overview} />
      ) : (
        <div className="grid grid-cols-1 gap-4 xl:grid-cols-12 xl:min-h-[640px]">
          <div className="xl:col-span-3">
            <OrgFleetOverviewPanel
              overview={overview}
              loading={loading && !overview}
              onSelectShipment={setSelectedId}
            />
          </div>

          <motion.div
            className="xl:col-span-6 flex flex-col min-h-[420px]"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
          >
            <p className="text-xs font-semibold uppercase tracking-wider text-text-muted mb-2 px-1">
              {t("orgOps.center.title")}
            </p>
            <LogisticsCommandMap
              points={mapData?.points ?? []}
              routes={mapData?.routes ?? []}
              selectedShipmentId={selectedId}
              onSelectShipment={setSelectedId}
              className="flex-1 min-h-[420px]"
            />
            {overview?.fleet ? (
              <div className="mt-3 rounded-xl border border-border-light/60 bg-bg-card/50 p-3 text-xs text-text-secondary">
                <p className="font-semibold text-text-primary mb-1">
                  {t("orgOps.fleetIntel")}
                </p>
                <p>
                  {t("orgOps.vehiclesActive")}: {overview.fleet.vehicles_active}{" "}
                  · {t("orgOps.vehiclesIdle")}: {overview.fleet.vehicles_idle} ·{" "}
                  {overview.fleet.optimization_hint}
                </p>
              </div>
            ) : null}
          </motion.div>

          <div className="xl:col-span-3">
            <OrgShipmentIntelPanel
              detail={detail}
              loading={detailLoading && !!selectedId}
            />
          </div>
        </div>
      )}
    </div>
  );
}
