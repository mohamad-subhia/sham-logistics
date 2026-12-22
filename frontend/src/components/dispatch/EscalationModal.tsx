"use client";

import { useState } from "react";
import { Loader2 } from "lucide-react";
import { Modal } from "@/components/ui/Modal";
import { Button } from "@/components/ui/Button";
import { Textarea } from "@/components/ui/Textarea";
import { useLanguage } from "@/context/LanguageContext";
import { dispatchOpsApi } from "@/lib/api/dispatchOpsApi";
import { apiErrorFromUnknown } from "@/lib/utils";
import type { QueueItem } from "@/lib/api/dispatchOpsApi";

interface EscalationModalProps {
  open: boolean;
  onClose: () => void;
  shipment: QueueItem | null;
  onEscalated: () => void;
}

export function EscalationModal({
  open,
  onClose,
  shipment,
  onEscalated,
}: EscalationModalProps) {
  const { t } = useLanguage();
  const [reason, setReason] = useState("");
  const [priority, setPriority] = useState("medium");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!shipment) return;
    setLoading(true);
    setError(null);
    try {
      await dispatchOpsApi.createEscalation({
        shipment_id: shipment.id,
        reason,
        priority,
      });
      onEscalated();
      onClose();
      setReason("");
    } catch (err) {
      setError(apiErrorFromUnknown(err, t("dispatchOps.escalationFailed")));
    } finally {
      setLoading(false);
    }
  }

  return (
    <Modal
      open={open}
      onClose={onClose}
      title={t("dispatchOps.escalateShipment")}
    >
      <form onSubmit={handleSubmit} className="space-y-4">
        {shipment ? (
          <p className="text-sm text-text-muted">
            {shipment.tracking_number} — {shipment.description}
          </p>
        ) : null}
        <label className="block space-y-1">
          <span className="text-sm font-medium">
            {t("dispatchOps.escalationReason")}
          </span>
          <Textarea
            rows={3}
            value={reason}
            onChange={(e) => setReason(e.target.value)}
            required
          />
        </label>
        <label className="block space-y-1">
          <span className="text-sm font-medium">
            {t("dispatchOps.priority")}
          </span>
          <select
            className="w-full rounded-lg border border-border bg-surface px-3 py-2 text-sm"
            value={priority}
            onChange={(e) => setPriority(e.target.value)}
          >
            <option value="low">{t("dispatchOps.priorityLow")}</option>
            <option value="medium">{t("dispatchOps.priorityMedium")}</option>
            <option value="high">{t("dispatchOps.priorityHigh")}</option>
            <option value="critical">
              {t("dispatchOps.priorityCritical")}
            </option>
          </select>
        </label>
        {error ? <p className="text-sm text-danger">{error}</p> : null}
        <div className="flex justify-end gap-2">
          <Button type="button" variant="ghost" onClick={onClose}>
            {t("common.cancel")}
          </Button>
          <Button type="submit" disabled={loading || !reason.trim()}>
            {loading ? (
              <Loader2 size={16} className="animate-spin" />
            ) : (
              t("dispatchOps.escalate")
            )}
          </Button>
        </div>
      </form>
    </Modal>
  );
}
