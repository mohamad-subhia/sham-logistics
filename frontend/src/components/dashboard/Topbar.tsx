"use client";

import Link from "next/link";
import { Bell, LogOut, Menu, Search } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { useAuth } from "@/context/AuthContext";
import { useLanguage } from "@/context/LanguageContext";
import { translateRoleLabel } from "@/lib/settingsPermissions";
import { PlatformAlertsMenu } from "@/components/admin/PlatformAlertsMenu";
import { canAccessNotificationsPage } from "@/lib/notificationPermissions";
import { isPlatformAdminRole } from "@/lib/roleAccess";
import { ThemeToggle } from "@/components/ui/ThemeToggle";
import { LanguageSwitcher } from "@/components/ui/LanguageSwitcher";
import { Input } from "@/components/ui/Input";
import { UserAvatar } from "@/components/ui/UserAvatar";

interface TopbarProps {
  onOpenMobileNav?: () => void;
}

export function Topbar({ onOpenMobileNav }: TopbarProps) {
  const router = useRouter();
  const { user, logout } = useAuth();
  const { t, language } = useLanguage();
  const [menuOpen, setMenuOpen] = useState(false);
  const menuRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!menuOpen) return;
    function handleClick(e: MouseEvent) {
      if (menuRef.current && !menuRef.current.contains(e.target as Node)) {
        setMenuOpen(false);
      }
    }
    document.addEventListener("mousedown", handleClick);
    return () => document.removeEventListener("mousedown", handleClick);
  }, [menuOpen]);

  async function handleLogout() {
    await logout();
    router.push("/login");
  }

  const iconSide = language === "ar" ? "right-3" : "left-3";
  const inputPad = language === "ar" ? "pr-10 pl-3" : "pl-10 pr-3";
  const menuSide = language === "ar" ? "left-0" : "right-0";
  const textAlign = language === "ar" ? "text-right" : "text-left";
  const isPlatformAdmin = user ? isPlatformAdminRole(user.role) : false;
  const canSeeNotifications = user && canAccessNotificationsPage(user);

  const bellClassName =
    "relative inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-lg border border-border-light bg-bg-secondary text-text-secondary transition-colors hover:border-accent hover:text-accent";

  return (
    <header className="sticky top-0 z-30 flex h-14 min-w-0 items-center gap-2 border-b border-border-light bg-bg-secondary/80 px-3 backdrop-blur-md sm:h-16 sm:gap-3 sm:px-4 md:px-6">
      <button
        type="button"
        onClick={onOpenMobileNav}
        className="inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-lg border border-border-light bg-bg-secondary text-text-secondary transition-colors hover:border-accent hover:text-accent md:hidden"
        aria-label="Open menu"
      >
        <Menu size={18} />
      </button>

      <div className="hidden min-w-0 flex-1 sm:block sm:max-w-lg">
        <div className="relative w-full">
          <Search
            size={16}
            className={`absolute ${iconSide} top-1/2 -translate-y-1/2 text-text-muted`}
          />
          <Input
            type="search"
            placeholder={t("topbar.search")}
            className={`w-full text-sm ${inputPad}`}
          />
        </div>
      </div>

      <div className="ms-auto flex shrink-0 items-center gap-1.5 sm:gap-2 md:gap-3">
        <LanguageSwitcher variant="compact" className="hidden sm:inline-flex" />
        <ThemeToggle />

        {isPlatformAdmin ? (
          <PlatformAlertsMenu />
        ) : canSeeNotifications ? (
          <Link
            href="/dashboard/notifications"
            className={bellClassName}
            aria-label={t("topbar.notifications")}
            title={t("notifications.viewCenter")}
          >
            <Bell size={16} />
          </Link>
        ) : (
          <button
            type="button"
            className={bellClassName}
            aria-label={t("topbar.notifications")}
            disabled
            title={t("notifications.viewCenter")}
          >
            <Bell size={16} />
          </button>
        )}

        <div className="relative" ref={menuRef}>
          <button
            type="button"
            onClick={() => setMenuOpen((v) => !v)}
            className="flex max-w-[140px] items-center gap-2 rounded-lg py-1.5 pl-1 pr-2 transition-colors hover:bg-bg-secondary sm:max-w-none sm:pl-2 sm:pr-3"
          >
            <UserAvatar
              fullName={user?.full_name}
              avatarUrl={user?.avatar_url}
              size="sm"
            />
            <div className={`${textAlign} hidden min-w-0 sm:block`}>
              <div className="truncate text-sm font-medium leading-tight">
                {user?.full_name || t("common.member")}
              </div>
              <div className="truncate text-xs text-text-muted">
                {user?.role ? translateRoleLabel(user.role, t) : "—"}
              </div>
            </div>
          </button>

          {menuOpen ? (
            <div
              className={`absolute ${menuSide} mt-2 max-h-[min(70vh,24rem)] w-56 overflow-y-auto rounded-xl border border-border-light bg-bg-card p-2 shadow-2xl`}
            >
              <div className="mb-1 border-b border-border-light px-3 py-2">
                <div className="truncate text-sm font-medium">
                  {user?.full_name}
                </div>
                <div className="truncate text-xs text-text-muted">
                  {user?.email}
                </div>
              </div>
              <button
                type="button"
                onClick={handleLogout}
                className="flex w-full items-center gap-2 rounded-lg px-3 py-2 text-sm text-status-danger transition-colors hover:bg-status-danger/10"
              >
                <LogOut size={16} />
                {t("common.signOut")}
              </button>
            </div>
          ) : null}
        </div>
      </div>
    </header>
  );
}
