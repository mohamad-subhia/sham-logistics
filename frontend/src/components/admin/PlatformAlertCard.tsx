"use client";

/**
 * Single platform alert card — localized copy, severity styling, and actionable CTAs.
 */

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { ArrowLeft, ArrowRight, Loader2 } from "lucide-react";
import { Button } from "@/components/ui/Button";
import { useLanguage } from "@/context/LanguageContext";
import { salesCrmApi } from "@/lib/api/salesCrmApi";
import {
  alertActionLabel,
  alertCategoryLabel,
  alertSeverityLabel,
  alertMessage,
  alertTitle,
  severityBadgeClass,
  severityDotClass,
} from "@/lib/platformAlertPresentation";
import { apiErrorFromUnknown, formatDate } from "@/lib/utils";
import type { PlatformAlertItem } from "@/types/platformAlerts";

interface PlatformAlertCardProps {
  alert: PlatformAlertItem;
  compact?: boolean;
  onAction?: () => void;
  onResolved?: () => void;
}

export function PlatformAlertCard({
  alert,
  compact = false,
  onAction,
  onResolved,
}: PlatformAlertCardProps) {
  const router = useRouter();
  const { t, language } = useLanguage();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const Arrow = language === "ar" ? ArrowLeft : ArrowRight;

  const canQuickApprove =
    alert.action === "approve_tenant" && alert.lead_id && !compact;

  // Inline tenant approval without leaving the alerts page (registration leads).
  async function handleQuickApprove() {
    if (!alert.lead_id) return;
    setBusy(true);
    setError(null);
    try {
      await salesCrmApi.approveTenant(alert.lead_id);
      onResolved?.();
    } catch (err: unknown) {
      setError(apiErrorFromUnknown(err, t("adminAlerts.approveFailed")));
    } finally {
      setBusy(false);
    }
  }

  function handlePrimary() {
    onAction?.();
    router.push(alert.href);
  }

  return (
    <article
      className={`rounded-xl border border-border-light bg-bg-card transition-shadow hover:shadow-sm dark:border-border-light/80 ${
        compact ? "p-2.5" : "p-4"
      }`}
    >
      <div className="flex gap-3">
        <span
          className={`mt-1.5 h-2.5 w-2.5 shrink-0 rounded-full ${severityDotClass(alert.severity)}`}
          aria-hidden
        />
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2 mb-1">
            <span
              className={`inline-flex rounded-full border px-2 py-0.5 text-[10px] font-semibold ${severityBadgeClass(alert.severity)}`}
            >
              {alertSeverityLabel(alert.severity, t)}
            </span>
            <span className="text-[10px] font-medium text-text-secondary">
              {alertCategoryLabel(alert.category, t)}
            </span>
            {alert.created_at ? (
              <span className="text-[10px] text-text-muted ms-auto">
                {formatDate(alert.created_at, "short", language)}
              </span>
            ) : null}
          </div>

          <h3
            className={`font-semibold text-text-primary ${compact ? "text-sm" : "text-base"}`}
          >
            {alertTitle(alert, t)}
          </h3>
          <p
            className={`mt-0.5 text-text-secondary leading-snug ${compact ? "text-[11px]" : "text-sm"}`}
          >
            {alertMessage(alert, t)}
          </p>
          {alert.tenant_name ? (
            <p className="mt-1 text-[11px] font-medium text-text-secondary">
              {alert.tenant_name}
            </p>
          ) : null}

          {error ? (
            <p className="mt-2 text-xs text-status-danger">{error}</p>
          ) : null}

          {!compact ? (
            <div className="mt-3 flex flex-wrap gap-2">
              <Button type="button" size="sm" onClick={handlePrimary}>
                {alertActionLabel(alert.action, t)}
                <Arrow size={14} />
              </Button>
              {canQuickApprove ? (
                <Button
                  type="button"
                  size="sm"
                  variant="secondary"
                  onClick={() => void handleQuickApprove()}
                  disabled={busy}
                >
                  {busy ? <Loader2 size={14} className="animate-spin" /> : null}
                  {t("adminAlerts.quickApprove")}
                </Button>
              ) : null}
              {alert.lead_id && alert.action !== "approve_tenant" ? (
                <Link
                  href={`/admin/crm/leads/${alert.lead_id}`}
                  onClick={onAction}
                  className="inline-flex items-center rounded-lg border border-border-light px-3 py-1.5 text-xs font-semibold text-text-secondary hover:border-accent hover:text-accent"
                >
                  {t("adminAlerts.openLead")}
                </Link>
              ) : null}
            </div>
          ) : (
            <Link
              href={alert.href}
              onClick={onAction}
              className="mt-2 inline-flex text-[11px] font-semibold text-accent hover:underline"
            >
              {alertActionLabel(alert.action, t)}
            </Link>
          )}
        </div>
      </div>
    </article>
  );
}
