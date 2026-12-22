"use client";

import { useCallback, useEffect, useState } from "react";
import {
  AlertCircle,
  Loader2,
  Pencil,
  Plus,
  RefreshCw,
  Trash2,
} from "lucide-react";

import { ConfirmDialog } from "@/components/ui/ConfirmDialog";
import { FormAlert } from "@/components/ui/FormAlert";
import { WarehouseFormModal } from "@/components/warehouses/WarehouseFormModal";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { useLanguage } from "@/context/LanguageContext";
import {
  warehouseApi,
  type Warehouse,
  type WarehouseCreatePayload,
  type WarehouseMetrics,
} from "@/lib/api/warehouseApi";
import { apiErrorFromUnknown } from "@/lib/utils";

interface WarehousesPanelProps {
  readOnly?: boolean;
}

export function WarehousesPanel({ readOnly = false }: WarehousesPanelProps) {
  const { t } = useLanguage();
  const [rows, setRows] = useState<Warehouse[]>([]);
  const [metrics, setMetrics] = useState<WarehouseMetrics | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [formOpen, setFormOpen] = useState(false);
  const [editing, setEditing] = useState<Warehouse | null>(null);
  const [actionId, setActionId] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);
  const [deactivateTarget, setDeactivateTarget] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [list, m] = await Promise.all([
        warehouseApi.listWarehouses({ limit: 100 }),
        warehouseApi.getWarehouseMetrics().catch(() => null),
      ]);
      setRows(list.items ?? []);
      setMetrics(m);
    } catch (err) {
      setError(apiErrorFromUnknown(err, t("warehouse.loadFailed")));
      setRows([]);
      setMetrics(null);
    } finally {
      setLoading(false);
    }
  }, [t]);

  useEffect(() => {
    void load();
  }, [load]);

  async function handleCreateOrUpdate(payload: WarehouseCreatePayload) {
    if (editing) {
      await warehouseApi.updateWarehouse(editing.id, payload);
    } else {
      await warehouseApi.createWarehouse(payload);
    }
    setSuccess(t("warehouse.saved"));
    setEditing(null);
    await load();
  }

  async function handleDeactivate(id: string) {
    setActionId(id);
    setError(null);
    try {
      await warehouseApi.deactivateWarehouse(id);
      setSuccess(t("warehouse.deactivated"));
      setDeactivateTarget(null);
      await load();
    } catch (err) {
      setError(apiErrorFromUnknown(err, t("warehouse.deactivateFailed")));
    } finally {
      setActionId(null);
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

  return (
    <div className="space-y-6">
      {success ? <FormAlert tone="success">{success}</FormAlert> : null}

      {error ? (
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-status-danger/30 bg-status-danger/10 px-4 py-3 text-sm text-status-danger">
          <div className="flex items-center gap-2">
            <AlertCircle size={16} />
            {error}
          </div>
          <Button variant="outline" size="sm" onClick={() => void load()}>
            {t("common.refresh")}
          </Button>
        </div>
      ) : null}

      {metrics ? (
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-4 xl:grid-cols-7">
          <MetricCard
            label={t("warehouse.metrics.total")}
            value={metrics.total}
          />
          <MetricCard
            label={t("warehouse.metrics.activeSites")}
            value={metrics.active}
          />
          <MetricCard
            label={t("warehouse.metrics.assignedShipments")}
            value={metrics.assigned_shipments}
          />
          <MetricCard
            label={t("warehouse.metrics.pendingPickup")}
            value={metrics.pending_pickup}
          />
          <MetricCard
            label={t("warehouse.metrics.inTransit")}
            value={metrics.in_transit}
          />
          <MetricCard
            label={t("warehouse.metrics.delayed")}
            value={metrics.delayed}
          />
          <MetricCard
            label={t("warehouse.metrics.inactiveSites")}
            value={metrics.inactive}
          />
        </div>
      ) : null}

      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="text-sm text-text-muted">
          {rows.length > 0
            ? t("warehouse.count").replace("{n}", String(rows.length))
            : null}
        </p>
        <div className="flex gap-2">
          <Button variant="outline" size="sm" onClick={() => void load()}>
            <RefreshCw size={14} />
            {t("common.refresh")}
          </Button>
          {!readOnly ? (
            <Button
              size="sm"
              onClick={() => {
                setEditing(null);
                setFormOpen(true);
              }}
            >
              <Plus size={14} />
              {t("warehouse.create")}
            </Button>
          ) : null}
        </div>
      </div>

      {rows.length === 0 ? (
        <div className="rounded-xl border border-border-light bg-bg-secondary/40 px-4 py-10 text-center">
          <p className="text-sm font-medium text-text-primary">
            {t("warehouse.emptyTitle")}
          </p>
          <p className="mt-1 text-sm text-text-muted">
            {t("warehouse.emptyDesc")}
          </p>
          {!readOnly ? (
            <Button
              className="mt-4"
              size="sm"
              onClick={() => {
                setEditing(null);
                setFormOpen(true);
              }}
            >
              <Plus size={14} />
              {t("warehouse.create")}
            </Button>
          ) : null}
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 2xl:grid-cols-3">
          {rows.map((wh) => (
            <article
              key={wh.id}
              className="flex min-w-0 flex-col rounded-xl border border-border-light bg-bg-card/80"
            >
              <header className="flex items-start justify-between gap-3 border-b border-border-light/70 px-4 py-3">
                <div className="min-w-0 flex-1">
                  <h3 className="break-words font-semibold text-text-primary">
                    {wh.name}
                  </h3>
                  <p className="mt-0.5 text-xs text-text-muted">
                    {[wh.city, wh.country].filter(Boolean).join(", ") || "—"}
                  </p>
                </div>
                <Badge
                  variant={wh.is_active ? "success" : "default"}
                  className="shrink-0"
                >
                  {wh.is_active
                    ? t("warehouse.active")
                    : t("warehouse.inactive")}
                </Badge>
              </header>

              <div className="flex-1 space-y-2 px-4 py-3 text-sm">
                {wh.address ? (
                  <p className="break-words text-text-secondary">
                    {wh.address}
                  </p>
                ) : null}

                <dl className="grid grid-cols-1 gap-1.5 text-xs text-text-muted sm:grid-cols-2">
                  {wh.capacity != null ? (
                    <div>
                      <dt className="font-medium text-text-secondary">
                        {t("warehouse.capacity")}
                      </dt>
                      <dd>{wh.capacity}</dd>
                    </div>
                  ) : null}
                  {wh.shipment_count != null ? (
                    <div>
                      <dt className="font-medium text-text-secondary">
                        {t("warehouse.metrics.assignedShipments")}
                      </dt>
                      <dd>{wh.shipment_count}</dd>
                    </div>
                  ) : null}
                  {wh.active_shipments != null && wh.active_shipments > 0 ? (
                    <div>
                      <dt className="font-medium text-text-secondary">
                        {t("warehouse.activeShipments")}
                      </dt>
                      <dd>{wh.active_shipments}</dd>
                    </div>
                  ) : null}
                </dl>

                {wh.notes ? (
                  <p className="break-words text-xs leading-relaxed text-text-muted">
                    {wh.notes}
                  </p>
                ) : null}
              </div>

              {!readOnly && wh.is_active ? (
                <footer className="mt-auto flex flex-wrap gap-2 border-t border-border-light/70 px-4 py-3">
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={() => {
                      setEditing(wh);
                      setFormOpen(true);
                    }}
                  >
                    <Pencil size={14} />
                    {t("warehouse.edit")}
                  </Button>
                  <Button
                    variant="outline"
                    size="sm"
                    disabled={actionId === wh.id}
                    isLoading={actionId === wh.id}
                    onClick={() => setDeactivateTarget(wh.id)}
                  >
                    <Trash2 size={14} />
                    {t("warehouse.deactivate")}
                  </Button>
                </footer>
              ) : null}
            </article>
          ))}
        </div>
      )}

      <ConfirmDialog
        open={deactivateTarget != null}
        title={t("confirm.deactivateWarehouse.title")}
        description={t("confirm.deactivateWarehouse.body")}
        confirmLabel={t("warehouse.deactivate")}
        loading={deactivateTarget != null && actionId === deactivateTarget}
        onCancel={() => {
          if (actionId) return;
          setDeactivateTarget(null);
        }}
        onConfirm={() => {
          if (deactivateTarget) void handleDeactivate(deactivateTarget);
        }}
      />

      <WarehouseFormModal
        open={formOpen}
        initial={editing}
        onClose={() => {
          setFormOpen(false);
          setEditing(null);
        }}
        onSubmit={handleCreateOrUpdate}
      />
    </div>
  );
}

function MetricCard({ label, value }: { label: string; value: number }) {
  return (
    <div className="rounded-lg border border-border-light bg-bg-secondary/40 px-3 py-2">
      <div className="text-[10px] font-semibold uppercase tracking-wider text-text-muted">
        {label}
      </div>
      <div className="mt-1 text-lg font-semibold text-text-primary">
        {value}
      </div>
    </div>
  );
}
