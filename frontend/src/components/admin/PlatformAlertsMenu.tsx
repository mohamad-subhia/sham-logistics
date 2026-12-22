"use client";

/**
 * Topbar bell dropdown — preview of platform alerts with polling and quick links.
 */

import Link from "next/link";
import { useCallback, useEffect, useRef, useState } from "react";
import { Bell, Loader2 } from "lucide-react";
import { PlatformAlertCard } from "@/components/admin/PlatformAlertCard";
import { useLanguage } from "@/context/LanguageContext";
import { adminApi } from "@/lib/api/adminApi";
import { apiErrorFromUnknown } from "@/lib/utils";
import type { PlatformAlertItem } from "@/types/platformAlerts";

/**
 * Refresh cadence and max items shown in the dropdown.
 */
const POLL_MS = 60_000;
const PREVIEW_LIMIT = 6;

export function PlatformAlertsMenu() {
  const { t } = useLanguage();
  const [open, setOpen] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [count, setCount] = useState(0);
  const [alerts, setAlerts] = useState<PlatformAlertItem[]>([]);
  const rootRef = useRef<HTMLDivElement>(null);

  const load = useCallback(async () => {
    try {
      const data = await adminApi.getPlatformAlerts(PREVIEW_LIMIT);
      setAlerts(data.alerts ?? []);
      setCount(data.unread_count ?? 0);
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

  // Close dropdown when clicking outside the bell menu root.
  useEffect(() => {
    if (!open) return;
    function onDocClick(e: MouseEvent) {
      if (rootRef.current && !rootRef.current.contains(e.target as Node)) {
        setOpen(false);
      }
    }
    document.addEventListener("mousedown", onDocClick);
    return () => document.removeEventListener("mousedown", onDocClick);
  }, [open]);

  const bellClassName =
    "relative inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-lg border border-border-light bg-bg-secondary text-text-secondary transition-colors hover:border-accent hover:text-accent";

  return (
    <div className="relative" ref={rootRef}>
      <button
        type="button"
        onClick={() => {
          setOpen((v) => !v);
          if (!open) void load();
        }}
        className={bellClassName}
        aria-label={t("topbar.notifications")}
        aria-expanded={open}
      >
        <Bell size={16} />
        {count > 0 ? (
          <span className="absolute -top-1 -end-1 flex h-4 min-w-4 items-center justify-center rounded-full bg-status-danger px-1 text-[9px] font-bold text-white">
            {count > 9 ? "9+" : count}
          </span>
        ) : null}
      </button>

      {open ? (
        <div className="absolute end-0 z-50 mt-2 w-[min(100vw-1.5rem,24rem)] overflow-hidden rounded-xl border border-border-light bg-bg-card shadow-elevated">
          <div className="border-b border-border-light px-3 py-3">
            <p className="text-sm font-semibold text-text-primary">
              {t("adminAlerts.title")}
            </p>
            <p className="mt-1 text-[11px] leading-relaxed text-text-secondary">
              {t("adminAlerts.subtitle")}
            </p>
          </div>

          <div className="max-h-[min(60vh,22rem)] overflow-y-auto p-2 space-y-2">
            {loading ? (
              <div className="flex items-center justify-center gap-2 py-8 text-text-secondary">
                <Loader2 size={16} className="animate-spin" />
                <span className="text-sm">{t("common.loading")}</span>
              </div>
            ) : error ? (
              <p className="px-2 py-6 text-center text-sm text-status-danger">
                {error}
              </p>
            ) : alerts.length === 0 ? (
              <p className="px-2 py-8 text-center text-sm text-text-secondary">
                {t("adminAlerts.empty")}
              </p>
            ) : (
              alerts.map((item) => (
                <PlatformAlertCard
                  key={item.id}
                  alert={item}
                  compact
                  onAction={() => setOpen(false)}
                  onResolved={() => void load()}
                />
              ))
            )}
          </div>

          <div className="border-t border-border-light px-3 py-2.5 flex flex-wrap items-center justify-between gap-2">
            <Link
              href="/admin/alerts"
              onClick={() => setOpen(false)}
              className="text-xs font-semibold text-accent hover:underline"
            >
              {t("adminAlerts.viewAll")}
            </Link>
            <Link
              href="/admin/ai-command-center"
              onClick={() => setOpen(false)}
              className="text-[11px] font-medium text-text-secondary hover:text-accent"
            >
              {t("adminAlerts.openCommandCenter")}
            </Link>
          </div>
        </div>
      ) : null}
    </div>
  );
}
