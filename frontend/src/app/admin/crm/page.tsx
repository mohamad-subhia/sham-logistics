"use client";

/**
 * Platform CRM hub — registration leads, contact inbox, and sales KPIs for super-admin.
 */

import { Briefcase } from "lucide-react";
import { SalesCrmDashboard } from "@/components/sales/SalesCrmDashboard";
import { LeadsTable } from "@/components/sales/LeadsTable";
import { ContactInbox } from "@/components/sales/ContactInbox";
import { PermissionDenied } from "@/components/PermissionDenied";
import { PageHeader } from "@/components/ui/PageHeader";
import { SectionCard } from "@/components/ui/SectionCard";
import { useAuth } from "@/context/AuthContext";
import { useLanguage } from "@/context/LanguageContext";
import { getRoleRedirect } from "@/lib/auth";
import { canAccessSalesCrm } from "@/lib/salesCrmPermissions";

export default function AdminCrmPage() {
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
        eyebrow={t("adminNav.crm")}
        eyebrowIcon={Briefcase}
        title={t("salesCrm.title")}
        description={t("salesCrm.desc")}
      />

      <SectionCard
        title={t("salesCrm.dashboard")}
        description={t("salesCrm.dashboardDesc")}
        icon={Briefcase}
      >
        <SalesCrmDashboard />
      </SectionCard>

      <div className="grid gap-6 lg:grid-cols-2">
        <SectionCard
          title={t("salesCrm.leadsTitle")}
          description={t("salesCrm.leadsDesc")}
        >
          <LeadsTable basePath="/admin/crm/leads" />
        </SectionCard>
        <SectionCard
          title={t("salesCrm.inboxTitle")}
          description={t("salesCrm.inboxDesc")}
        >
          <ContactInbox />
        </SectionCard>
      </div>
    </div>
  );
}
