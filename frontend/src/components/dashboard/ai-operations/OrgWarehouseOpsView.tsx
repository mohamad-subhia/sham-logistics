"use client";

import Link from "next/link";
import { Warehouse } from "lucide-react";
import { useLanguage } from "@/context/LanguageContext";
import type { OrgAiOperationsOverview } from "@/types/orgAiOperations";

interface OrgWarehouseOpsViewProps {
  overview: OrgAiOperationsOverview;
}

export function OrgWarehouseOpsView({ overview }: OrgWarehouseOpsViewProps) {
  const { t } = useLanguage();

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <div className="rounded-2xl border border-accent/25 bg-accent/5 p-6">
        <p className="text-[10px] uppercase tracking-wider text-accent">
          {t("orgOps.dailyBrief")}
        </p>
        <p className="mt-2 text-sm text-text-secondary leading-relaxed">
          {overview.daily_briefing}
        </p>
      </div>

      <div className="grid gap-4 sm:grid-cols-2">
        {overview.warehouses.map((wh) => (
          <div
            key={wh.warehouse_id}
            className="rounded-2xl border border-border-light bg-bg-card/60 p-4 backdrop-blur-xl"
          >
            <div className="flex items-center gap-2 mb-3">
              <Warehouse size={18} className="text-accent" />
              <h3 className="font-semibold">{wh.name}</h3>
            </div>
            <div className="h-2 rounded-full bg-bg-secondary overflow-hidden mb-3">
              <div
                className="h-full bg-accent transition-all"
                style={{ width: `${Math.min(100, wh.load_percent)}%` }}
              />
            </div>
            <dl className="grid grid-cols-2 gap-2 text-xs">
              <dt className="text-text-muted">{t("orgOps.load")}</dt>
              <dd>{wh.load_percent}%</dd>
              <dt className="text-text-muted">{t("orgOps.inbound")}</dt>
              <dd>{wh.inbound_today}</dd>
              <dt className="text-text-muted">{t("orgOps.outbound")}</dt>
              <dd>{wh.outbound_today}</dd>
              <dt className="text-text-muted">{t("orgOps.queue")}</dt>
              <dd>{wh.queue_length}</dd>
            </dl>
            {wh.ai_note ? (
              <p className="mt-3 text-xs text-accent">{wh.ai_note}</p>
            ) : null}
          </div>
        ))}
      </div>

      <Link
        href="/dashboard/warehouses/operations"
        className="inline-flex text-sm text-accent hover:underline"
      >
        {t("orgOps.openWarehouseOps")} →
      </Link>
    </div>
  );
}
