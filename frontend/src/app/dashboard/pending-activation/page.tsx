"use client";

import { useCallback, useEffect, useState } from "react";
import {
  Clock,
  CreditCard,
  FileText,
  Mail,
  ShieldCheck,
  XCircle,
} from "lucide-react";
import { Badge } from "@/components/ui/Badge";
import { PageHeader } from "@/components/ui/PageHeader";
import { SectionCard } from "@/components/ui/SectionCard";
import { Button } from "@/components/ui/Button";
import { FormAlert } from "@/components/ui/FormAlert";
import { useAuth } from "@/context/AuthContext";
import { useLanguage } from "@/context/LanguageContext";
import { authApi, type ActivationStatus } from "@/lib/api/authApi";
import { apiErrorFromUnknown } from "@/lib/utils";

const STATUS_VARIANT: Record<
  string,
  "default" | "success" | "warning" | "danger"
> = {
  submitted: "default",
  sales_review: "warning",
  pending_admin: "warning",
  approved: "success",
  rejected: "danger",
};

export default function PendingActivationPage() {
  const { user, logout, refreshUser } = useAuth();
  const { t } = useLanguage();
  const [status, setStatus] = useState<ActivationStatus | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  const loadStatus = useCallback(async () => {
    setLoading(true);
    try {
      const data = await authApi.getActivationStatus();
      setStatus(data);
      setError(null);
      if (!data.pending_activation) {
        await refreshUser();
      }
    } catch (err) {
      setError(apiErrorFromUnknown(err, t("activation.loadFailed")));
    } finally {
      setLoading(false);
    }
  }, [refreshUser, t]);

  useEffect(() => {
    loadStatus();
  }, [loadStatus]);

  const activationKey = status?.activation_status || "submitted";
  const isRejected = activationKey === "rejected";

  return (
    <div className="mx-auto max-w-2xl space-y-6">
      <PageHeader
        eyebrow={t("activation.eyebrow")}
        eyebrowIcon={isRejected ? XCircle : Clock}
        title={
          isRejected ? t("activation.rejectedTitle") : t("activation.title")
        }
        description={
          isRejected ? t("activation.rejectedDesc") : t("activation.desc")
        }
      />

      {error ? <FormAlert tone="error">{error}</FormAlert> : null}

      {status ? (
        <SectionCard title={t("activation.statusTitle")} icon={ShieldCheck}>
          <div className="flex flex-wrap items-center gap-2">
            <Badge variant={STATUS_VARIANT[activationKey] || "default"}>
              {t(`activation.status.${activationKey}`)}
            </Badge>
            {status.requested_plan ? (
              <Badge variant="default">
                {t("activation.plan")}: {status.requested_plan}
              </Badge>
            ) : null}
            {status.billing_cycle ? (
              <Badge variant="default">{status.billing_cycle}</Badge>
            ) : null}
            {status.subscription_status ? (
              <Badge variant="default">
                {t("activation.subscription")}: {status.subscription_status}
              </Badge>
            ) : null}
          </div>
          {status.rejection_reason ? (
            <FormAlert tone="error" className="mt-4">
              {status.rejection_reason}
            </FormAlert>
          ) : null}
        </SectionCard>
      ) : null}

      <SectionCard title={t("activation.stepsTitle")} icon={ShieldCheck}>
        <ol className="space-y-3 text-sm text-text-secondary">
          <li className="flex gap-3">
            <span className="mt-0.5 flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-accent/15 text-xs font-semibold text-accent">
              1
            </span>
            <span>{t("activation.step1")}</span>
          </li>
          <li className="flex gap-3">
            <span className="mt-0.5 flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-accent/15 text-xs font-semibold text-accent">
              2
            </span>
            <span>{t("activation.step2")}</span>
          </li>
          <li className="flex gap-3">
            <span className="mt-0.5 flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-accent/15 text-xs font-semibold text-accent">
              3
            </span>
            <span>{t("activation.step3")}</span>
          </li>
        </ol>
      </SectionCard>

      {status ? (
        <div className="grid gap-4 sm:grid-cols-2">
          <SectionCard title={t("activation.documentsTitle")} icon={FileText}>
            <p className="text-sm text-text-secondary">
              {status.documents_count > 0
                ? t("activation.documentsCount").replace(
                    "{count}",
                    String(status.documents_count),
                  )
                : t("activation.noDocuments")}
            </p>
          </SectionCard>
          <SectionCard title={t("activation.billingTitle")} icon={CreditCard}>
            <p className="text-sm text-text-secondary">
              {status.subscription_status || t("activation.trialPending")}
            </p>
          </SectionCard>
        </div>
      ) : null}

      {user?.email ? (
        <SectionCard title={t("activation.accountTitle")} icon={Mail}>
          <p className="text-sm text-text-secondary">
            {t("activation.accountEmail")}{" "}
            <span className="font-medium text-text-primary">{user.email}</span>
          </p>
        </SectionCard>
      ) : null}

      <div className="flex flex-wrap gap-3">
        <Button onClick={() => loadStatus()} isLoading={loading}>
          {t("activation.refresh")}
        </Button>
        <Button variant="outline" onClick={() => logout()}>
          {t("activation.signOut")}
        </Button>
      </div>
    </div>
  );
}
