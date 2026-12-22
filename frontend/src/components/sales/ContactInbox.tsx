"use client";

/**
 * Contact form inquiries inbox — list and reply modal for sales admins.
 */

import { useCallback, useEffect, useState } from "react";
import { Loader2 } from "lucide-react";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { FormAlert } from "@/components/ui/FormAlert";
import { useLanguage } from "@/context/LanguageContext";
import { salesCrmApi, type Inquiry } from "@/lib/api/salesCrmApi";
import { apiErrorFromUnknown } from "@/lib/utils";
import { CustomerReplyModal } from "@/components/sales/CustomerReplyModal";

export function ContactInbox() {
  const { t } = useLanguage();
  const [items, setItems] = useState<Inquiry[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [replyTarget, setReplyTarget] = useState<Inquiry | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const data = await salesCrmApi.getInquiries();
      setItems(data.items);
      setError(null);
    } catch (err) {
      setError(apiErrorFromUnknown(err, t("salesCrm.inboxFailed")));
    } finally {
      setLoading(false);
    }
  }, [t]);

  useEffect(() => {
    void load();
  }, [load]);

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
      {error ? <FormAlert tone="error">{error}</FormAlert> : null}
      {items.length === 0 ? (
        <p className="py-6 text-center text-sm text-text-muted">
          {t("salesCrm.inboxEmpty")}
        </p>
      ) : (
        <div className="overflow-x-auto rounded-xl border border-border-light">
          <table className="min-w-full text-sm">
            <thead className="bg-bg-muted text-text-muted">
              <tr>
                <th className="px-4 py-2 text-start">
                  {t("salesCrm.contact")}
                </th>
                <th className="px-4 py-2 text-start">{t("salesCrm.type")}</th>
                <th className="px-4 py-2 text-start">{t("salesCrm.status")}</th>
                <th className="px-4 py-2 text-end">{t("salesCrm.actions")}</th>
              </tr>
            </thead>
            <tbody>
              {items.map((item) => (
                <tr key={item.id} className="border-t border-border-light">
                  <td className="px-4 py-3">
                    <div className="font-medium">{item.contact_name}</div>
                    <div className="text-xs text-text-muted">{item.email}</div>
                  </td>
                  <td className="px-4 py-3 capitalize">
                    {item.inquiry_type.replace(/_/g, " ")}
                  </td>
                  <td className="px-4 py-3">
                    <Badge
                      variant={item.status === "new" ? "warning" : "default"}
                    >
                      {item.status}
                    </Badge>
                  </td>
                  <td className="px-4 py-3">
                    <div className="flex justify-end gap-2">
                      <Button
                        size="sm"
                        variant="outline"
                        onClick={() => setReplyTarget(item)}
                      >
                        {t("salesCrm.reply")}
                      </Button>
                      <Button
                        size="sm"
                        variant="ghost"
                        onClick={async () => {
                          await salesCrmApi.convertInquiry(item.id);
                          load();
                        }}
                      >
                        {t("salesCrm.convertLead")}
                      </Button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <CustomerReplyModal
        open={!!replyTarget}
        onClose={() => setReplyTarget(null)}
        inquiry={replyTarget}
        onSent={load}
      />
    </div>
  );
}
