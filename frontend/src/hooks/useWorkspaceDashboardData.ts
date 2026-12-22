"use client";

import { useCallback, useEffect, useState } from "react";
import { apiClient } from "@/lib/api";
import { computeOverviewFromShipments } from "@/lib/dashboardMetrics";
import type { TenantDashboardAudience } from "@/lib/roleAccess";
import type { Shipment } from "@/types/index";
import { apiErrorFromUnknown } from "@/lib/utils";

export interface AnalyticsOverview {
  total_shipments?: number;
  delivered_shipments?: number;
  in_transit_shipments?: number;
  active_shipments?: number;
  delayed_shipments?: number;
  on_time_delivery_rate?: number;
  average_ai_risk_score?: number;
  total_revenue?: number;
}

export interface VolumePoint {
  date: string;
  shipments: number;
  delivered: number;
}

function seedVolume(locale: string): VolumePoint[] {
  const seed: VolumePoint[] = [];
  const today = new Date();
  for (let i = 13; i >= 0; i--) {
    const d = new Date(today);
    d.setDate(d.getDate() - i);
    seed.push({
      date: d.toLocaleDateString(locale, { month: "short", day: "numeric" }),
      shipments: 0,
      delivered: 0,
    });
  }
  return seed;
}

function normalizeMemberList(raw: unknown): unknown[] {
  if (Array.isArray(raw)) return raw;
  if (
    raw &&
    typeof raw === "object" &&
    Array.isArray((raw as { items?: unknown[] }).items)
  ) {
    return (raw as { items: unknown[] }).items;
  }
  return [];
}

export function useWorkspaceDashboardData(
  audience: TenantDashboardAudience,
  locale: string,
  t: (key: string, fallback?: string) => string,
) {
  const [overview, setOverview] = useState<AnalyticsOverview | null>(null);
  const [shipments, setShipments] = useState<Shipment[]>([]);
  const [volume, setVolume] = useState<VolumePoint[]>(() => seedVolume(locale));
  const [tenant, setTenant] = useState<Record<string, unknown> | null>(null);
  const [subscription, setSubscription] = useState<Record<
    string,
    unknown
  > | null>(null);
  const [usage, setUsage] = useState<Record<string, unknown> | null>(null);
  const [membersCount, setMembersCount] = useState<number | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [partialFailure, setPartialFailure] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    setPartialFailure(false);
    setVolume(seedVolume(locale));

    if (audience === "tenant_customer") {
      try {
        const shipRes = await apiClient.listShipments({ skip: 0, limit: 30 });

        if (shipRes) {
          const v = shipRes as { items?: Shipment[]; data?: Shipment[] };
          const items = v?.items ?? v?.data ?? [];
          const list = Array.isArray(items) ? items : [];
          setShipments(list);
          setOverview(computeOverviewFromShipments(list));
        } else {
          setShipments([]);
          setOverview(computeOverviewFromShipments([]));
        }
      } catch (err: unknown) {
        setError(apiErrorFromUnknown(err, t("dashboard.error")));
        setShipments([]);
        setOverview(null);
      } finally {
        setLoading(false);
      }
      return;
    }

    try {
      const core = await Promise.allSettled([
        apiClient.getAnalyticsOverview(),
        apiClient.listShipments({ skip: 0, limit: 40 }),
        apiClient.getShipmentVolume("14d"),
      ]);

      const failedCore = core.filter((r) => r.status === "rejected").length;
      if (failedCore === 3) {
        setError(t("dashboard.error"));
      } else if (failedCore > 0) {
        setPartialFailure(true);
      }

      if (core[0].status === "fulfilled" && core[0].value) {
        setOverview((core[0].value as AnalyticsOverview) || {});
      }
      if (core[1].status === "fulfilled" && core[1].value) {
        const v = core[1].value as { items?: Shipment[]; data?: Shipment[] };
        setShipments(v?.items ?? v?.data ?? []);
      }
      if (core[2].status === "fulfilled" && Array.isArray(core[2].value)) {
        const pts = (core[2].value as Record<string, unknown>[]).map((p) => ({
          date: new Date(String(p.date)).toLocaleDateString(locale, {
            month: "short",
            day: "numeric",
          }),
          shipments: Number(p.shipments ?? p.count ?? 0),
          delivered: Number(p.delivered ?? 0),
        }));
        if (pts.length > 0) setVolume(pts);
      }

      if (audience === "org_admin") {
        const extra = await Promise.allSettled([
          apiClient.getMyTenant(),
          apiClient.listTenantMembers(),
          apiClient.getSubscription(),
          apiClient.getUsageMetrics(),
        ]);

        if (
          extra[0].status === "fulfilled" &&
          extra[0].value &&
          typeof extra[0].value === "object"
        ) {
          setTenant(extra[0].value as Record<string, unknown>);
        }
        if (extra[1].status === "fulfilled") {
          const list = normalizeMemberList(extra[1].value);
          setMembersCount(list.length);
        }
        if (
          extra[2].status === "fulfilled" &&
          extra[2].value &&
          typeof extra[2].value === "object"
        ) {
          setSubscription(extra[2].value as unknown as Record<string, unknown>);
        }
        if (
          extra[3].status === "fulfilled" &&
          extra[3].value &&
          typeof extra[3].value === "object"
        ) {
          setUsage(extra[3].value as unknown as Record<string, unknown>);
        }
      } else {
        setTenant(null);
        setSubscription(null);
        setUsage(null);
        setMembersCount(null);
      }
    } catch (err: unknown) {
      setError(apiErrorFromUnknown(err, t("dashboard.loadError")));
    } finally {
      setLoading(false);
    }
  }, [audience, locale, t]);

  useEffect(() => {
    void load();
  }, [load]);

  return {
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
    refetch: load,
  };
}
