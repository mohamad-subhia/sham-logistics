"use client";

import Link from "next/link";
import { Bell, CheckCircle2, Package } from "lucide-react";

import { Button } from "@/components/ui/Button";
import { useLanguage } from "@/context/LanguageContext";

const FEATURE_KEYS = [
  "notifications.feature.deliveryHistory",
  "notifications.feature.channelBadges",
  "notifications.feature.failedTracking",
  "notifications.feature.shipmentLink",
] as const;

export function NotificationUnavailablePanel() {
  const { t } = useLanguage();

  return (
    <div className="rounded-xl border border-border-light bg-bg-secondary/30 p-5">
      <div className="flex gap-3 sm:gap-4">
        <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-accent/10 text-accent">
          <Bell size={20} aria-hidden />
        </div>
        <div className="min-w-0 flex-1 space-y-3">
          <div>
            <h3 className="text-base font-semibold text-text-primary">
              {t("notifications.unavailableTitle")}
            </h3>
            <p className="mt-1 text-sm text-text-secondary leading-relaxed">
              {t("notifications.unavailableBody")}
            </p>
          </div>

          <div>
            <p className="mb-1.5 text-[10px] font-semibold uppercase tracking-wider text-text-muted">
              {t("notifications.upcomingFeatures")}
            </p>
            <ul className="grid gap-1 sm:grid-cols-2">
              {FEATURE_KEYS.map((key) => (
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

          <Link href="/dashboard/shipments">
            <Button variant="outline" size="sm">
              <Package size={14} />
              {t("warehouse.viewShipments")}
            </Button>
          </Link>
        </div>
      </div>
    </div>
  );
}
