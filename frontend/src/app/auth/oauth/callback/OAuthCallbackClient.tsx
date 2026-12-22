"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { authApi } from "@/lib/api/authApi";
import { getRoleRedirect, setUser } from "@/lib/auth";
import { sanitizeUserForClient } from "@/lib/sanitizeUser";
import { useLanguage } from "@/context/LanguageContext";

const ERROR_KEYS: Record<string, string> = {
  provider_cancelled: "auth.oauth.error.cancelled",
  invalid_callback: "auth.oauth.error.invalid",
  invalid_state: "auth.oauth.error.invalid",
  unsupported_provider: "auth.oauth.error.unavailable",
  provider_unavailable: "auth.oauth.error.unavailable",
  oauth_failed: "auth.oauth.error.failed",
  account_not_found: "auth.oauth.error.notFound",
  email_not_verified: "auth.oauth.error.emailNotVerified",
  account_disabled: "auth.oauth.error.disabled",
  account_locked: "auth.oauth.error.locked",
  account_conflict: "auth.oauth.error.conflict",
  company_registration_required: "auth.oauth.error.companyRequired",
  token_exchange_failed: "auth.oauth.error.failed",
  profile_fetch_failed: "auth.oauth.error.failed",
};

export default function OAuthCallbackClient() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const { t } = useLanguage();
  const [error, setError] = useState<string | null>(null);
  const [working, setWorking] = useState(true);

  useEffect(() => {
    let cancelled = false;

    async function complete() {
      const errCode = searchParams.get("error");
      const ticket = searchParams.get("ticket");

      if (errCode) {
        const key = ERROR_KEYS[errCode] ?? "auth.oauth.error.failed";
        if (!cancelled) {
          setError(t(key));
          setWorking(false);
        }
        return;
      }

      if (!ticket) {
        if (!cancelled) {
          setError(t("auth.oauth.error.invalid"));
          setWorking(false);
        }
        return;
      }

      try {
        await authApi.exchangeOAuthTicket(ticket);
        const user = sanitizeUserForClient(await authApi.getCurrentUser());
        setUser(user);
        if (!cancelled) {
          router.replace(getRoleRedirect(user));
        }
      } catch {
        if (!cancelled) {
          setError(t("auth.oauth.error.failed"));
          setWorking(false);
        }
      }
    }

    complete();
    return () => {
      cancelled = true;
    };
  }, [router, searchParams, t]);

  return (
    <div className="flex min-h-screen items-center justify-center bg-bg-primary px-4">
      <div className="glass w-full max-w-md rounded-2xl border border-border-light p-8 text-center shadow-2xl">
        {working && !error ? (
          <>
            <p className="text-lg font-semibold text-text-primary">
              {t("auth.oauth.completing")}
            </p>
            <p className="mt-2 text-sm text-text-secondary">
              {t("common.loading")}
            </p>
          </>
        ) : null}
        {error ? (
          <>
            <p className="text-lg font-semibold text-status-danger">{error}</p>
            <div className="mt-6 flex flex-col gap-3 sm:flex-row sm:justify-center">
              <Link
                href="/login"
                className="inline-flex items-center justify-center rounded-lg border border-border-light bg-bg-secondary px-4 py-2 text-sm font-medium text-text-primary hover:bg-bg-card"
              >
                {t("auth.login.title")}
              </Link>
              <Link
                href="/"
                className="inline-flex items-center justify-center rounded-lg bg-accent px-4 py-2 text-sm font-medium text-white hover:bg-accent-light"
              >
                {t("auth.login.backHome")}
              </Link>
            </div>
          </>
        ) : null}
      </div>
    </div>
  );
}
