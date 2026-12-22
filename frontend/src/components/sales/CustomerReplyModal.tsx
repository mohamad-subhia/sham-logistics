"use client";

import { useState } from "react";
import { Loader2 } from "lucide-react";
import { Button } from "@/components/ui/Button";
import { Textarea } from "@/components/ui/Textarea";
import { FormAlert } from "@/components/ui/FormAlert";
import { Modal } from "@/components/ui/Modal";
import { useLanguage } from "@/context/LanguageContext";
import { salesCrmApi } from "@/lib/api/salesCrmApi";
import { apiErrorFromUnknown } from "@/lib/utils";
import type { Inquiry } from "@/lib/api/salesCrmApi";

interface CustomerReplyModalProps {
  open: boolean;
  onClose: () => void;
  inquiry: Inquiry | null;
  onSent: () => void;
}

export function CustomerReplyModal({
  open,
  onClose,
  inquiry,
  onSent,
}: CustomerReplyModalProps) {
  const { t } = useLanguage();
  const [message, setMessage] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!inquiry) return;
    setLoading(true);
    setError(null);
    try {
      await salesCrmApi.respondToInquiry(inquiry.id, message, true);
      onSent();
      onClose();
      setMessage("");
    } catch (err) {
      setError(apiErrorFromUnknown(err, t("salesCrm.replyFailed")));
    } finally {
      setLoading(false);
    }
  }

  return (
    <Modal open={open} onClose={onClose} title={t("salesCrm.replyToCustomer")}>
      <form onSubmit={handleSubmit} className="space-y-4">
        {inquiry ? (
          <p className="text-sm text-text-muted">
            {inquiry.contact_name} — {inquiry.email}
          </p>
        ) : null}
        <Textarea
          rows={5}
          value={message}
          onChange={(e) => setMessage(e.target.value)}
          required
          placeholder={t("salesCrm.replyPlaceholder")}
        />
        {error ? <FormAlert tone="error">{error}</FormAlert> : null}
        <div className="flex justify-end gap-2">
          <Button type="button" variant="ghost" onClick={onClose}>
            {t("common.cancel")}
          </Button>
          <Button type="submit" disabled={loading || !message.trim()}>
            {loading ? (
              <Loader2 size={16} className="animate-spin" />
            ) : (
              t("salesCrm.sendReply")
            )}
          </Button>
        </div>
      </form>
    </Modal>
  );
}
