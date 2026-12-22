"use client";

/**
 * Full platform alerts page — filterable feed with auto-refresh for super-admin.
 */

import { useCallback, useEffect, useMemo, useState } from "react";
import { Bell, Loader2, RefreshCw } from "lucide-react";
import { PlatformAlertCard } from "@/components/admin/PlatformAlertCard";
import { Button } from "@/components/ui/Button";
import { PageHeader } from "@/components/ui/PageHeader";
import { useLanguage } from "@/context/LanguageContext";
import { adminApi } from "@/lib/api/adminApi";
import { alertCategoryLabel } from "@/lib/platformAlertPresentation";
import { apiErrorFromUnknown } from "@/lib/utils";
import type {
  PlatformAlertCategory,
  PlatformAlertItem,
} from "@/types/platformAlerts";

/**
 * Poll interval and category filter options.
 */
const POLL_MS = 60_000;
const CATEGORIES: Array<PlatformAlertCategory | "all"> = [
  "all",
  "high_risk_shipment",
  "urgent_shipment",
  "tenant_activation",
  "registration_lead",
  "failed_notification",
];

export default function AdminAlertsPage() {
  const { t } = useLanguage();
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [alerts, setAlerts] = useState<PlatformAlertItem[]>([]);
  const [filter, setFilter] = useState<PlatformAlertCategory | "all">("all");

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const data = await adminApi.getPlatformAlerts(50);
      setAlerts(data.alerts ?? []);
      setError(null);
    } catch (err: unknown) {
      setError(apiErrorFromUnknown(err, t("adminAlerts.loadFailed")));
    } finally {
      setLoading(false);
    }
  }, [t]);

  useEffect(() => {
    void load();
    const id = window.setInterval(() => void load(), POLL_MS);
    return () => window.clearInterval(id);
  }, [load]);

  // Client-side category filter over the fetched alert list.
  const filtered = useMemo(() => {
    if (filter === "all") return alerts;
    return alerts.filter((a) => a.category === filter);
  }, [alerts, filter]);

  const counts = useMemo(() => {
    const map: Record<string, number> = { all: alerts.length };
    for (const a of alerts) {
      map[a.category] = (map[a.category] ?? 0) + 1;
    }
    return map;
  }, [alerts]);

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow={t("adminNav.platform")}
        eyebrowIcon={Bell}
        title={t("adminAlerts.pageTitle")}
        description={t("adminAlerts.pageDescription")}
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
        <div className="rounded-xl border border-status-danger/30 bg-status-danger/10 px-4 py-3 text-sm text-status-danger">
          {error}
        </div>
      ) : null}

      <div className="flex flex-wrap gap-2">
        {CATEGORIES.map((cat) => {
          const active = filter === cat;
          const label =
            cat === "all"
              ? t("adminAlerts.filter.all")
              : alertCategoryLabel(cat, t);
          const count = counts[cat] ?? 0;
          return (
            <button
              key={cat}
              type="button"
              onClick={() => setFilter(cat)}
              className={`rounded-full border px-3 py-1.5 text-xs font-semibold transition-colors ${
                active
                  ? "border-accent bg-accent/15 text-accent"
                  : "border-border-light bg-bg-card text-text-secondary hover:border-accent/40 hover:text-accent"
              }`}
            >
              {label}
              {count > 0 ? (
                <span className="ms-1 opacity-80">({count})</span>
              ) : null}
            </button>
          );
        })}
      </div>

      {loading && alerts.length === 0 ? (
        <div className="flex items-center justify-center gap-2 py-16 text-text-secondary">
          <Loader2 size={20} className="animate-spin" />
          {t("common.loading")}
        </div>
      ) : filtered.length === 0 ? (
        <div className="rounded-xl border border-dashed border-border-light bg-bg-card px-6 py-14 text-center text-sm text-text-secondary">
          {t("adminAlerts.empty")}
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-3 lg:grid-cols-2">
          {filtered.map((item) => (
            <PlatformAlertCard
              key={item.id}
              alert={item}
              onResolved={() => void load()}
            />
          ))}
        </div>
      )}
    </div>
  );
}
