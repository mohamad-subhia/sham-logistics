"use client";

import { useEffect, useState } from "react";
import { useParams } from "next/navigation";
import Link from "next/link";
import { ArrowLeft, Package, Warehouse } from "lucide-react";
import { Badge } from "@/components/ui/Badge";
import { PermissionDenied } from "@/components/PermissionDenied";
import { PageHeader } from "@/components/ui/PageHeader";
import { SectionCard } from "@/components/ui/SectionCard";
import { FormAlert } from "@/components/ui/FormAlert";
import { useAuth } from "@/context/AuthContext";
import { useLanguage } from "@/context/LanguageContext";
import { getRoleRedirect } from "@/lib/auth";
import {
  warehouseOpsApi,
  type WarehouseAnalytics,
  type WarehouseShipmentRow,
} from "@/lib/api/warehouseOpsApi";
import { canAccessWarehouseOps } from "@/lib/warehouseOpsPermissions";
import { apiErrorFromUnknown } from "@/lib/utils";

export default function WarehouseDetailPage() {
  const params = useParams();
  const id = String(params.id ?? "");
  const { user } = useAuth();
  const { t, language } = useLanguage();
  const [analytics, setAnalytics] = useState<WarehouseAnalytics | null>(null);
  const [inbound, setInbound] = useState<WarehouseShipmentRow[]>([]);
  const [outbound, setOutbound] = useState<WarehouseShipmentRow[]>([]);
  const [error, setError] = useState<string | null>(null);
  const backChev = language === "ar" ? "rotate-180" : "";

  useEffect(() => {
    if (!id) return;
    let cancelled = false;
    (async () => {
      try {
        const [a, inb, out] = await Promise.all([
          warehouseOpsApi.getWarehouseAnalytics(id),
          warehouseOpsApi.listWarehouseShipments(id, "inbound"),
          warehouseOpsApi.listWarehouseShipments(id, "outbound"),
        ]);
        if (!cancelled) {
          setAnalytics(a);
          setInbound(inb);
          setOutbound(out);
        }
      } catch (err) {
        if (!cancelled)
          setError(apiErrorFromUnknown(err, t("warehouse.loadFailed")));
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [id, t]);

  if (!user) {
    return (
      <div className="flex min-h-[40vh] items-center justify-center text-text-muted">
        {t("common.loadingWorkspace")}
      </div>
    );
  }

  if (!canAccessWarehouseOps(user)) {
    return <PermissionDenied reason="role" homeHref={getRoleRedirect(user)} />;
  }

  return (
    <div className="mx-auto max-w-[1400px] space-y-6">
      <Link
        href="/dashboard/warehouses"
        className="inline-flex items-center gap-1 text-sm text-text-muted hover:text-accent"
      >
        <ArrowLeft size={14} className={backChev} />
        {t("warehouseOps.backToWarehouses")}
      </Link>

      <PageHeader
        eyebrow={t("warehouse.eyebrow")}
        eyebrowIcon={Warehouse}
        title={analytics?.name ?? t("warehouse.title")}
        description={t("warehouseOps.detailDesc")}
      />

      {error ? <FormAlert tone="danger">{error}</FormAlert> : null}

      {analytics ? (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {[
            { label: t("warehouseOps.inbound"), value: analytics.inbound },
            { label: t("warehouseOps.outbound"), value: analytics.outbound },
            { label: t("warehouseOps.delayed"), value: analytics.delayed },
            {
              label: t("warehouseOps.activity"),
              value: analytics.activity_count,
            },
          ].map((kpi) => (
            <div
              key={kpi.label}
              className="rounded-xl border border-border-light bg-bg-card p-4"
            >
              <div className="text-xs text-text-muted">{kpi.label}</div>
              <div className="mt-1 text-2xl font-bold">{kpi.value}</div>
            </div>
          ))}
        </div>
      ) : null}

      <div className="grid gap-6 lg:grid-cols-2">
        <SectionCard title={t("warehouseOps.inbound")} icon={Package}>
          <ShipmentList rows={inbound} empty={t("warehouseOps.noShipments")} />
        </SectionCard>
        <SectionCard
          title={t("warehouseOps.outbound")}
          icon={Package}
          tone="accent"
        >
          <ShipmentList rows={outbound} empty={t("warehouseOps.noShipments")} />
        </SectionCard>
      </div>
    </div>
  );
}

function ShipmentList({
  rows,
  empty,
}: {
  rows: WarehouseShipmentRow[];
  empty: string;
}) {
  if (rows.length === 0) {
    return <p className="py-6 text-center text-sm text-text-muted">{empty}</p>;
  }
  return (
    <ul className="divide-y divide-border-light">
      {rows.map((s) => (
        <li
          key={s.id}
          className="flex flex-wrap items-center justify-between gap-2 py-3 text-sm"
        >
          <div>
            <div className="font-mono font-medium">{s.tracking_number}</div>
            <div className="text-text-muted">{s.description}</div>
          </div>
          <div className="flex items-center gap-2">
            {s.is_urgent ? <Badge variant="warning">!</Badge> : null}
            <Badge>{s.status}</Badge>
          </div>
        </li>
      ))}
    </ul>
  );
}
