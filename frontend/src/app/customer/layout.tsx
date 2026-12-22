"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { ProtectedRoute } from "@/components/ProtectedRoute";
import { BrandLogo } from "@/components/ui/BrandLogo";
import { LanguageSwitcher } from "@/components/ui/LanguageSwitcher";
import { Button } from "@/components/ui/Button";
import { useAuth } from "@/context/AuthContext";
import { useLanguage } from "@/context/LanguageContext";

export default function CustomerPortalLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  const router = useRouter();
  const { user, logout } = useAuth();
  const { language } = useLanguage();

  const label = language === "ar" ? "لوحة المستلم" : "Recipient shipments";

  return (
    <ProtectedRoute allowedRoles={["customer"]} portalOnly>
      <div className="min-h-screen bg-bg-primary flex flex-col">
        <header className="shrink-0 border-b border-border-light bg-bg-primary/95 backdrop-blur sticky top-0 z-20 px-4 py-3 md:px-8 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-4">
            <Link href="/customer" aria-label={label}>
              <BrandLogo size="sm" />
            </Link>
            <span className="text-xs font-semibold uppercase tracking-wide text-accent">
              {label}
            </span>
          </div>
          <div className="flex items-center gap-3">
            <LanguageSwitcher variant="compact" />
            <span className="text-sm text-text-secondary hidden sm:inline truncate max-w-[160px]">
              {user?.email}
            </span>
            <Button
              variant="outline"
              size="sm"
              onClick={async () => {
                await logout();
                router.push("/login");
              }}
            >
              {language === "ar" ? "خروج" : "Log out"}
            </Button>
          </div>
        </header>
        <main className="flex-1 p-4 md:p-8 max-w-5xl mx-auto w-full">
          {children}
        </main>
      </div>
    </ProtectedRoute>
  );
}
