"use client";

import { useEffect, useState, type ReactNode } from "react";
import { FcGoogle } from "react-icons/fc";
import { FaFacebook, FaMicrosoft, FaXTwitter } from "react-icons/fa6";
import { useLanguage } from "@/context/LanguageContext";
import { API_BASE_URL } from "@/lib/api/http";
import {
  authApi,
  type OAuthIntent,
  type OAuthProviderInfo,
} from "@/lib/api/authApi";

const PROVIDER_ORDER = ["google", "microsoft", "facebook", "x"] as const;

type ProviderId = (typeof PROVIDER_ORDER)[number];

const PROVIDER_LABEL_KEYS: Record<ProviderId, string> = {
  google: "auth.oauth.google",
  microsoft: "auth.oauth.microsoft",
  facebook: "auth.oauth.facebook",
  x: "auth.oauth.x",
};

const PROVIDER_ICONS: Record<ProviderId, ReactNode> = {
  google: <FcGoogle className="h-5 w-5" aria-hidden />,
  microsoft: <FaMicrosoft className="h-5 w-5 text-[#0078D4]" aria-hidden />,
  facebook: <FaFacebook className="h-5 w-5 text-[#1877F2]" aria-hidden />,
  x: <FaXTwitter className="h-5 w-5 text-text-primary" aria-hidden />,
};

interface SocialAuthButtonsProps {
  intent: OAuthIntent;
  className?: string;
}

function providerLabel(
  providerId: ProviderId,
  t: (key: string) => string,
): string {
  return t(PROVIDER_LABEL_KEYS[providerId]);
}

export function SocialAuthButtons({
  intent,
  className = "",
}: SocialAuthButtonsProps) {
  const { t } = useLanguage();
  const [providers, setProviders] = useState<OAuthProviderInfo[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let cancelled = false;
    authApi
      .listOAuthProviders()
      .then((rows) => {
        if (!cancelled) setProviders(rows);
      })
      .catch(() => {
        if (!cancelled) setProviders([]);
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const byId = Object.fromEntries(providers.map((p) => [p.id, p]));

  function handleClick(providerId: ProviderId) {
    const info = byId[providerId];
    if (!info?.enabled) return;
    const url = `${API_BASE_URL}/auth/oauth/${providerId}/start?intent=${intent}`;
    window.location.assign(url);
  }

  return (
    <div className={className}>
      <div className="relative my-6">
        <div className="absolute inset-0 flex items-center" aria-hidden>
          <div className="w-full border-t border-border-light" />
        </div>
        <div className="relative flex justify-center text-xs uppercase tracking-wide">
          <span className="bg-bg-primary/80 px-3 text-text-muted backdrop-blur-sm">
            {t("auth.oauth.divider")}
          </span>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
        {PROVIDER_ORDER.map((providerId) => {
          const info = byId[providerId];
          const implemented =
            info?.implemented ??
            (providerId === "google" || providerId === "microsoft");
          const enabled = info?.enabled ?? false;
          const disabled = loading || !implemented || !enabled;

          let status: string | null = null;
          if (!implemented) {
            status = t("auth.oauth.comingSoon");
          } else if (!enabled && !loading) {
            status = t("auth.oauth.notConfigured");
          }

          return (
            <button
              key={providerId}
              type="button"
              disabled={disabled}
              onClick={() => handleClick(providerId)}
              className={`flex w-full items-center gap-3 rounded-xl border px-3 py-2.5 text-left transition-all sm:px-4 sm:py-3 ${
                disabled
                  ? "cursor-not-allowed border-border-light bg-bg-secondary/50 opacity-70"
                  : "border-border-light bg-bg-secondary/70 text-text-primary hover:border-accent/35 hover:bg-accent/5 hover:shadow-sm"
              }`}
              aria-disabled={disabled}
            >
              <span
                className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-lg border border-border-light bg-white shadow-sm ${
                  disabled ? "grayscale opacity-60" : ""
                }`}
              >
                {PROVIDER_ICONS[providerId]}
              </span>
              <span className="min-w-0 flex-1">
                <span className="block truncate text-sm font-medium leading-tight">
                  {t("auth.oauth.continue")} {providerLabel(providerId, t)}
                </span>
                {status ? (
                  <span className="mt-0.5 block text-[10px] font-medium uppercase tracking-wide text-text-muted">
                    {status}
                  </span>
                ) : null}
              </span>
            </button>
          );
        })}
      </div>
    </div>
  );
}
