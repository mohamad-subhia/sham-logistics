"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  BarChart3,
  Bell,
  ChevronRight,
  ClipboardList,
  LayoutDashboard,
  LifeBuoy,
  Package,
  Receipt,
  ScanLine,
  Settings,
  Shield,
  Sparkles,
  Truck,
  Users,
  Warehouse,
  X,
  type LucideIcon,
} from "lucide-react";
import { useAuth } from "@/context/AuthContext";
import { useDisplayCurrency } from "@/context/DisplayCurrencyContext";
import { useLanguage } from "@/context/LanguageContext";
import { useWorkspacePlan } from "@/context/WorkspacePlanContext";
import { BrandLogo } from "@/components/ui/BrandLogo";
import type { UserRole } from "@/types/index";
import { userHasAllowedRole } from "@/lib/roleAccess";
import { canAccessSettingsPage } from "@/lib/settingsPermissions";
import { canAccessBillingPage } from "@/lib/billingPermissions";
import {
  formatSidebarPlanPriceLines,
  localeForLanguage,
} from "@/lib/pricingDisplay";
import { shouldShowWorkspacePlanInSidebar } from "@/lib/workspacePlan";

interface NavItem {
  href: string;
  labelKey: string;
  icon: LucideIcon;
  roles?: UserRole[];
}

interface NavGroup {
  labelKey: string;
  items: NavItem[];
}

const NAV_GROUPS: NavGroup[] = [
  {
    labelKey: "sidebar.group.users",
    items: [
      {
        href: "/dashboard/users",
        labelKey: "sidebar.users",
        icon: Users,
        roles: ["org_admin", "admin", "logistics_manager"],
      },
    ],
  },
  {
    labelKey: "sidebar.group.warehouses",
    items: [
      {
        href: "/dashboard/warehouses",
        labelKey: "sidebar.warehouses",
        icon: Warehouse,
        roles: [
          "org_admin",
          "admin",
          "logistics_manager",
          "warehouse_staff",
          "manufacturer",
        ],
      },
      {
        href: "/dashboard/warehouses/operations",
        labelKey: "sidebar.warehouseOps",
        icon: Warehouse,
        roles: [
          "org_admin",
          "admin",
          "logistics_manager",
          "warehouse_manager",
          "warehouse_staff",
          "manufacturer",
        ],
      },
      {
        href: "/dashboard/warehouses/tasks",
        labelKey: "sidebar.warehouseTasks",
        icon: ClipboardList,
        roles: [
          "org_admin",
          "admin",
          "logistics_manager",
          "warehouse_manager",
          "warehouse_staff",
          "manufacturer",
        ],
      },
      {
        href: "/dashboard/warehouses/scan",
        labelKey: "sidebar.warehouseScan",
        icon: ScanLine,
        roles: [
          "org_admin",
          "admin",
          "logistics_manager",
          "warehouse_manager",
          "warehouse_staff",
          "manufacturer",
        ],
      },
      {
        href: "/dashboard/warehouses/analytics",
        labelKey: "sidebar.warehouseAnalytics",
        icon: BarChart3,
        roles: ["org_admin", "admin", "logistics_manager", "warehouse_manager"],
      },
    ],
  },
  {
    labelKey: "sidebar.group.shipments",
    items: [
      {
        href: "/dashboard",
        labelKey: "sidebar.overview",
        icon: LayoutDashboard,
      },
      {
        href: "/dashboard/shipments",
        labelKey: "sidebar.shipments",
        icon: Package,
      },
      {
        href: "/dashboard/notifications",
        labelKey: "sidebar.notifications",
        icon: Bell,
        roles: [
          "org_admin",
          "admin",
          "logistics_manager",
          "warehouse_staff",
          "manufacturer",
        ],
      },
    ],
  },
  {
    labelKey: "sidebar.group.dispatch",
    items: [
      {
        href: "/dashboard/dispatch",
        labelKey: "sidebar.dispatchOps",
        icon: Truck,
        roles: [
          "org_admin",
          "admin",
          "logistics_manager",
          "dispatch_manager",
          "dispatcher",
          "manufacturer",
        ],
      },
      {
        href: "/driver",
        labelKey: "sidebar.driver",
        icon: Truck,
        roles: ["driver"],
      },
    ],
  },
  {
    labelKey: "sidebar.group.reports",
    items: [
      {
        href: "/dashboard/reports",
        labelKey: "sidebar.reports",
        icon: BarChart3,
        roles: [
          "org_admin",
          "admin",
          "logistics_manager",
          "warehouse_manager",
          "sales_manager",
        ],
      },
      {
        href: "/dashboard/ai-operations",
        labelKey: "sidebar.aiOperations",
        icon: Sparkles,
        roles: [
          "org_admin",
          "admin",
          "logistics_manager",
          "dispatcher",
          "dispatch_manager",
          "warehouse_manager",
        ],
      },
      {
        href: "/dashboard/audit",
        labelKey: "sidebar.audit",
        icon: Shield,
        roles: ["org_admin", "admin", "logistics_manager"],
      },
    ],
  },
  {
    labelKey: "sidebar.group.business",
    items: [
      {
        href: "/dashboard/billing",
        labelKey: "sidebar.billing",
        icon: Receipt,
        roles: ["org_admin", "admin"],
      },
      {
        href: "/admin",
        labelKey: "sidebar.admin",
        icon: Shield,
        roles: ["platform_admin", "super_admin"],
      },
    ],
  },
  {
    labelKey: "sidebar.group.workspace",
    items: [
      {
        href: "/dashboard/settings",
        labelKey: "sidebar.settings",
        icon: Settings,
        roles: [
          "org_admin",
          "admin",
          "logistics_manager",
          "warehouse_staff",
          "manufacturer",
          "super_admin",
        ],
      },
      {
        href: "/dashboard/settings/security",
        labelKey: "sidebar.security",
        icon: Shield,
        roles: [
          "org_admin",
          "admin",
          "logistics_manager",
          "warehouse_staff",
          "manufacturer",
          "driver",
          "customer",
          "dispatcher",
          "dispatch_manager",
          "warehouse_manager",
          "sales_agent",
          "sales_manager",
        ],
      },
    ],
  },
];

interface SidebarProps {
  mobileOpen?: boolean;
  onMobileClose?: () => void;
}

function SidebarNav({ onNavigate }: { onNavigate?: () => void }) {
  const pathname = usePathname();
  const { user } = useAuth();
  const { t, language } = useLanguage();
  const { currency } = useDisplayCurrency();
  const { planCode, planLabel, loading: planLoading } = useWorkspacePlan();
  const locale = localeForLanguage(language);

  const priceLabels = {
    perMonth: t("billing.perMonth"),
    perYear: t("billing.perYear"),
    approxPrefix: t("billing.approxLocal"),
  };

  const priceLines =
    planCode != null
      ? formatSidebarPlanPriceLines(
          planCode,
          "monthly",
          currency,
          locale,
          priceLabels,
        )
      : null;

  const activeMarkerSide = language === "ar" ? "right-0" : "left-0";
  const chevronRotate = language === "ar" ? "rotate-180" : "";
  const canSeeBilling = user && canAccessBillingPage(user);
  const canSeeSettings = user && canAccessSettingsPage(user);
  const showWorkspacePlan = user && shouldShowWorkspacePlanInSidebar(user);

  return (
    <>
      <nav className="flex-1 space-y-5 overflow-y-auto px-3 py-5">
        {NAV_GROUPS.map((group) => {
          const visibleItems = group.items.filter((item) => {
            if (!item.roles) return true;
            if (!user) return false;
            return item.roles.some((req) =>
              userHasAllowedRole(user.role, [req]),
            );
          });
          if (visibleItems.length === 0) return null;

          return (
            <div key={group.labelKey}>
              <div className="mb-2 px-3 text-[10px] font-semibold uppercase tracking-[0.16em] text-text-muted">
                {t(group.labelKey)}
              </div>
              <div className="space-y-1">
                {visibleItems.map((item) => {
                  const active =
                    pathname === item.href ||
                    (item.href !== "/dashboard" &&
                      pathname?.startsWith(item.href));
                  const Icon = item.icon;
                  return (
                    <Link
                      key={item.href}
                      href={item.href}
                      onClick={onNavigate}
                      className={[
                        "group relative flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm transition-all",
                        active
                          ? "bg-accent/10 font-medium text-accent shadow-[inset_0_0_0_1px_rgb(var(--accent)/0.25)]"
                          : "text-text-secondary hover:bg-bg-card hover:text-text-primary",
                      ].join(" ")}
                    >
                      {active && (
                        <span
                          className={`absolute ${activeMarkerSide} top-1/2 h-5 w-0.5 -translate-y-1/2 rounded-l bg-accent`}
                        />
                      )}
                      <Icon
                        size={17}
                        className={
                          active
                            ? "text-accent"
                            : "text-text-muted group-hover:text-text-primary"
                        }
                      />
                      <span className="min-w-0 flex-1 truncate">
                        {t(item.labelKey)}
                      </span>
                      {active && (
                        <ChevronRight
                          size={14}
                          className={`text-accent ${chevronRotate}`}
                        />
                      )}
                    </Link>
                  );
                })}
              </div>
            </div>
          );
        })}
      </nav>

      <div className="border-t border-border-light p-3">
        {showWorkspacePlan ? (
          <div className="relative overflow-hidden rounded-xl border border-accent/30 bg-gradient-to-br from-accent/10 via-bg-card to-brand-primary/10 p-3.5">
            <div
              aria-hidden
              className={`pointer-events-none absolute ${language === "ar" ? "-right-6" : "-left-6"} -top-6 h-20 w-20 rounded-full bg-accent/20 blur-2xl`}
            />
            <div className="relative min-w-0">
              <div className="flex items-center gap-2 text-[10px] font-semibold uppercase tracking-[0.14em] text-text-muted">
                <Sparkles size={11} className="shrink-0 text-accent" />
                {t("sidebar.workspacePlan")}
              </div>
              <div className="mt-1 truncate text-base font-bold text-text-primary">
                {planLoading ? "…" : planLabel}
              </div>
              {priceLines && !planLoading && (
                <div className="mt-0.5 space-y-0.5">
                  <div className="truncate text-xs font-medium text-accent">
                    {priceLines.primary}
                  </div>
                  {priceLines.secondary && (
                    <div className="truncate text-[10px] text-text-muted">
                      {priceLines.secondary}
                    </div>
                  )}
                </div>
              )}
              <div className="mt-1 truncate text-[11px] text-text-muted">
                {user?.email || t("sidebar.signedIn")}
              </div>
              {canSeeBilling ? (
                <Link
                  href="/dashboard/billing"
                  onClick={onNavigate}
                  className="mt-2.5 inline-flex items-center gap-1 text-xs font-medium text-accent hover:underline"
                >
                  {t("sidebar.managePlan")}{" "}
                  <ChevronRight size={12} className={chevronRotate} />
                </Link>
              ) : null}
            </div>
          </div>
        ) : (
          <div className="rounded-xl border border-border-light bg-bg-card/60 px-3.5 py-3">
            <div className="truncate text-[11px] text-text-muted">
              {user?.email || t("sidebar.signedIn")}
            </div>
          </div>
        )}

        {canSeeSettings ? (
          <Link
            href="/dashboard/settings"
            onClick={onNavigate}
            className="mt-2 flex items-center gap-2 px-3 py-2 text-xs text-text-muted transition-colors hover:text-text-primary"
          >
            <LifeBuoy size={13} />
            <span>{t("sidebar.help")}</span>
          </Link>
        ) : null}
      </div>
    </>
  );
}

export function Sidebar({ mobileOpen = false, onMobileClose }: SidebarProps) {
  const { language } = useLanguage();
  const borderSide = language === "ar" ? "border-l" : "border-r";
  const drawerSide = language === "ar" ? "right-0" : "left-0";

  return (
    <>
      {/* Desktop sidebar */}
      <aside
        className={`sticky top-0 hidden h-screen w-64 shrink-0 flex-col border-border-light bg-bg-secondary/80 backdrop-blur-sm md:flex ${borderSide}`}
      >
        <div className="flex h-20 items-center gap-2.5 border-b border-border-light px-4 md:h-24 md:px-5">
          <BrandLogo
            size="md"
            statusDot
            responsiveWordmark
            className="min-w-0"
            tagline={
              language === "ar" ? "منصة لوجستية ذكية" : "Smart logistics platform"
            }
          />
        </div>
        <SidebarNav />
      </aside>

      {/* Mobile drawer */}
      {mobileOpen ? (
        <div className="fixed inset-0 z-40 md:hidden">
          <button
            type="button"
            className="absolute inset-0 bg-black/50 backdrop-blur-sm"
            aria-label="Close menu"
            onClick={onMobileClose}
          />
          <aside
            className={`absolute ${drawerSide} top-0 flex h-full w-[min(18rem,88vw)] flex-col bg-bg-secondary shadow-2xl ${borderSide} border-border-light`}
          >
            <div className="flex h-16 items-center justify-between gap-2 border-b border-border-light px-4">
              <BrandLogo size="sm" statusDot />
              <button
                type="button"
                onClick={onMobileClose}
                className="rounded-lg p-2 text-text-muted hover:bg-bg-card"
                aria-label="Close menu"
              >
                <X size={20} />
              </button>
            </div>
            <SidebarNav onNavigate={onMobileClose} />
          </aside>
        </div>
      ) : null}
    </>
  );
}
