"use client";

import { useEffect, useState } from "react";
import { Loader2 } from "lucide-react";
import { Modal } from "@/components/ui/Modal";
import { Button } from "@/components/ui/Button";
import { Textarea } from "@/components/ui/Textarea";
import { useLanguage } from "@/context/LanguageContext";
import { tenantApi } from "@/lib/api/tenantApi";
import { apiErrorFromUnknown } from "@/lib/utils";
import type { QueueItem } from "@/lib/api/dispatchOpsApi";

interface DriverOption {
  id: string;
  full_name: string;
  email: string;
}

interface AssignmentModalProps {
  open: boolean;
  onClose: () => void;
  shipment: QueueItem | null;
  onAssigned: () => void;
}

export function AssignmentModal({
  open,
  onClose,
  shipment,
  onAssigned,
}: AssignmentModalProps) {
  const { t } = useLanguage();
  const [drivers, setDrivers] = useState<DriverOption[]>([]);
  const [driverId, setDriverId] = useState("");
  const [note, setNote] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!open) return;
    let cancelled = false;
    (async () => {
      try {
        const members = await tenantApi.listTenantMembers("driver");
        const items = Array.isArray(members) ? members : (members?.items ?? []);
        if (!cancelled) {
          setDrivers(
            items.map(
              (m: { id: string; full_name: string; email: string }) => ({
                id: m.id,
                full_name: m.full_name,
                email: m.email,
              }),
            ),
          );
        }
      } catch {
        if (!cancelled) setDrivers([]);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [open]);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!shipment || !driverId) return;
    setLoading(true);
    setError(null);
    try {
      const { dispatchOpsApi } = await import("@/lib/api/dispatchOpsApi");
      await dispatchOpsApi.reassignShipment(
        shipment.id,
        driverId,
        note || undefined,
      );
      onAssigned();
      onClose();
    } catch (err) {
      setError(apiErrorFromUnknown(err, t("dispatchOps.assignFailed")));
    } finally {
      setLoading(false);
    }
  }

  return (
    <Modal open={open} onClose={onClose} title={t("dispatchOps.assignDriver")}>
      <form onSubmit={handleSubmit} className="space-y-4">
        {shipment ? (
          <p className="text-sm text-text-muted">
            {shipment.tracking_number} — {shipment.description}
          </p>
        ) : null}
        <label className="block space-y-1">
          <span className="text-sm font-medium">
            {t("dispatchOps.selectDriver")}
          </span>
          <select
            className="w-full rounded-lg border border-border bg-surface px-3 py-2 text-sm"
            value={driverId}
            onChange={(e) => setDriverId(e.target.value)}
            required
          >
            <option value="">{t("dispatchOps.chooseDriver")}</option>
            {drivers.map((d) => (
              <option key={d.id} value={d.id}>
                {d.full_name}
              </option>
            ))}
          </select>
        </label>
        <label className="block space-y-1">
          <span className="text-sm font-medium">
            {t("dispatchOps.noteOptional")}
          </span>
          <Textarea
            rows={3}
            value={note}
            onChange={(e) => setNote(e.target.value)}
          />
        </label>
        {error ? <p className="text-sm text-danger">{error}</p> : null}
        <div className="flex justify-end gap-2">
          <Button type="button" variant="ghost" onClick={onClose}>
            {t("common.cancel")}
          </Button>
          <Button type="submit" disabled={loading || !driverId}>
            {loading ? (
              <Loader2 size={16} className="animate-spin" />
            ) : (
              t("dispatchOps.assign")
            )}
          </Button>
        </div>
      </form>
    </Modal>
  );
}
