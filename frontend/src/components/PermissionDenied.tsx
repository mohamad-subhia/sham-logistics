"use client";

import Link from "next/link";
import { ShieldOff } from "lucide-react";
import { useLanguage } from "@/context/LanguageContext";
import { cn } from "@/lib/utils";

export type PermissionDeniedReason = "role" | "tenant" | "portal";

interface PermissionDeniedProps {
  reason: PermissionDeniedReason;
  homeHref?: string;
}

const linkBtnOutline =
  "inline-flex items-center justify-center rounded-lg border border-accent/60 px-3 py-1.5 text-sm font-medium text-accent hover:bg-accent/10 transition-colors";
const linkBtnPrimary =
  "inline-flex items-center justify-center rounded-lg bg-brand-primary px-3 py-1.5 text-sm font-medium text-white shadow-soft hover:bg-brand-light dark:bg-accent dark:text-bg-primary dark:hover:bg-accent-light transition-colors";

export function PermissionDenied({
  reason,
  homeHref = "/",
}: PermissionDeniedProps) {
  const { t, language } = useLanguage();

  const titleKey =
    reason === "role"
      ? "forbidden.title.role"
      : reason === "tenant"
        ? "forbidden.title.tenant"
        : "forbidden.title.portal";

  const bodyKey =
    reason === "role"
      ? "forbidden.body.role"
      : reason === "tenant"
        ? "forbidden.body.tenant"
        : "forbidden.body.portal";

  return (
    <div className="min-h-screen flex flex-col items-center justify-center bg-bg-primary px-4 py-16">
      <div className="max-w-md w-full rounded-2xl border border-border-light bg-bg-secondary/80 p-8 text-center shadow-lg backdrop-blur-sm">
        <div
          className={cn(
            "mx-auto mb-5 flex h-14 w-14 items-center justify-center rounded-full",
            "bg-status-warning/15 text-status-warning",
          )}
        >
          <ShieldOff size={28} aria-hidden />
        </div>
        <h1 className="text-xl font-bold text-text-primary">{t(titleKey)}</h1>
        <p className="mt-3 text-sm text-text-secondary leading-relaxed">
          {t(bodyKey)}
        </p>
        <div className="mt-8 flex flex-col sm:flex-row gap-3 justify-center">
          <Link href={homeHref} className={linkBtnOutline}>
            {t("forbidden.backHome")}
          </Link>
          <Link href="/login" className={linkBtnPrimary}>
            {t("forbidden.goLogin")}
          </Link>
        </div>
        <p className="mt-6 text-[11px] text-text-muted">
          {language === "ar"
            ? "إذا كان هذا خطأ، راجع مسؤول مؤسستك."
            : "If this is a mistake, contact your organization admin."}
        </p>
      </div>
    </div>
  );
}
