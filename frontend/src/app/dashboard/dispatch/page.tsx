"use client";

import { Radio, Truck } from "lucide-react";
import { DispatchBoard } from "@/components/dispatch/DispatchBoard";
import { DispatchManagerDashboard } from "@/components/dispatch/DispatchManagerDashboard";
import { DispatchQueue } from "@/components/dispatch/DispatchQueue";
import { ActiveDriversMap } from "@/components/dispatch/ActiveDriversMap";
import { PermissionDenied } from "@/components/PermissionDenied";
import { PageHeader } from "@/components/ui/PageHeader";
import { SectionCard } from "@/components/ui/SectionCard";
import { useAuth } from "@/context/AuthContext";
import { useLanguage } from "@/context/LanguageContext";
import { getRoleRedirect } from "@/lib/auth";
import {
  canAccessDispatchOps,
  shouldShowDispatchManagerDashboard,
} from "@/lib/dispatchOpsPermissions";

export default function DispatchOperationsPage() {
  const { user } = useAuth();
  const { t } = useLanguage();

  if (!user) {
    return (
      <div className="flex min-h-[40vh] items-center justify-center text-text-muted">
        {t("common.loadingWorkspace")}
      </div>
    );
  }

  if (!canAccessDispatchOps(user)) {
    return <PermissionDenied reason="role" homeHref={getRoleRedirect(user)} />;
  }

  const managerView = shouldShowDispatchManagerDashboard(user);

  return (
    <div className="mx-auto max-w-[1400px] space-y-6">
      <PageHeader
        eyebrow={t("dispatchOps.eyebrow")}
        eyebrowIcon={Truck}
        title={t("dispatchOps.title")}
        description={t("dispatchOps.desc")}
      />

      <SectionCard
        title={t("dispatchOps.realtimeBoard")}
        description={t("dispatchOps.realtimeBoardDesc")}
        icon={Radio}
      >
        <DispatchBoard />
      </SectionCard>

      {managerView ? (
        <SectionCard
          title={t("dispatchOps.managerDashboard")}
          description={t("dispatchOps.managerDashboardDesc")}
          icon={Truck}
        >
          <DispatchManagerDashboard />
        </SectionCard>
      ) : null}

      <div className="grid gap-6 xl:grid-cols-2">
        <SectionCard
          title={t("dispatchOps.queueTitle")}
          description={t("dispatchOps.queueDesc")}
        >
          <DispatchQueue />
        </SectionCard>
        <SectionCard
          title={t("dispatchOps.mapTitle")}
          description={t("dispatchOps.mapDesc")}
        >
          <ActiveDriversMap />
        </SectionCard>
      </div>
    </div>
  );
}
