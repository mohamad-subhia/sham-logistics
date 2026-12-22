"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { Loader2, RefreshCw, RotateCcw } from "lucide-react";

import { FormAlert } from "@/components/ui/FormAlert";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { useLanguage } from "@/context/LanguageContext";
import {
  NOTIFICATION_RETRY_AVAILABLE,
  notificationApi,
  type NotificationDto,
} from "@/lib/api/notificationApi";
import {
  channelLabel,
  channelTone,
  sanitizeNotificationError,
  statusLabel,
  statusTone,
  type BadgeTone,
} from "@/lib/notificationDisplay";
import { formatDate, apiErrorFromUnknown } from "@/lib/utils";

interface NotificationsTableProps {
  readOnly?: boolean;
  allowRetry?: boolean;
}

export function NotificationsTable({
  readOnly = false,
  allowRetry = false,
}: NotificationsTableProps) {
  const { t, language } = useLanguage();
  const locale = language === "en" ? "en-US" : "ar-SY";
  const [rows, setRows] = useState<NotificationDto[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);
  const [retryingId, setRetryingId] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await notificationApi.listNotifications({ limit: 50 });
      setRows(data.items ?? []);
    } catch {
      setError(t("notifications.loadFailed"));
      setRows([]);
    } finally {
      setLoading(false);
    }
  }, [t]);

  useEffect(() => {
    void load();
  }, [load]);

  async function handleRetry(id: string) {
    if (!NOTIFICATION_RETRY_AVAILABLE || !allowRetry || readOnly || retryingId)
      return;
    setRetryingId(id);
    setError(null);
    setSuccess(null);
    try {
      await notificationApi.retryNotification(id);
      setSuccess(t("notifications.retrySent"));
      await load();
    } catch (err: unknown) {
      setError(apiErrorFromUnknown(err, t("notifications.retryFailed")));
    } finally {
      setRetryingId(null);
    }
  }

  if (loading) {
    return (
      <div className="flex min-h-[24vh] items-center justify-center gap-2 text-text-muted">
        <Loader2 size={18} className="animate-spin" />
        {t("common.loading")}
      </div>
    );
  }

  const showActionsColumn =
    allowRetry &&
    NOTIFICATION_RETRY_AVAILABLE &&
    rows.some((row) => (row.status || "").toLowerCase() === "failed");

  return (
    <div className="space-y-3">
      {success ? <FormAlert tone="success">{success}</FormAlert> : null}
      {error ? (
        <FormAlert tone="error">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span>{error}</span>
            <Button variant="outline" size="sm" onClick={() => void load()}>
              {t("common.refresh")}
            </Button>
          </div>
        </FormAlert>
      ) : null}

      <div className="flex justify-end">
        <Button
          variant="outline"
          size="sm"
          onClick={() => void load()}
          disabled={loading}
        >
          <RefreshCw size={14} />
          {t("common.refresh")}
        </Button>
      </div>

      {rows.length === 0 ? (
        <div className="rounded-xl border border-border-light bg-bg-secondary/40 px-4 py-10 text-center text-sm text-text-muted">
          {t("notifications.empty")}
        </div>
      ) : (
        <>
          {/* Desktop table */}
          <div className="hidden overflow-x-auto rounded-xl border border-border-light md:block">
            <table className="w-full min-w-[720px] text-sm">
              <thead>
                <tr className="border-b border-border-light bg-bg-secondary/50 text-left text-[10px] font-semibold uppercase tracking-wider text-text-muted rtl:text-right">
                  <th className="px-4 py-3">
                    {t("notifications.col.channel")}
                  </th>
                  <th className="px-4 py-3">{t("notifications.col.status")}</th>
                  <th className="px-4 py-3">
                    {t("notifications.col.recipient")}
                  </th>
                  <th className="px-4 py-3">
                    {t("notifications.col.subject")}
                  </th>
                  <th className="px-4 py-3">
                    {t("notifications.col.shipment")}
                  </th>
                  <th className="px-4 py-3">{t("notifications.col.sentAt")}</th>
                  <th className="px-4 py-3">{t("notifications.col.error")}</th>
                  {showActionsColumn ? (
                    <th className="w-28 shrink-0 px-4 py-3">
                      {t("notifications.col.actions")}
                    </th>
                  ) : null}
                </tr>
              </thead>
              <tbody>
                {rows.map((row) => (
                  <NotificationRow
                    key={row.id}
                    row={row}
                    locale={locale}
                    language={language}
                    t={t}
                    allowRetry={allowRetry}
                    showActionsColumn={showActionsColumn}
                    retrying={retryingId === row.id}
                    onRetry={() => void handleRetry(row.id)}
                    variant="table"
                  />
                ))}
              </tbody>
            </table>
          </div>

          {/* Mobile cards */}
          <div className="space-y-3 md:hidden">
            {rows.map((row) => (
              <NotificationRow
                key={row.id}
                row={row}
                locale={locale}
                language={language}
                t={t}
                allowRetry={allowRetry}
                showActionsColumn={false}
                retrying={retryingId === row.id}
                onRetry={() => void handleRetry(row.id)}
                variant="card"
              />
            ))}
          </div>
        </>
      )}
    </div>
  );
}

function NotificationRow({
  row,
  locale,
  language,
  t,
  allowRetry,
  showActionsColumn,
  retrying,
  onRetry,
  variant,
}: {
  row: NotificationDto;
  locale: string;
  language: "ar" | "en";
  t: (key: string) => string;
  allowRetry: boolean;
  showActionsColumn: boolean;
  retrying: boolean;
  onRetry: () => void;
  variant: "table" | "card";
}) {
  const err = sanitizeNotificationError(row.error_message, row.channel, t);
  const isFailed = (row.status || "").toLowerCase() === "failed";
  const sentDisplay = row.sent_at
    ? formatDate(row.sent_at, "short", language)
    : formatDate(row.created_at, "short", language);

  const badges = (
    <div className="flex flex-wrap gap-1.5">
      <Badge variant={toBadgeVariant(channelTone(row.channel))}>
        {channelLabel(row.channel, t)}
      </Badge>
      <Badge variant={toBadgeVariant(statusTone(row.status))}>
        {statusLabel(row.status, t)}
      </Badge>
    </div>
  );

  const retryBtn =
    isFailed && allowRetry && NOTIFICATION_RETRY_AVAILABLE ? (
      <Button
        variant="outline"
        size="sm"
        disabled={retrying}
        isLoading={retrying}
        onClick={onRetry}
        className="h-8"
      >
        <RotateCcw size={14} />
        {retrying ? t("notifications.retrying") : t("notifications.retry")}
      </Button>
    ) : null;

  const actionsCell =
    showActionsColumn && variant === "table" ? (
      <td className="w-28 shrink-0 align-middle px-4 py-3">
        <div className="flex min-h-8 items-center">
          {retryBtn ?? (
            <span className="text-xs text-text-muted">
              {t("notifications.noAction")}
            </span>
          )}
        </div>
      </td>
    ) : null;

  if (variant === "card") {
    return (
      <div className="rounded-xl border border-border-light bg-bg-card/80 p-4 space-y-2">
        {badges}
        <div className="text-xs text-text-muted">
          {t("notifications.col.recipient")}
        </div>
        <div className="truncate text-sm font-medium text-text-primary">
          {row.recipient}
        </div>
        {row.subject ? (
          <>
            <div className="text-xs text-text-muted">
              {t("notifications.col.subject")}
            </div>
            <div className="truncate text-sm text-text-secondary">
              {row.subject}
            </div>
          </>
        ) : null}
        {row.tracking_number || row.shipment_id ? (
          <div className="text-sm">
            {row.shipment_id ? (
              <Link
                href={`/dashboard/shipments/${row.shipment_id}`}
                className="text-accent hover:underline"
              >
                {row.tracking_number || t("notifications.viewShipment")}
              </Link>
            ) : (
              <span className="text-text-secondary">{row.tracking_number}</span>
            )}
          </div>
        ) : null}
        <div className="text-xs text-text-muted">
          {t("notifications.col.sentAt")}: {sentDisplay}
        </div>
        {err ? <p className="text-xs text-status-danger">{err}</p> : null}
        {retryBtn ? <div className="pt-1">{retryBtn}</div> : null}
      </div>
    );
  }

  return (
    <tr className="border-b border-border-light/80 hover:bg-bg-secondary/30">
      <td className="px-4 py-3">
        <Badge variant={toBadgeVariant(channelTone(row.channel))}>
          {channelLabel(row.channel, t)}
        </Badge>
      </td>
      <td className="px-4 py-3">
        <Badge variant={toBadgeVariant(statusTone(row.status))}>
          {statusLabel(row.status, t)}
        </Badge>
      </td>
      <td className="max-w-[160px] truncate px-4 py-3 text-text-primary">
        {row.recipient}
      </td>
      <td className="max-w-[180px] truncate px-4 py-3 text-text-secondary">
        {row.subject || "—"}
      </td>
      <td className="px-4 py-3">
        {row.shipment_id ? (
          <Link
            href={`/dashboard/shipments/${row.shipment_id}`}
            className="text-accent hover:underline truncate block max-w-[120px]"
          >
            {row.tracking_number || "…"}
          </Link>
        ) : (
          "—"
        )}
      </td>
      <td className="whitespace-nowrap px-4 py-3 text-text-muted text-xs">
        {sentDisplay}
      </td>
      <td className="max-w-[200px] truncate px-4 py-3 text-xs text-status-danger">
        {err || "—"}
      </td>
      {actionsCell}
    </tr>
  );
}

function toBadgeVariant(
  tone: BadgeTone,
): "success" | "warning" | "danger" | "info" | "default" {
  if (tone === "neutral") return "default";
  return tone;
}
