"use client";

import { Bell } from "lucide-react";

import { NotificationUnavailablePanel } from "@/components/notifications/NotificationUnavailablePanel";
import { NotificationsTable } from "@/components/notifications/NotificationsTable";
import { PermissionDenied } from "@/components/PermissionDenied";
import { PageHeader } from "@/components/ui/PageHeader";
import { SectionCard } from "@/components/ui/SectionCard";
import { StatPill } from "@/components/ui/StatPill";
import { useAuth } from "@/context/AuthContext";
import { useLanguage } from "@/context/LanguageContext";
import { getRoleRedirect } from "@/lib/auth";
import { NOTIFICATION_API_AVAILABLE } from "@/lib/api/notificationApi";
import {
  canAccessNotificationsPage,
  canRetryNotifications,
  isNotificationReadOnlyUser,
} from "@/lib/notificationPermissions";

export default function NotificationsPage() {
  const { user } = useAuth();
  const { t } = useLanguage();

  if (!user) {
    return (
      <div className="flex min-h-[40vh] items-center justify-center text-text-muted">
        {t("common.loadingWorkspace")}
      </div>
    );
  }

  if (!canAccessNotificationsPage(user)) {
    return <PermissionDenied reason="role" homeHref={getRoleRedirect(user)} />;
  }

  const readOnly = isNotificationReadOnlyUser(user);
  const allowRetry = canRetryNotifications(user);

  return (
    <div className="mx-auto max-w-[1400px] space-y-6">
      <PageHeader
        eyebrow={t("notifications.eyebrow")}
        eyebrowIcon={Bell}
        title={t("notifications.title")}
        description={t("notifications.desc")}
        meta={
          readOnly ? (
            <StatPill
              label={t("common.status")}
              value={t("warehouse.readOnly")}
              tone="info"
            />
          ) : undefined
        }
      />

      <SectionCard
        title={t("notifications.deliveryHistory")}
        description={t("notifications.deliveryHistoryDesc")}
        icon={Bell}
        tone="accent"
      >
        {NOTIFICATION_API_AVAILABLE ? (
          <NotificationsTable readOnly={readOnly} allowRetry={allowRetry} />
        ) : (
          <NotificationUnavailablePanel />
        )}
      </SectionCard>
    </div>
  );
}
