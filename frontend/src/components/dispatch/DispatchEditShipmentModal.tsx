"use client";

import { useEffect, useState } from "react";
import { Loader2 } from "lucide-react";
import { Modal } from "@/components/ui/Modal";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";
import { Textarea } from "@/components/ui/Textarea";
import { useLanguage } from "@/context/LanguageContext";
import { dispatchOpsApi, type QueueItem } from "@/lib/api/dispatchOpsApi";
import { apiErrorFromUnknown } from "@/lib/utils";

interface DispatchEditShipmentModalProps {
  open: boolean;
  onClose: () => void;
  shipment: QueueItem | null;
  onSaved: () => void;
}

export function DispatchEditShipmentModal({
  open,
  onClose,
  shipment,
  onSaved,
}: DispatchEditShipmentModalProps) {
  const { t } = useLanguage();
  const [description, setDescription] = useState("");
  const [notes, setNotes] = useState("");
  const [isUrgent, setIsUrgent] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!open || !shipment) return;
    setDescription(shipment.description ?? "");
    setNotes("");
    setIsUrgent(Boolean(shipment.is_urgent));
    setError(null);
  }, [open, shipment]);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!shipment) return;
    setLoading(true);
    setError(null);
    try {
      await dispatchOpsApi.updateDispatchShipment(shipment.id, {
        description,
        notes,
        is_urgent: isUrgent,
      });
      onSaved();
      onClose();
    } catch (err) {
      setError(apiErrorFromUnknown(err, t("dispatchOps.updateFailed")));
    } finally {
      setLoading(false);
    }
  }

  return (
    <Modal open={open} onClose={onClose} title={t("dispatchOps.editShipment")}>
      <form onSubmit={handleSubmit} className="space-y-4">
        {shipment ? (
          <p className="text-sm text-text-muted">{shipment.tracking_number}</p>
        ) : null}
        <Input
          value={description}
          onChange={(e) => setDescription(e.target.value)}
          placeholder={t("create.field.description")}
          required
        />
        <Textarea
          rows={3}
          value={notes}
          onChange={(e) => setNotes(e.target.value)}
          placeholder={t("dispatchOps.noteOptional")}
        />
        <label className="flex items-center gap-2 text-sm text-text-primary">
          <input
            type="checkbox"
            className="h-4 w-4 rounded border-border-light"
            checked={isUrgent}
            onChange={(e) => setIsUrgent(e.target.checked)}
          />
          {t("dispatchOps.urgent")}
        </label>
        {error ? <p className="text-sm text-danger">{error}</p> : null}
        <div className="flex justify-end gap-2">
          <Button type="button" variant="ghost" onClick={onClose}>
            {t("common.cancel")}
          </Button>
          <Button type="submit" disabled={loading || !description.trim()}>
            {loading ? (
              <Loader2 size={16} className="animate-spin" />
            ) : (
              t("common.save")
            )}
          </Button>
        </div>
      </form>
    </Modal>
  );
}
