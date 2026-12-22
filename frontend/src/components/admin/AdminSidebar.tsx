"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  Activity,
  Bell,
  Briefcase,
  Building2,
  ChevronRight,
  LayoutDashboard,
  Receipt,
  Shield,
  Sparkles,
  X,
  type LucideIcon,
} from "lucide-react";
import { useLanguage } from "@/context/LanguageContext";
import { BrandLogo } from "@/components/ui/BrandLogo";

interface AdminNavItem {
  href: string;
  labelKey: string;
  icon: LucideIcon;
}

const ADMIN_NAV: AdminNavItem[] = [
  { href: "/admin", labelKey: "adminNav.controlCenter", icon: LayoutDashboard },
  { href: "/admin/alerts", labelKey: "adminNav.alerts", icon: Bell },
  { href: "/admin/crm", labelKey: "adminNav.crm", icon: Briefcase },
  {
    href: "/admin/subscriptions",
    labelKey: "subscriptions.nav",
    icon: Building2,
  },
  { href: "/admin/analytics", labelKey: "adminNav.analytics", icon: Activity },
  {
    href: "/admin/ai-command-center",
    labelKey: "adminNav.aiCommand",
    icon: Sparkles,
  },
  { href: "/admin/audit", labelKey: "adminNav.audit", icon: Shield },
  { href: "/admin/billing", labelKey: "adminNav.billing", icon: Receipt },
];

interface AdminSidebarProps {
  mobileOpen?: boolean;
  onMobileClose?: () => void;
}

export function AdminSidebar({
  mobileOpen = false,
  onMobileClose,
}: AdminSidebarProps) {
  const pathname = usePathname();
  const { t, language } = useLanguage();
  const isRtl = language === "ar";

  const nav = (
    <nav className="flex flex-1 flex-col gap-1 px-3 py-4">
      <p className="mb-2 px-3 text-[11px] font-semibold uppercase tracking-wider text-text-muted">
        {t("adminNav.platform")}
      </p>
      {ADMIN_NAV.map((item) => {
        const active =
          pathname === item.href ||
          (item.href !== "/admin" && pathname.startsWith(item.href));
        const Icon = item.icon;
        return (
          <Link
            key={item.href}
            href={item.href}
            onClick={onMobileClose}
            className={`flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium transition-colors ${
              active
                ? "bg-accent/15 text-accent"
                : "text-text-secondary hover:bg-bg-secondary hover:text-text-primary"
            }`}
          >
            <Icon size={18} className="shrink-0" />
            <span className="flex-1">{t(item.labelKey)}</span>
            {active ? (
              <ChevronRight
                size={14}
                className={`shrink-0 opacity-60 ${isRtl ? "rotate-180" : ""}`}
              />
            ) : null}
          </Link>
        );
      })}
    </nav>
  );

  return (
    <>
      <aside className="hidden w-64 shrink-0 flex-col border-e border-border-light bg-bg-secondary/80 backdrop-blur-xl lg:flex">
        <div className="flex h-16 items-center border-b border-border-light px-4">
          <BrandLogo size="sm" />
        </div>
        {nav}
      </aside>

      {mobileOpen ? (
        <div className="fixed inset-0 z-50 lg:hidden">
          <button
            type="button"
            className="absolute inset-0 bg-black/50"
            aria-label={t("common.close")}
            onClick={onMobileClose}
          />
          <aside className="relative flex h-full w-72 max-w-[85vw] flex-col bg-bg-secondary shadow-xl">
            <div className="flex h-16 items-center justify-between border-b border-border-light px-4">
              <BrandLogo size="sm" />
              <button
                type="button"
                onClick={onMobileClose}
                className="text-text-muted"
              >
                <X size={20} />
              </button>
            </div>
            {nav}
          </aside>
        </div>
      ) : null}
    </>
  );
}
