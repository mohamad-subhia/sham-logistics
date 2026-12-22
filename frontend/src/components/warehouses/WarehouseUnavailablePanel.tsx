"use client";

import Link from "next/link";
import { CheckCircle2, Package, Warehouse } from "lucide-react";

import { Button } from "@/components/ui/Button";
import { useLanguage } from "@/context/LanguageContext";

interface WarehouseUnavailablePanelProps {
  showShipmentsLink?: boolean;
  compact?: boolean;
}

const CAPABILITY_KEYS = [
  "warehouse.cap.storageSites",
  "warehouse.cap.capacityTracking",
  "warehouse.cap.inboundOutbound",
  "warehouse.cap.handoffStatus",
] as const;

export function WarehouseUnavailablePanel({
  showShipmentsLink = true,
  compact = false,
}: WarehouseUnavailablePanelProps) {
  const { t } = useLanguage();

  return (
    <div
      className={
        compact
          ? "rounded-xl border border-border-light bg-bg-secondary/40 p-4"
          : "rounded-xl border border-border-light bg-bg-secondary/30 p-5"
      }
    >
      <div className="flex gap-3 sm:gap-4">
        <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-accent/10 text-accent">
          <Warehouse size={20} aria-hidden />
        </div>
        <div className="min-w-0 flex-1 space-y-3">
          <div>
            <h3 className="text-base font-semibold text-text-primary">
              {t("warehouse.unavailableTitle")}
            </h3>
            <p className="mt-1 text-sm text-text-secondary leading-relaxed">
              {t("warehouse.unavailableBody")}
            </p>
          </div>

          <div>
            <p className="mb-1.5 text-[10px] font-semibold uppercase tracking-wider text-text-muted">
              {t("warehouse.upcomingCapabilities")}
            </p>
            <ul className="grid gap-1 sm:grid-cols-2">
              {CAPABILITY_KEYS.map((key) => (
                <li
                  key={key}
                  className="flex items-center gap-1.5 text-xs text-text-secondary"
                >
                  <CheckCircle2
                    size={12}
                    className="shrink-0 text-accent/80"
                    aria-hidden
                  />
                  <span>{t(key)}</span>
                </li>
              ))}
            </ul>
          </div>

          {showShipmentsLink ? (
            <Link href="/dashboard/shipments">
              <Button variant="outline" size="sm">
                <Package size={14} />
                {t("warehouse.viewShipments")}
              </Button>
            </Link>
          ) : null}
        </div>
      </div>
    </div>
  );
}
