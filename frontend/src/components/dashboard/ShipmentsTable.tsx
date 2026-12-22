"use client";

import Link from "next/link";
import { Badge } from "@/components/ui/Badge";
import { useLanguage } from "@/context/LanguageContext";
import { getStatusLabel } from "@/lib/utils";
import { formatShipmentMoney } from "@/lib/pricingDisplay";
import { getShipmentWarehouseLabel } from "@/lib/shipmentWarehouse";
import type { Shipment } from "@/types/index";

interface ShipmentsTableProps {
  shipments: Shipment[];
  isLoading?: boolean;
  emptyMessage?: string;
  /** `customer` hides pricing/AI risk and links to public tracking. */
  variant?: "full" | "customer";
  /** When true, shows warehouse label under route (ops roles). */
  showWarehouse?: boolean;
}

export function ShipmentsTable({
  shipments,
  isLoading = false,
  emptyMessage,
  variant = "full",
  showWarehouse = false,
}: ShipmentsTableProps) {
  const { t, language } = useLanguage();
  const locale = language === "en" ? "en-US" : "ar-SY";
  const routeArrow = language === "ar" ? "←" : "→";
  const headerAlign = language === "ar" ? "text-right" : "text-left";
  const priceAlign = language === "ar" ? "text-left" : "text-right";
  const customer = variant === "customer";
  const colCount = customer ? 4 : 6;

  function formatDate(value?: string | null): string {
    if (!value) return "—";
    try {
      return new Date(value).toLocaleDateString(locale, {
        month: "short",
        day: "numeric",
        hour: "2-digit",
        minute: "2-digit",
      });
    } catch {
      return "—";
    }
  }

  function riskMeta(score?: number) {
    const risk = score ?? 0;
    const riskKey =
      risk < 0.33 ? "risk.low" : risk < 0.66 ? "risk.medium" : "risk.high";
    const riskClass =
      risk < 0.33
        ? "text-status-success bg-status-success/10"
        : risk < 0.66
          ? "text-status-warning bg-status-warning/10"
          : "text-status-danger bg-status-danger/10";
    return { risk, riskKey, riskClass };
  }

  const empty = emptyMessage ?? t("shipments.empty");

  if (isLoading) {
    return (
      <div className="space-y-3">
        {Array.from({ length: 4 }).map((_, i) => (
          <div
            key={i}
            className="h-24 animate-pulse rounded-xl border border-border-light bg-bg-secondary/40 lg:hidden"
          />
        ))}
        <div className="hidden overflow-x-auto lg:block">
          <table className="w-full min-w-[640px] text-sm">
            <tbody>
              {Array.from({ length: 5 }).map((_, i) => (
                <tr key={i} className="border-b border-border-light/50">
                  {Array.from({ length: colCount }).map((__, j) => (
                    <td key={j} className="px-4 py-4 md:px-5">
                      <div className="h-3 w-full max-w-[120px] animate-pulse rounded bg-bg-secondary" />
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    );
  }

  if (shipments.length === 0) {
    return (
      <div className="rounded-xl border border-border-light bg-bg-secondary/30 px-4 py-12 text-center text-sm text-text-muted">
        {empty}
      </div>
    );
  }

  return (
    <>
      {/* Desktop table — card layout below lg to avoid cramped columns */}
      <div className="max-w-full overflow-x-auto lg:overflow-visible">
        <table className="hidden w-full min-w-[640px] text-sm lg:table">
          <thead>
            <tr
              className={`${headerAlign} border-b border-border-light bg-bg-secondary/30 text-[10px] font-semibold uppercase tracking-[0.14em] text-text-muted`}
            >
              <th className="px-4 py-3 md:px-5">
                {t("shipments.col.tracking")}
              </th>
              <th className="px-4 py-3 md:px-5">{t("shipments.col.route")}</th>
              <th className="px-4 py-3 md:px-5">{t("shipments.col.status")}</th>
              {!customer && (
                <th className="hidden px-4 py-3 lg:table-cell md:px-5">
                  {t("shipments.col.risk")}
                </th>
              )}
              <th className="px-4 py-3 md:px-5">{t("shipments.col.eta")}</th>
              {!customer && (
                <th className={`px-4 py-3 md:px-5 ${priceAlign}`}>
                  {t("shipments.col.price")}
                </th>
              )}
            </tr>
          </thead>
          <tbody>
            {shipments.map((s) => {
              const { risk, riskKey, riskClass } = riskMeta(s.ai_risk_score);
              const trackHref = customer
                ? `/tracking/${encodeURIComponent(s.tracking_number)}`
                : `/dashboard/shipments/${s.id}`;

              return (
                <tr
                  key={s.id}
                  className="border-b border-border-light/50 transition-colors hover:bg-bg-secondary/40"
                >
                  <td className="px-4 py-3 md:px-5">
                    <Link
                      href={trackHref}
                      className="block max-w-[12rem] truncate font-mono text-accent hover:underline xl:max-w-xs"
                      title={s.tracking_number}
                    >
                      {s.tracking_number}
                    </Link>
                  </td>
                  <td className="max-w-[200px] px-4 py-3 text-text-secondary md:px-5 lg:max-w-xs">
                    <div className="flex min-w-0 items-center gap-2">
                      <span className="truncate">
                        {s.origin?.city || s.origin?.address || "—"}
                      </span>
                      <span className="shrink-0 text-text-muted">
                        {routeArrow}
                      </span>
                      <span className="truncate">
                        {s.destination?.city || s.destination?.address || "—"}
                      </span>
                    </div>
                    {showWarehouse && (
                      <div className="mt-0.5 truncate text-xs text-text-muted">
                        {getShipmentWarehouseLabel(s, t)}
                      </div>
                    )}
                  </td>
                  <td className="px-4 py-3 md:px-5">
                    <Badge status={s.status}>
                      {getStatusLabel(s.status, language)}
                    </Badge>
                  </td>
                  {!customer && (
                    <td className="hidden px-4 py-3 lg:table-cell md:px-5">
                      <span
                        className={`inline-flex items-center rounded-md px-2 py-0.5 text-xs font-medium ${riskClass}`}
                      >
                        {t(riskKey)} · {(risk * 100).toFixed(0)}%
                      </span>
                    </td>
                  )}
                  <td className="whitespace-nowrap px-4 py-3 text-text-secondary md:px-5">
                    {formatDate(s.estimated_delivery)}
                  </td>
                  {!customer && (
                    <td
                      className={`px-4 py-3 font-mono text-sm tabular-nums md:px-5 ${priceAlign}`}
                    >
                      {formatShipmentMoney(s.total_price, s.currency, language)}
                    </td>
                  )}
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>

      {/* Mobile / tablet cards */}
      <div className="space-y-3 lg:hidden">
        {shipments.map((s) => {
          const { risk, riskKey, riskClass } = riskMeta(s.ai_risk_score);
          const trackHref = customer
            ? `/tracking/${encodeURIComponent(s.tracking_number)}`
            : `/dashboard/shipments/${s.id}`;

          return (
            <Link
              key={s.id}
              href={trackHref}
              className="block rounded-xl border border-border-light bg-bg-card/80 p-4 transition-colors hover:bg-bg-secondary/40"
            >
              <div className="flex flex-wrap items-start justify-between gap-2">
                <span className="break-all font-mono text-sm text-accent">
                  {s.tracking_number}
                </span>
                <Badge status={s.status}>
                  {getStatusLabel(s.status, language)}
                </Badge>
              </div>
              <p className="mt-2 text-sm text-text-secondary">
                <span className="break-words">
                  {s.origin?.city || s.origin?.address || "—"}
                </span>
                <span className="mx-1 text-text-muted">{routeArrow}</span>
                <span className="break-words">
                  {s.destination?.city || s.destination?.address || "—"}
                </span>
              </p>
              {showWarehouse && (
                <p className="mt-1 text-xs text-text-muted">
                  {getShipmentWarehouseLabel(s, t)}
                </p>
              )}
              <div className="mt-3 flex flex-wrap items-center gap-2 text-xs text-text-muted">
                <span>{formatDate(s.estimated_delivery)}</span>
                {!customer && (
                  <>
                    <span
                      className={`rounded-md px-2 py-0.5 font-medium ${riskClass}`}
                    >
                      {t(riskKey)} · {(risk * 100).toFixed(0)}%
                    </span>
                    <span className="font-mono tabular-nums text-text-secondary">
                      {formatShipmentMoney(s.total_price, s.currency, language)}
                    </span>
                  </>
                )}
              </div>
            </Link>
          );
        })}
      </div>
    </>
  );
}
