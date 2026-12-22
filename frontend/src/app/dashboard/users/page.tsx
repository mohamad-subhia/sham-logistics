"use client";

import { Users } from "lucide-react";
import { UsersManagementPanel } from "@/components/users/UsersManagementPanel";
import { PermissionDenied } from "@/components/PermissionDenied";
import { PageHeader } from "@/components/ui/PageHeader";
import { SectionCard } from "@/components/ui/SectionCard";
import { useAuth } from "@/context/AuthContext";
import { useLanguage } from "@/context/LanguageContext";
import { getRoleRedirect } from "@/lib/auth";
import { canAccessUsersPage } from "@/lib/userPermissions";

export default function UsersPage() {
  const { user } = useAuth();
  const { t } = useLanguage();

  if (!user) {
    return (
      <div className="flex min-h-[40vh] items-center justify-center text-text-muted">
        {t("common.loadingWorkspace")}
      </div>
    );
  }

  if (!canAccessUsersPage(user)) {
    return <PermissionDenied reason="role" homeHref={getRoleRedirect(user)} />;
  }

  return (
    <div className="mx-auto max-w-[1400px] space-y-6">
      <PageHeader
        eyebrow={t("users.eyebrow")}
        eyebrowIcon={Users}
        title={t("users.title")}
        description={t("users.desc")}
      />

      <SectionCard
        title={t("users.title")}
        description={t("users.desc")}
        icon={Users}
      >
        <UsersManagementPanel currentUser={user} />
      </SectionCard>
    </div>
  );
}
