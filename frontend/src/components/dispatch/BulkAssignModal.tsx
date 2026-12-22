"use client";

import { useEffect, useMemo, useState } from "react";
import { Loader2 } from "lucide-react";
import { Modal } from "@/components/ui/Modal";
import { Button } from "@/components/ui/Button";
import { useLanguage } from "@/context/LanguageContext";
import { tenantApi } from "@/lib/api/tenantApi";
import { dispatchOpsApi, type QueueItem } from "@/lib/api/dispatchOpsApi";
import { apiErrorFromUnknown } from "@/lib/utils";
import { nativeSelectClassName } from "@/lib/formStyles";

interface DriverOption {
  id: string;
  full_name: string;
  email: string;
}

interface BulkAssignModalProps {
  open: boolean;
  onClose: () => void;
  selected: QueueItem[];
  onAssigned: () => void;
}

export function BulkAssignModal({
  open,
  onClose,
  selected,
  onAssigned,
}: BulkAssignModalProps) {
  const { t } = useLanguage();
  const [drivers, setDrivers] = useState<DriverOption[]>([]);
  const [driverId, setDriverId] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const ids = useMemo(() => selected.map((s) => s.id), [selected]);

  useEffect(() => {
    if (!open) return;
    let cancelled = false;
    (async () => {
      try {
        const members = await tenantApi.listTenantMembers("driver");
        const items = Array.isArray(members) ? members : (members?.items ?? []);
        if (cancelled) return;
        setDrivers(
          items.map((m: { id: string; full_name: string; email: string }) => ({
            id: m.id,
            full_name: m.full_name,
            email: m.email,
          })),
        );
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
    if (!driverId || ids.length === 0) return;
    setLoading(true);
    setError(null);
    try {
      await dispatchOpsApi.bulkAssign(
        ids.map((shipmentId) => ({
          shipment_id: shipmentId,
          driver_id: driverId,
        })),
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
    <Modal open={open} onClose={onClose} title={t("dispatchOps.bulkAssign")}>
      <form onSubmit={handleSubmit} className="space-y-4">
        <p className="text-sm text-text-muted">
          {t("dispatchOps.selectedCount")}: {ids.length}
        </p>
        <label className="block space-y-1">
          <span className="text-sm font-medium">
            {t("dispatchOps.selectDriver")}
          </span>
          <select
            className={nativeSelectClassName}
            value={driverId}
            onChange={(e) => setDriverId(e.target.value)}
            required
          >
            <option value="">{t("dispatchOps.chooseDriver")}</option>
            {drivers.map((d) => (
              <option key={d.id} value={d.id}>
                {d.full_name || d.email}
              </option>
            ))}
          </select>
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
