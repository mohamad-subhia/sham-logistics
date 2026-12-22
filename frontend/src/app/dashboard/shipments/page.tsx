"use client";

import Link from "next/link";
import { useCallback, useEffect, useMemo, useState } from "react";
import {
  AlertTriangle,
  ArrowUpDown,
  Filter,
  Loader2,
  Package,
  Plus,
  RefreshCw,
  Search,
  X,
} from "lucide-react";

import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";
import { PageHeader } from "@/components/ui/PageHeader";
import { SectionCard } from "@/components/ui/SectionCard";
import { StatPill } from "@/components/ui/StatPill";
import { useAuth } from "@/context/AuthContext";
import { useLanguage } from "@/context/LanguageContext";
import { apiClient } from "@/lib/api";
import {
  canCreateShipmentInUi,
  canUseDriverShipmentFilters,
} from "@/lib/shipmentPermissions";
import { getShipmentWarehouseLabel } from "@/lib/shipmentWarehouse";
import { canAccessWarehousesPage } from "@/lib/warehousePermissions";
import { formatShipmentMoney } from "@/lib/pricingDisplay";
import {
  apiErrorFromUnknown,
  formatDate,
  getRelativeTime,
  getStatusLabel,
} from "@/lib/utils";
import type { Shipment, ShipmentStatus } from "@/types/index";
import { CreateShipmentDialog } from "@/components/shipments/CreateShipmentDialog";

/** All statuses supported by API filter (see backend ShipmentStatus). */
const STATUS_KEYS: ("" | ShipmentStatus)[] = [
  "",
  "created",
  "assigned",
  "picked_up",
  "in_transit",
  "delayed",
  "delivered",
  "cancelled",
];

const PAGE_SIZE = 15;

interface DriverOption {
  id: string;
  full_name: string;
}

export default function ShipmentsListPage() {
  const { user } = useAuth();
  const { t, language } = useLanguage();
  const [items, setItems] = useState<Shipment[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [createSuccess, setCreateSuccess] = useState<string | null>(null);

  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState<"" | ShipmentStatus>("");
  const [driverFilter, setDriverFilter] = useState("");
  const [urgentOnly, setUrgentOnly] = useState(false);
  const [page, setPage] = useState(1);
  const [createOpen, setCreateOpen] = useState(false);
  const [driverOptions, setDriverOptions] = useState<DriverOption[]>([]);

  const locale = language === "en" ? "en-US" : "ar-SY";
  const iconSide = language === "ar" ? "right-3" : "left-3";
  const inputPad = language === "ar" ? "pr-9" : "pl-9";
  const headerAlign = language === "ar" ? "text-right" : "text-left";
  const priceAlign = language === "ar" ? "text-left" : "text-right";
  const routeArrow = language === "ar" ? "←" : "→";

  const showDriverFilter = canUseDriverShipmentFilters(user);
  const canCreate = canCreateShipmentInUi(user);
  const showWarehouse = canAccessWarehousesPage(user);

  useEffect(() => {
    if (!showDriverFilter) {
      setDriverFilter("");
      setDriverOptions([]);
      return;
    }
    let cancelled = false;
    void apiClient
      .listTenantMembers("driver")
      .then((list: { id: string; full_name: string }[]) => {
        if (!cancelled) {
          setDriverOptions(
            Array.isArray(list)
              ? list.map((d) => ({ id: d.id, full_name: d.full_name }))
              : [],
          );
        }
      })
      .catch(() => {
        if (!cancelled) setDriverOptions([]);
      });
    return () => {
      cancelled = true;
    };
  }, [showDriverFilter]);

  const fetchShipments = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const skip = (page - 1) * PAGE_SIZE;
      const resp = await apiClient.listShipments({
        skip,
        limit: PAGE_SIZE,
        status_filter: statusFilter || undefined,
        is_urgent: urgentOnly || undefined,
        driver_id: driverFilter || undefined,
      });
      setItems(resp.items || []);
      setTotal(resp.total || 0);
    } catch (err: unknown) {
      setItems([]);
      setTotal(0);
      setError(apiErrorFromUnknown(err, t("shipments.loadFailed")));
    } finally {
      setLoading(false);
    }
  }, [page, statusFilter, urgentOnly, driverFilter, t]);

  useEffect(() => {
    fetchShipments();
  }, [fetchShipments]);

  const filteredItems = useMemo(() => {
    if (!search.trim()) return items;
    const q = search.toLowerCase();
    return items.filter(
      (s) =>
        s.tracking_number.toLowerCase().includes(q) ||
        s.origin?.city?.toLowerCase().includes(q) ||
        s.destination?.city?.toLowerCase().includes(q) ||
        s.description?.toLowerCase().includes(q),
    );
  }, [items, search]);

  const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE));

  const resetFilters = () => {
    setSearch("");
    setStatusFilter("");
    setDriverFilter("");
    setUrgentOnly(false);
    setPage(1);
  };

  const hasActiveFilters = Boolean(
    search || statusFilter || urgentOnly || driverFilter,
  );

  return (
    <div className="mx-auto max-w-[1400px] space-y-6">
      <PageHeader
        eyebrow={t("shipments.eyebrow")}
        eyebrowIcon={Package}
        title={t("shipments.title")}
        description={t("shipments.desc")}
        meta={
          <>
            <StatPill
              icon={Package}
              label={t("common.total")}
              value={total.toLocaleString(locale)}
              tone="accent"
            />
            <StatPill
              label={t("common.page")}
              value={`${page} / ${totalPages}`}
              tone="neutral"
            />
            {urgentOnly && (
              <StatPill
                icon={AlertTriangle}
                label={t("shipments.urgentFilter")}
                value={t("common.urgent")}
                tone="warning"
              />
            )}
          </>
        }
        actions={
          <>
            <Button
              variant="secondary"
              size="md"
              onClick={() => void fetchShipments()}
              disabled={loading}
              isLoading={loading}
              aria-label={t("common.refresh")}
            >
              <RefreshCw size={16} />
              {t("common.refresh")}
            </Button>
            {canCreate && (
              <Button
                variant="primary"
                size="md"
                onClick={() => setCreateOpen(true)}
              >
                <Plus size={16} />
                {t("dashboard.newShipment")}
              </Button>
            )}
          </>
        }
      />

      {createSuccess && (
        <div className="rounded-xl border border-status-success/30 bg-status-success/10 px-4 py-3 text-sm text-status-success flex flex-wrap items-center justify-between gap-3">
          <span>{createSuccess}</span>
          <button
            type="button"
            onClick={() => setCreateSuccess(null)}
            className="text-text-muted hover:text-text-primary text-xs underline"
          >
            {t("common.close")}
          </button>
        </div>
      )}

      <SectionCard bodyClassName="p-4">
        <div className="flex flex-col md:flex-row md:items-center gap-3">
          <div className="relative flex-1">
            <Search
              size={16}
              className={`absolute ${iconSide} top-1/2 -translate-y-1/2 text-text-muted`}
            />
            <Input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder={t("shipments.filter.placeholder")}
              className={inputPad}
            />
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <Filter size={16} className="text-text-muted shrink-0" />
            <select
              value={statusFilter}
              onChange={(e) => {
                setStatusFilter(e.target.value as ShipmentStatus | "");
                setPage(1);
              }}
              className="px-3 py-2 rounded-lg bg-bg-secondary border border-border-light text-sm focus:outline-none focus:border-accent min-w-[10rem]"
              aria-label={t("shipments.filter.statusLabel")}
            >
              {STATUS_KEYS.map((key) => (
                <option key={key || "all"} value={key}>
                  {key ? t(`status.${key}`) : t("shipments.status.all")}
                </option>
              ))}
            </select>
            {showDriverFilter && (
              <select
                value={driverFilter}
                onChange={(e) => {
                  setDriverFilter(e.target.value);
                  setPage(1);
                }}
                className="px-3 py-2 rounded-lg bg-bg-secondary border border-border-light text-sm focus:outline-none focus:border-accent min-w-[10rem]"
                aria-label={t("shipments.filter.driverLabel")}
              >
                <option value="">{t("shipments.filter.driverAll")}</option>
                {driverOptions.map((d) => (
                  <option key={d.id} value={d.id}>
                    {d.full_name}
                  </option>
                ))}
              </select>
            )}
            <label className="flex items-center gap-2 px-3 py-2 rounded-lg bg-bg-secondary border border-border-light text-sm cursor-pointer select-none">
              <input
                type="checkbox"
                checked={urgentOnly}
                onChange={(e) => {
                  setUrgentOnly(e.target.checked);
                  setPage(1);
                }}
                className="accent-accent"
              />
              <AlertTriangle size={14} className="text-status-warning" />
              {t("shipments.urgentOnly")}
            </label>
            {hasActiveFilters && (
              <Button
                variant="ghost"
                size="sm"
                onClick={resetFilters}
                className="gap-1"
              >
                <X size={14} />
                {t("shipments.filter.clear")}
              </Button>
            )}
          </div>
        </div>
        <p className="text-xs text-text-muted mt-3">
          {t("shipments.search.scopeHint")}
        </p>
      </SectionCard>

      <SectionCard
        title={t("shipments.all")}
        description={t("shipments.allDesc")}
        icon={Package}
        tone="accent"
        bleed
      >
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead className="bg-bg-secondary/40 border-b border-border-light text-text-muted">
              <tr>
                <th className={`${headerAlign} px-5 py-3 font-medium`}>
                  <span className="inline-flex items-center gap-1">
                    {t("shipments.col.tracking")} <ArrowUpDown size={12} />
                  </span>
                </th>
                <th className={`${headerAlign} px-5 py-3 font-medium`}>
                  {t("shipments.col.route")}
                </th>
                <th className={`${headerAlign} px-5 py-3 font-medium`}>
                  {t("shipments.col.status")}
                </th>
                <th className={`${headerAlign} px-5 py-3 font-medium`}>
                  {t("shipments.col.risk")}
                </th>
                <th className={`${headerAlign} px-5 py-3 font-medium`}>
                  {t("shipments.col.eta")}
                </th>
                <th className={`${priceAlign} px-5 py-3 font-medium`}>
                  {t("shipments.col.price")}
                </th>
                <th className={`${headerAlign} px-5 py-3 font-medium`}>
                  {t("shipments.col.updated")}
                </th>
              </tr>
            </thead>
            <tbody>
              {loading ? (
                <tr>
                  <td
                    colSpan={7}
                    className="px-5 py-10 text-center text-text-muted"
                  >
                    <Loader2 className="w-8 h-8 animate-spin text-accent mx-auto mb-2" />
                    {t("common.loadingShipments")}
                  </td>
                </tr>
              ) : error ? (
                <tr>
                  <td colSpan={7} className="px-5 py-10 text-center">
                    <p className="text-status-danger mb-4">{error}</p>
                    <Button
                      variant="secondary"
                      size="sm"
                      onClick={() => void fetchShipments()}
                      className="gap-2"
                    >
                      <RefreshCw size={14} />
                      {t("shipments.retry")}
                    </Button>
                  </td>
                </tr>
              ) : filteredItems.length === 0 ? (
                <tr>
                  <td
                    colSpan={7}
                    className="px-5 py-10 text-center text-text-muted"
                  >
                    {hasActiveFilters
                      ? t("shipments.noMatch")
                      : t("shipments.noneYet")}
                  </td>
                </tr>
              ) : (
                filteredItems.map((s) => {
                  const risk = Math.round((s.ai_risk_score || 0) * 100);
                  const riskLevel: "low" | "medium" | "high" =
                    risk < 35 ? "low" : risk < 70 ? "medium" : "high";
                  const riskVariant =
                    riskLevel === "low"
                      ? "success"
                      : riskLevel === "medium"
                        ? "warning"
                        : "danger";
                  return (
                    <tr
                      key={s.id}
                      className="border-b border-border-light hover:bg-bg-secondary/30 transition-colors"
                    >
                      <td className="px-5 py-3">
                        <Link
                          href={`/dashboard/shipments/${s.id}`}
                          className="font-medium text-accent hover:underline inline-flex items-center gap-2"
                        >
                          {s.tracking_number}
                          {s.is_urgent && (
                            <AlertTriangle
                              size={14}
                              className="text-status-warning"
                            />
                          )}
                        </Link>
                      </td>
                      <td className="px-5 py-3 text-text-secondary">
                        <div className="flex items-center gap-2">
                          <span>{s.origin?.city || "—"}</span>
                          <span className="text-text-muted">{routeArrow}</span>
                          <span>{s.destination?.city || "—"}</span>
                        </div>
                        {showWarehouse && (
                          <div className="mt-0.5 text-xs text-text-muted">
                            {getShipmentWarehouseLabel(s, t)}
                          </div>
                        )}
                      </td>
                      <td className="px-5 py-3">
                        <Badge status={s.status}>
                          {getStatusLabel(s.status, language)}
                        </Badge>
                      </td>
                      <td className="px-5 py-3">
                        <Badge
                          variant={
                            riskVariant as "success" | "warning" | "danger"
                          }
                        >
                          {risk}%
                        </Badge>
                      </td>
                      <td className="px-5 py-3 text-text-secondary">
                        {s.estimated_delivery
                          ? formatDate(s.estimated_delivery, "short", language)
                          : "—"}
                      </td>
                      <td className={`px-5 py-3 ${priceAlign} font-medium`}>
                        {formatShipmentMoney(
                          s.total_price,
                          s.currency,
                          language,
                        )}
                      </td>
                      <td className="px-5 py-3 text-text-muted text-xs">
                        {getRelativeTime(s.updated_at || s.created_at)}
                      </td>
                    </tr>
                  );
                })
              )}
            </tbody>
          </table>
        </div>

        <div className="flex items-center justify-between px-5 py-3 border-t border-border-light bg-bg-secondary/30">
          <div className="text-xs text-text-muted">
            {t("common.page")} {page} {t("common.of")} {totalPages} ·{" "}
            {t("common.total")} {total.toLocaleString(locale)}
          </div>
          <div className="flex items-center gap-2">
            <Button
              variant="secondary"
              size="sm"
              disabled={page === 1 || loading}
              onClick={() => setPage((p) => Math.max(1, p - 1))}
            >
              {t("common.previous")}
            </Button>
            <Button
              variant="secondary"
              size="sm"
              disabled={page >= totalPages || loading}
              onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
            >
              {t("common.next")}
            </Button>
          </div>
        </div>
      </SectionCard>

      <CreateShipmentDialog
        open={createOpen}
        onClose={() => setCreateOpen(false)}
        onCreated={() => {
          setCreateOpen(false);
          setPage(1);
          setCreateSuccess(t("shipments.createSuccess"));
          void fetchShipments();
        }}
      />
    </div>
  );
}
