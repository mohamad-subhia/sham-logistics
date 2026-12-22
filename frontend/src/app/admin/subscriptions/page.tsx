"use client";

/**
 * Registration subscription queue — pending tenant sign-ups for super-admin review.
 */

import { CreditCard } from "lucide-react";
import { LeadsTable } from "@/components/sales/LeadsTable";
import { PermissionDenied } from "@/components/PermissionDenied";
import { PageHeader } from "@/components/ui/PageHeader";
import { SectionCard } from "@/components/ui/SectionCard";
import { useAuth } from "@/context/AuthContext";
import { useLanguage } from "@/context/LanguageContext";
import { getRoleRedirect } from "@/lib/auth";
import { canAccessSalesCrm } from "@/lib/salesCrmPermissions";

export default function AdminSubscriptionsPage() {
  const { user } = useAuth();
  const { t } = useLanguage();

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

  return (
    <div className="mx-auto max-w-[1400px] space-y-6">
      <PageHeader
        eyebrow={t("subscriptions.eyebrow")}
        eyebrowIcon={CreditCard}
        title={t("subscriptions.title")}
        description={t("subscriptions.desc")}
      />

      <SectionCard
        title={t("subscriptions.pendingTitle")}
        description={t("subscriptions.pendingDesc")}
      >
        <LeadsTable basePath="/admin/crm/leads" registrationOnly />
      </SectionCard>
    </div>
  );
}
