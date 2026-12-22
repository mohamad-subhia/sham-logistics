"use client";

import Link from "next/link";
import { ArrowLeft, ArrowRight } from "lucide-react";
import { BrandLogo } from "@/components/ui/BrandLogo";
import { LanguageSwitcher } from "@/components/ui/LanguageSwitcher";
import { PricingSection } from "@/components/pricing/PricingSection";
import { useLanguage } from "@/context/LanguageContext";

export default function PricingPage() {
  const { t, language } = useLanguage();
  const HomeArrow = language === "ar" ? ArrowRight : ArrowLeft;

  return (
    <div className="min-h-screen bg-bg-primary">
      <header className="sticky top-0 z-40 border-b border-border-light bg-bg-primary/90 backdrop-blur-md">
        <div className="mx-auto flex max-w-7xl items-center justify-between px-4 py-4 sm:px-6 lg:px-8">
          <BrandLogo size="sm" href="/" />
          <div className="flex items-center gap-4">
            <Link
              href="/"
              className="hidden items-center gap-2 text-sm text-text-secondary hover:text-accent sm:flex"
            >
              <HomeArrow size={16} />
              {t("auth.login.backHome")}
            </Link>
            <Link
              href="/login"
              className="text-sm text-text-secondary hover:text-accent"
            >
              {t("auth.login.title")}
            </Link>
            <LanguageSwitcher variant="compact" />
          </div>
        </div>
      </header>

      <PricingSection showComparison className="pt-12" />

      <section className="border-t border-border-light py-12 px-4 text-center">
        <p className="text-text-secondary mb-4">{t("pricing.pageCta")}</p>
        <Link
          href="/register/onboarding?plan=pro&cycle=monthly"
          className="text-accent font-medium hover:underline"
        >
          {t("pricing.pageCtaLink")}
        </Link>
      </section>
    </div>
  );
}
