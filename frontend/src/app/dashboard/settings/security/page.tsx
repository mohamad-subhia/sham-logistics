"use client";

import { Shield } from "lucide-react";
import { PageHeader } from "@/components/ui/PageHeader";
import { SecuritySettingsPanel } from "@/components/settings/SecuritySettingsPanel";
import { useAuth } from "@/context/AuthContext";
import { useLanguage } from "@/context/LanguageContext";

export default function SecuritySettingsPage() {
  const { user } = useAuth();
  const { t, language } = useLanguage();
  const textAlign = language === "ar" ? "text-right" : "text-left";

  if (!user) {
    return null;
  }

  return (
    <div
      className={`mx-auto max-w-4xl space-y-6 px-4 py-6 sm:px-6 ${textAlign}`}
    >
      <PageHeader
        title={t("security.pageTitle")}
        description={t("security.pageSubtitle")}
        eyebrowIcon={Shield}
        eyebrow={t("sidebar.security")}
      />
      <SecuritySettingsPanel />
    </div>
  );
}
