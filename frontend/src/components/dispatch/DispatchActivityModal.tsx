"use client";

import { useEffect, useState } from "react";
import { Loader2 } from "lucide-react";
import { Modal } from "@/components/ui/Modal";
import { useLanguage } from "@/context/LanguageContext";
import {
  dispatchOpsApi,
  type DispatchActivity,
  type QueueItem,
} from "@/lib/api/dispatchOpsApi";
import { apiErrorFromUnknown } from "@/lib/utils";

interface DispatchActivityModalProps {
  open: boolean;
  onClose: () => void;
  shipment: QueueItem | null;
}

export function DispatchActivityModal({
  open,
  onClose,
  shipment,
}: DispatchActivityModalProps) {
  const { t } = useLanguage();
  const [items, setItems] = useState<DispatchActivity[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!open || !shipment) return;
    let cancelled = false;
    (async () => {
      setLoading(true);
      setError(null);
      try {
        const resp = await dispatchOpsApi.listDispatchActivity({
          shipment_id: shipment.id,
          limit: 100,
        });
        if (!cancelled) setItems(resp.items);
      } catch (err) {
        if (!cancelled)
          setError(apiErrorFromUnknown(err, t("dispatchOps.activityFailed")));
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [open, shipment, t]);

  return (
    <Modal open={open} onClose={onClose} title={t("dispatchOps.activityLog")}>
      {loading ? (
        <div className="flex items-center justify-center gap-2 py-6 text-text-muted">
          <Loader2 size={16} className="animate-spin" />
          {t("common.loading")}
        </div>
      ) : error ? (
        <p className="text-sm text-danger">{error}</p>
      ) : items.length === 0 ? (
        <p className="text-sm text-text-muted">{t("dispatchOps.noItems")}</p>
      ) : (
        <ul className="max-h-80 space-y-2 overflow-auto">
          {items.map((item) => (
            <li
              key={item.id}
              className="rounded-lg border border-border-light p-2"
            >
              <p className="text-xs text-text-muted">
                {new Date(item.created_at).toLocaleString()}
              </p>
              <p className="text-sm font-medium text-text-primary">
                {item.activity_type}
              </p>
            </li>
          ))}
        </ul>
      )}
    </Modal>
  );
}
