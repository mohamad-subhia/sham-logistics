"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import {
  AlertTriangle,
  History,
  Loader2,
  Pencil,
  Plus,
  RotateCcw,
  Trash2,
  Truck,
  UserPlus,
} from "lucide-react";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { FormAlert } from "@/components/ui/FormAlert";
import { Input } from "@/components/ui/Input";
import { ConfirmDialog } from "@/components/ui/ConfirmDialog";
import { useLanguage } from "@/context/LanguageContext";
import { useAuth } from "@/context/AuthContext";
import { useWebSocket } from "@/hooks/useWebSocket";
import { dispatchOpsApi, type QueueItem } from "@/lib/api/dispatchOpsApi";
import { canExecuteDispatchOps, canManageDispatchOps } from "@/lib/dispatchOpsPermissions";
import { apiErrorFromUnknown } from "@/lib/utils";
import { nativeSelectClassName } from "@/lib/formStyles";
import { shipmentStatusLabel } from "@/lib/shipmentDisplay";
import { AssignmentModal } from "@/components/dispatch/AssignmentModal";
import { EscalationModal } from "@/components/dispatch/EscalationModal";
import { BulkAssignModal } from "@/components/dispatch/BulkAssignModal";
import { DispatchEditShipmentModal } from "@/components/dispatch/DispatchEditShipmentModal";
import { DispatchActivityModal } from "@/components/dispatch/DispatchActivityModal";
import { CreateShipmentDialog } from "@/components/shipments/CreateShipmentDialog";

/** Compact controls for the half-width dispatch queue panel. */
const TOOLBAR_BTN_CLASS =
  "h-8 min-w-0 flex-1 px-2 text-xs leading-tight gap-1";
const ROW_ICON_BTN_CLASS = "h-8 w-8 shrink-0 p-0";

export function DispatchQueue() {
  const { t } = useLanguage();
  const { user } = useAuth();
  const canManage = canManageDispatchOps(user);
  const canExecute = canExecuteDispatchOps(user);
  const { subscribe, unsubscribe, isConnected } = useWebSocket(true);
  const [items, setItems] = useState<QueueItem[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [selectedIds, setSelectedIds] = useState<string[]>([]);
  const [assignTarget, setAssignTarget] = useState<QueueItem | null>(null);
  const [escalateTarget, setEscalateTarget] = useState<QueueItem | null>(null);
  const [editTarget, setEditTarget] = useState<QueueItem | null>(null);
  const [activityTarget, setActivityTarget] = useState<QueueItem | null>(null);
  const [deleteTarget, setDeleteTarget] = useState<QueueItem | null>(null);
  const [deleting, setDeleting] = useState(false);
  const [bulkOpen, setBulkOpen] = useState(false);
  const [createOpen, setCreateOpen] = useState(false);
  const [retryingId, setRetryingId] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const data = await dispatchOpsApi.getQueue();
      setItems(data.items);
      setTotal(data.total);
      setError(null);
    } catch (err) {
      setError(apiErrorFromUnknown(err, t("dispatchOps.queueFailed")));
    } finally {
      setLoading(false);
    }
  }, [t]);

  useEffect(() => {
    void load();
  }, [load]);

  useEffect(() => {
    if (!isConnected) return;
    const onQueue = () => {
      void load();
    };
    const subId =
      subscribe("dispatch_queue_update", onQueue) ??
      subscribe("dispatch_assignment_change", onQueue);
    return () => {
      if (subId) {
        unsubscribe("dispatch_queue_update", subId);
        unsubscribe("dispatch_assignment_change", subId);
      }
    };
  }, [isConnected, load, subscribe, unsubscribe]);

  const filteredItems = useMemo(
    () =>
      items.filter((item) => {
        if (statusFilter && item.status !== statusFilter) return false;
        if (!search.trim()) return true;
        const q = search.trim().toLowerCase();
        return (
          item.tracking_number.toLowerCase().includes(q) ||
          item.description.toLowerCase().includes(q)
        );
      }),
    [items, search, statusFilter],
  );

  const selectedItems = useMemo(
    () => filteredItems.filter((item) => selectedIds.includes(item.id)),
    [filteredItems, selectedIds],
  );

  const toggleSelectAll = () => {
    if (selectedIds.length === filteredItems.length) {
      setSelectedIds([]);
    } else {
      setSelectedIds(filteredItems.map((item) => item.id));
    }
  };

  const allSelected =
    filteredItems.length > 0 &&
    filteredItems.every((item) => selectedIds.includes(item.id));

  const toggleSelection = (shipmentId: string) => {
    setSelectedIds((prev) =>
      prev.includes(shipmentId)
        ? prev.filter((id) => id !== shipmentId)
        : [...prev, shipmentId],
    );
  };

  async function handleDeleteShipment() {
    if (!deleteTarget) return;
    setDeleting(true);
    setError(null);
    try {
      await dispatchOpsApi.deleteDispatchShipment(deleteTarget.id);
      setDeleteTarget(null);
      setSelectedIds((prev) => prev.filter((id) => id !== deleteTarget.id));
      await load();
    } catch (err) {
      setError(apiErrorFromUnknown(err, t("dispatchOps.deleteFailed")));
    } finally {
      setDeleting(false);
    }
  }

  async function handleRetrySecondAttempt(item: QueueItem) {
    setRetryingId(item.id);
    setError(null);
    try {
      await dispatchOpsApi.handleDelay(item.id, {
        action: "retry",
        note: t("dispatchOps.retryNote"),
      });
      await load();
    } catch (err) {
      setError(apiErrorFromUnknown(err, t("dispatchOps.retryFailed")));
    } finally {
      setRetryingId(null);
    }
  }

  if (loading) {
    return (
      <div className="flex items-center justify-center gap-2 py-8 text-text-muted">
        <Loader2 size={18} className="animate-spin" />
        {t("common.loading")}
      </div>
    );
  }

  return (
    <div className="space-y-4">
      <div className="space-y-2">
        <div className="flex flex-wrap gap-2">
          <Input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder={t("dispatchOps.searchPlaceholder")}
            className="min-w-[160px] flex-1"
          />
          <select
            className={`${nativeSelectClassName} w-auto min-w-[120px] shrink-0`}
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
          >
            <option value="">{t("dispatchOps.allStatuses")}</option>
            <option value="created">{t("status.created")}</option>
            <option value="assigned">{t("status.assigned")}</option>
            <option value="delayed">{t("status.delayed")}</option>
          </select>
        </div>
        <div className="flex w-full min-w-0 flex-nowrap items-stretch gap-1">
          {canManage ? (
            <Button
              variant="secondary"
              size="sm"
              className={TOOLBAR_BTN_CLASS}
              onClick={() => setCreateOpen(true)}
              title={t("dispatchOps.createShipment")}
            >
              <Plus size={13} className="shrink-0" />
              <span className="truncate">{t("dispatchOps.createShipmentShort")}</span>
            </Button>
          ) : null}
          {canExecute ? (
            <Button
              variant="outline"
              size="sm"
              className={TOOLBAR_BTN_CLASS}
              onClick={() => setBulkOpen(true)}
              disabled={selectedItems.length === 0}
              title={
                selectedItems.length === 0
                  ? t("dispatchOps.bulkAssignHint")
                  : undefined
              }
            >
              <span className="truncate">
                {t("dispatchOps.bulkAssignShort")}
                {selectedItems.length > 0 ? ` (${selectedItems.length})` : ""}
              </span>
            </Button>
          ) : null}
          <Button
            variant="outline"
            size="sm"
            className={TOOLBAR_BTN_CLASS}
            onClick={() => void load()}
            title={t("common.refresh")}
          >
            <span className="truncate">{t("common.refresh")}</span>
          </Button>
        </div>
      </div>
      <p className="text-sm text-text-muted">
        {t("dispatchOps.queueTotal")}: {filteredItems.length}/{total}
      </p>
      {error ? <FormAlert tone="danger">{error}</FormAlert> : null}
      {filteredItems.length === 0 ? (
        <p className="py-6 text-center text-sm text-text-muted">
          {t("dispatchOps.queueEmpty")}
        </p>
      ) : (
        <div className="overflow-x-auto rounded-xl border border-border-light">
          <table className="min-w-full text-sm">
            <thead className="bg-bg-muted text-text-muted">
              <tr>
                <th className="px-4 py-2 text-start">
                  {canExecute ? (
                    <input
                      type="checkbox"
                      checked={allSelected}
                      onChange={toggleSelectAll}
                      aria-label={t("dispatchOps.selectAll")}
                      className="h-4 w-4 rounded border-border-light"
                    />
                  ) : (
                    "#"
                  )}
                </th>
                <th className="px-4 py-2 text-start">
                  {t("dispatchOps.tracking")}
                </th>
                <th className="px-4 py-2 text-start">
                  {t("dispatchOps.status")}
                </th>
                <th className="px-4 py-2 text-start">
                  {t("dispatchOps.risk")}
                </th>
                <th className="whitespace-nowrap px-3 py-2 text-end">
                  {t("dispatchOps.actions")}
                </th>
              </tr>
            </thead>
            <tbody>
              {filteredItems.map((item) => (
                <tr key={item.id} className="border-t border-border-light">
                  <td className="px-4 py-3">
                    {canExecute ? (
                      <input
                        type="checkbox"
                        checked={selectedIds.includes(item.id)}
                        onChange={() => toggleSelection(item.id)}
                        className="h-4 w-4 rounded border-border-light"
                      />
                    ) : null}
                  </td>
                  <td className="px-4 py-3">
                    <div className="font-medium">{item.tracking_number}</div>
                    <div className="text-xs text-text-muted">
                      {item.description}
                    </div>
                    {item.is_urgent ? (
                      <Badge variant="warning" className="mt-1">
                        {t("dispatchOps.urgent")}
                      </Badge>
                    ) : null}
                  </td>
                  <td className="px-4 py-3">
                    <Badge variant="default">
                      {shipmentStatusLabel(item.status, t)}
                    </Badge>
                  </td>
                  <td className="px-4 py-3">
                    {item.ai_delay_probability >= 0.5 ? (
                      <span className="inline-flex items-center gap-1 text-warning">
                        <AlertTriangle size={14} />
                        {Math.round(item.ai_delay_probability * 100)}%
                      </span>
                    ) : (
                      <span className="text-text-muted">
                        {Math.round(item.ai_delay_probability * 100)}%
                      </span>
                    )}
                  </td>
                  <td className="px-3 py-3">
                    <div className="flex flex-nowrap items-center justify-end gap-0.5">
                      <Button
                        size="sm"
                        variant="outline"
                        className={ROW_ICON_BTN_CLASS}
                        onClick={() => setAssignTarget(item)}
                        title={t("dispatchOps.assign")}
                        aria-label={t("dispatchOps.assign")}
                      >
                        <UserPlus size={15} />
                      </Button>
                      <Button
                        size="sm"
                        variant="ghost"
                        className={ROW_ICON_BTN_CLASS}
                        onClick={() => setEscalateTarget(item)}
                        title={t("dispatchOps.escalate")}
                        aria-label={t("dispatchOps.escalate")}
                      >
                        <Truck size={15} />
                      </Button>
                      <Button
                        size="sm"
                        variant="ghost"
                        className={ROW_ICON_BTN_CLASS}
                        onClick={() => setActivityTarget(item)}
                        title={t("dispatchOps.activityLog")}
                        aria-label={t("dispatchOps.activityLog")}
                      >
                        <History size={15} />
                      </Button>
                      {item.status === "delayed" ? (
                        <Button
                          size="sm"
                          variant="secondary"
                          className={ROW_ICON_BTN_CLASS}
                          disabled={retryingId === item.id}
                          onClick={() => void handleRetrySecondAttempt(item)}
                          title={t("dispatchOps.retrySecondAttempt")}
                          aria-label={t("dispatchOps.retrySecondAttempt")}
                        >
                          {retryingId === item.id ? (
                            <Loader2 size={15} className="animate-spin" />
                          ) : (
                            <RotateCcw size={15} />
                          )}
                        </Button>
                      ) : null}
                      {canManage ? (
                        <>
                          <Button
                            size="sm"
                            variant="outline"
                            className={ROW_ICON_BTN_CLASS}
                            onClick={() => setEditTarget(item)}
                            title={t("common.edit")}
                            aria-label={t("common.edit")}
                          >
                            <Pencil size={15} />
                          </Button>
                          <Button
                            size="sm"
                            variant="danger"
                            className={ROW_ICON_BTN_CLASS}
                            onClick={() => setDeleteTarget(item)}
                            title={t("common.delete")}
                            aria-label={t("common.delete")}
                          >
                            <Trash2 size={15} />
                          </Button>
                        </>
                      ) : null}
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <AssignmentModal
        open={!!assignTarget}
        onClose={() => setAssignTarget(null)}
        shipment={assignTarget}
        onAssigned={() => void load()}
      />
      <EscalationModal
        open={!!escalateTarget}
        onClose={() => setEscalateTarget(null)}
        shipment={escalateTarget}
        onEscalated={() => void load()}
      />
      <DispatchEditShipmentModal
        open={!!editTarget}
        onClose={() => setEditTarget(null)}
        shipment={editTarget}
        onSaved={() => void load()}
      />
      <DispatchActivityModal
        open={!!activityTarget}
        onClose={() => setActivityTarget(null)}
        shipment={activityTarget}
      />
      <BulkAssignModal
        open={bulkOpen}
        onClose={() => setBulkOpen(false)}
        selected={selectedItems}
        onAssigned={() => {
          setSelectedIds([]);
          void load();
        }}
      />
      <CreateShipmentDialog
        open={createOpen}
        onClose={() => setCreateOpen(false)}
        onCreated={() => {
          setCreateOpen(false);
          void load();
        }}
      />
      <ConfirmDialog
        open={!!deleteTarget}
        title={t("dispatchOps.deleteShipment")}
        description={t("dispatchOps.deleteShipmentConfirm")}
        confirmLabel={t("common.delete")}
        confirmVariant="danger"
        loading={deleting}
        onCancel={() => setDeleteTarget(null)}
        onConfirm={() => void handleDeleteShipment()}
      />
    </div>
  );
}
