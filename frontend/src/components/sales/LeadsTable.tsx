"use client";

/**
 * Sales CRM leads grid — optional filter for registration onboarding queue.
 */

import { useEffect, useState } from "react";
import Link from "next/link";
import { Loader2 } from "lucide-react";
import { Badge } from "@/components/ui/Badge";
import { FormAlert } from "@/components/ui/FormAlert";
import { useLanguage } from "@/context/LanguageContext";
import { salesCrmApi, type Lead } from "@/lib/api/salesCrmApi";
import { apiErrorFromUnknown } from "@/lib/utils";

export function LeadsTable({
  basePath = "/admin/crm/leads",
  registrationOnly = false,
}: {
  basePath?: string;
  registrationOnly?: boolean;
}) {
  const { t } = useLanguage();
  const [items, setItems] = useState<Lead[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Load leads; when registrationOnly, hide converted/rejected non-registration rows.
  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const data = await salesCrmApi.getLeads();
        let rows = data.items;
        if (registrationOnly) {
          rows = rows.filter(
            (lead) =>
              lead.lead_source === "registration" &&
              lead.status !== "converted" &&
              lead.status !== "rejected",
          );
        }
        if (!cancelled) setItems(rows);
      } catch (err) {
        if (!cancelled)
          setError(apiErrorFromUnknown(err, t("salesCrm.leadsFailed")));
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [t, registrationOnly]);

  if (loading) {
    return (
      <div className="flex items-center justify-center gap-2 py-8 text-text-muted">
        <Loader2 size={18} className="animate-spin" />
        {t("common.loading")}
      </div>
    );
  }

  if (error) return <FormAlert tone="error">{error}</FormAlert>;

  return (
    <div className="overflow-x-auto rounded-xl border border-border-light">
      <table className="min-w-full text-sm">
        <thead className="bg-bg-muted text-text-muted">
          <tr>
            <th className="px-4 py-2 text-start">{t("salesCrm.lead")}</th>
            <th className="px-4 py-2 text-start">{t("salesCrm.source")}</th>
            <th className="px-4 py-2 text-start">{t("salesCrm.status")}</th>
            {registrationOnly ? (
              <th className="px-4 py-2 text-start">
                {t("activation.eyebrow")}
              </th>
            ) : null}
            <th className="px-4 py-2 text-end">{t("salesCrm.details")}</th>
          </tr>
        </thead>
        <tbody>
          {items.map((lead) => (
            <tr key={lead.id} className="border-t border-border-light">
              <td className="px-4 py-3">
                <div className="font-medium">{lead.contact_name}</div>
                <div className="text-xs text-text-muted">
                  {lead.company_name || lead.email}
                </div>
              </td>
              <td className="px-4 py-3 capitalize">
                {lead.lead_source.replace(/_/g, " ")}
              </td>
              <td className="px-4 py-3">
                <Badge
                  variant={lead.status === "converted" ? "success" : "default"}
                >
                  {lead.status}
                </Badge>
              </td>
              {registrationOnly ? (
                <td className="px-4 py-3 capitalize text-xs">
                  {lead.activation_status?.replace(/_/g, " ") || "—"}
                </td>
              ) : null}
              <td className="px-4 py-3 text-end">
                <Link
                  href={`${basePath}/${lead.id}`}
                  className="text-accent hover:underline"
                >
                  {t("salesCrm.viewLead")}
                </Link>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
