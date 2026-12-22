"use client";

/**
 * Admin lead detail — status workflow, activation approve/reject, activity timeline.
 */

import { useCallback, useEffect, useState } from "react";
import { useParams } from "next/navigation";
import { Loader2 } from "lucide-react";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { FormAlert } from "@/components/ui/FormAlert";
import { Input } from "@/components/ui/Input";
import { PageHeader } from "@/components/ui/PageHeader";
import { SectionCard } from "@/components/ui/SectionCard";
import { PermissionDenied } from "@/components/PermissionDenied";
import { useAuth } from "@/context/AuthContext";
import { useLanguage } from "@/context/LanguageContext";
import { getRoleRedirect } from "@/lib/auth";
import {
  salesCrmApi,
  type ActivityItem,
  type Lead,
} from "@/lib/api/salesCrmApi";
import {
  canAccessSalesCrm,
  canApproveTenantActivation,
} from "@/lib/salesCrmPermissions";
import { apiErrorFromUnknown } from "@/lib/utils";

const STATUSES = ["new", "contacted", "qualified"] as const;

export default function AdminLeadDetailsPage() {
  const { user } = useAuth();
  const { t } = useLanguage();
  const params = useParams();
  const leadId = params.id as string;
  const [lead, setLead] = useState<Lead | null>(null);
  const [activity, setActivity] = useState<ActivityItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [rejectReason, setRejectReason] = useState("");
  const [actionLoading, setActionLoading] = useState(false);

  const load = useCallback(async () => {
    if (!leadId) return;
    setLoading(true);
    try {
      const [l, a] = await Promise.all([
        salesCrmApi.getLead(leadId),
        salesCrmApi.getLeadActivity(leadId),
      ]);
      setLead(l);
      setActivity(a);
      setError(null);
    } catch (err) {
      setError(apiErrorFromUnknown(err, t("salesCrm.leadFailed")));
    } finally {
      setLoading(false);
    }
  }, [leadId, t]);

  useEffect(() => {
    void load();
  }, [load]);

  if (!user) {
    return (
      <div className="flex min-h-[40vh] items-center justify-center text-text-muted">
        {t("common.loadingWorkspace")}
      </div>
    );
  }

  if (!canAccessSalesCrm(user)) {
    return <PermissionDenied reason="role" homeHref={getRoleRedirect(user)} />;
  }

  if (loading) {
    return (
      <div className="flex items-center justify-center gap-2 py-12 text-text-muted">
        <Loader2 size={18} className="animate-spin" />
        {t("common.loading")}
      </div>
    );
  }

  if (error || !lead)
    return error ? <FormAlert tone="error">{error}</FormAlert> : null;

  const isRegistration = Boolean(lead.registration_tenant_id);
  const activationStatus = lead.activation_status || "submitted";

  return (
    <div className="mx-auto max-w-[900px] space-y-6">
      <PageHeader
        title={lead.contact_name}
        description={lead.company_name || lead.email}
      />

      <SectionCard title={t("salesCrm.leadDetails")}>
        <div className="space-y-3 text-sm">
          <div className="flex flex-wrap gap-2">
            <Badge>{lead.status}</Badge>
            <Badge variant="default">{lead.lead_source}</Badge>
            {lead.requested_plan ? (
              <Badge variant="default">
                {lead.requested_plan} / {lead.billing_cycle || "monthly"}
              </Badge>
            ) : null}
            {isRegistration ? (
              <Badge variant="warning">
                {t(`activation.status.${activationStatus}`)}
              </Badge>
            ) : null}
          </div>
          {lead.phone ? (
            <p>
              {t("landing.contact.phone")}: {lead.phone}
            </p>
          ) : null}
          <p>{lead.message}</p>
          {lead.rejection_reason ? (
            <FormAlert tone="error">{lead.rejection_reason}</FormAlert>
          ) : null}

          <div className="flex flex-wrap gap-2 pt-2">
            {STATUSES.map((status) => (
              <Button
                key={status}
                size="sm"
                variant={lead.status === status ? "primary" : "outline"}
                onClick={async () => {
                  await salesCrmApi.updateLeadStatus(leadId, status);
                  load();
                }}
              >
                {status}
              </Button>
            ))}
          </div>

          {canApproveTenantActivation(user) && !lead.converted_tenant_id ? (
            <div className="mt-4 space-y-3 border-t border-border-light pt-4">
              <p className="font-medium">{t("subscriptions.workflowTitle")}</p>
              <p className="text-xs text-text-muted">{t("salesCrm.approveTenantHint")}</p>
              <div className="flex flex-wrap gap-2">
                {isRegistration ? (
                  <Button
                    variant="outline"
                    disabled={
                      actionLoading || activationStatus === "pending_admin"
                    }
                    onClick={async () => {
                      setActionLoading(true);
                      try {
                        await salesCrmApi.submitForAdmin(leadId);
                        await load();
                      } finally {
                        setActionLoading(false);
                      }
                    }}
                  >
                    {t("subscriptions.submitForAdmin")}
                  </Button>
                ) : null}
                <Button
                  disabled={actionLoading}
                  onClick={async () => {
                    setActionLoading(true);
                    try {
                      await salesCrmApi.approveTenant(leadId);
                      await load();
                    } catch (err) {
                      setError(apiErrorFromUnknown(err, t("salesCrm.approveFailed")));
                    } finally {
                      setActionLoading(false);
                    }
                  }}
                >
                  {t("salesCrm.approveTenant")}
                </Button>
              </div>
              {isRegistration ? (
                <div className="flex flex-wrap gap-2">
                  <Input
                    placeholder={t("subscriptions.rejectReason")}
                    value={rejectReason}
                    onChange={(e) => setRejectReason(e.target.value)}
                    className="max-w-md"
                  />
                  <Button
                    variant="outline"
                    disabled={actionLoading || rejectReason.trim().length < 3}
                    onClick={async () => {
                      setActionLoading(true);
                      try {
                        await salesCrmApi.rejectRegistration(
                          leadId,
                          rejectReason.trim(),
                        );
                        setRejectReason("");
                        await load();
                      } finally {
                        setActionLoading(false);
                      }
                    }}
                  >
                    {t("subscriptions.reject")}
                  </Button>
                </div>
              ) : null}
            </div>
          ) : null}
        </div>
      </SectionCard>

      <SectionCard title={t("salesCrm.timeline")}>
        <ul className="space-y-3">
          {activity.map((a) => (
            <li
              key={a.id}
              className="rounded-lg border border-border-light p-3 text-sm"
            >
              <div className="font-medium capitalize">
                {a.activity_type.replace(/_/g, " ")}
              </div>
              <div className="text-xs text-text-muted">
                {new Date(a.created_at).toLocaleString()}
              </div>
            </li>
          ))}
        </ul>
      </SectionCard>
    </div>
  );
}
