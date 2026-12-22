"use client";

import React, { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import dynamic from "next/dynamic";
import {
  AnimatePresence,
  motion,
  useReducedMotion,
  useScroll,
  useTransform,
} from "framer-motion";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { Badge } from "@/components/ui/Badge";
import type { ShipmentStatus } from "@/types/index";
import { Input } from "@/components/ui/Input";
import { LanguageSwitcher } from "@/components/ui/LanguageSwitcher";
import { ThemeToggle } from "@/components/ui/ThemeToggle";
import { BrandLogo } from "@/components/ui/BrandLogo";
import { CdnAssetImage } from "@/components/ui/CdnAssetImage";
import {
  XLogo,
  LinkedInLogo,
  GitHubLogo,
  FacebookLogo,
  InstagramLogo,
  WhatsAppLogo,
} from "@/components/ui/SocialIcons";
import { Menu, X } from "lucide-react";
import { useLanguage } from "@/context/LanguageContext";
import { useTheme } from "@/context/ThemeContext";
import { cdnAssetUrl } from "@/lib/cdn";
import { ContactSalesForms } from "@/components/landing/ContactSalesForms";
import { CustomerTrackPanel } from "@/components/landing/CustomerTrackPanel";
import { PricingSection } from "@/components/pricing/PricingSection";
import {
  AnimatedCounter,
  FloatingChip,
  Reveal,
  TiltCard,
  VideoLayer,
} from "@/components/landing/helpers";
import {
  PREMIUM_EASE,
  containerVariants,
  fadeIn,
  imageReveal,
  itemVariants,
  scaleIn,
  slideSide,
  slideUp,
} from "@/components/landing/motion";

const HeroMap = dynamic(() => import("@/components/HeroMap"), { ssr: false });
const LiveTrackingMap = dynamic(() => import("@/components/LiveTrackingMap"), {
  ssr: false,
});

/* =====================================================================
 * BRAND MARK
 * ===================================================================== */
function BrandMark({ compact = false }: { compact?: boolean }) {
  const { language, t } = useLanguage();
  return (
    <BrandLogo
      size={compact ? "sm" : "md"}
      href={null}
      responsiveWordmark
      className="min-w-0"
      tagline={language === "ar" ? "من سوريا إلى العالم" : t("brand.tagline")}
    />
  );
}

/* =====================================================================
 * NAVBAR
 * ===================================================================== */
function Navbar({
  onMenuOpenChange,
}: {
  onMenuOpenChange?: (open: boolean) => void;
}) {
  const [isScrolled, setIsScrolled] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const { t } = useLanguage();

  const setMenuOpen = useCallback(
    (next: boolean) => {
      setMobileOpen(next);
      onMenuOpenChange?.(next);
    },
    [onMenuOpenChange],
  );

  useEffect(() => {
    const handleScroll = () => setIsScrolled(window.scrollY > 50);
    handleScroll();
    window.addEventListener("scroll", handleScroll, { passive: true });
    return () => window.removeEventListener("scroll", handleScroll);
  }, []);

  useEffect(() => {
    const mq = window.matchMedia("(min-width: 1280px)");
    const closeOnDesktop = () => {
      if (mq.matches) setMenuOpen(false);
    };
    closeOnDesktop();
    mq.addEventListener("change", closeOnDesktop);
    return () => mq.removeEventListener("change", closeOnDesktop);
  }, [setMenuOpen]);

  useEffect(() => {
    if (!mobileOpen) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") setMenuOpen(false);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [mobileOpen, setMenuOpen]);

  const links = [
    { href: "#features", label: t("nav.features") },
    { href: "#tracking", label: t("nav.tracking") },
    { href: "#ai-engine", label: t("nav.aiEngine") },
    { href: "#pricing", label: t("nav.pricing") },
    { href: "#enterprise", label: t("nav.enterprise") },
  ];

  const navSolid = isScrolled || mobileOpen;

  return (
    <motion.nav
      className={[
        "fixed top-0 left-0 right-0 z-50",
        "transition-[background,border,backdrop-filter,box-shadow] duration-300 ease-out",
        navSolid
          ? "border-b border-border-light bg-bg-primary/95 shadow-soft backdrop-blur-md"
          : "border-b border-transparent bg-transparent",
      ].join(" ")}
      initial={{ y: -32, opacity: 0 }}
      animate={{ y: 0, opacity: 1 }}
      transition={{ duration: 0.55, ease: PREMIUM_EASE }}
    >
      <div className="relative mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
        <div
          className={[
            "flex items-center justify-between gap-3",
            "transition-[height] duration-300 ease-out",
            navSolid
              ? "h-16 sm:h-[4.5rem]"
              : "h-[4.25rem] sm:h-20 md:h-[5.25rem]",
          ].join(" ")}
        >
          <Link
            href="/"
            onClick={() => setMenuOpen(false)}
            className="min-w-0 max-w-[min(100%,11rem)] shrink rounded-md focus:outline-none focus-visible:ring-2 focus-visible:ring-accent/60 sm:max-w-[min(100%,14rem)] xl:max-w-none"
          >
            <BrandMark compact={navSolid} />
          </Link>

          <div className="hidden min-w-0 flex-1 items-center justify-center gap-1 xl:flex">
            {links.map((link) => (
              <a
                key={link.href}
                href={link.href}
                className={[
                  "group relative whitespace-nowrap px-2.5 py-2 text-sm text-text-secondary",
                  "transition-colors duration-200 hover:text-accent",
                  "focus:outline-none focus-visible:text-accent",
                  "focus-visible:ring-2 focus-visible:ring-accent/40 rounded-md",
                ].join(" ")}
              >
                {link.label}
                <span
                  aria-hidden
                  className={[
                    "pointer-events-none absolute inset-x-2.5 -bottom-0.5 h-px",
                    "bg-accent origin-center scale-x-0",
                    "transition-transform duration-300 ease-out",
                    "group-hover:scale-x-100",
                  ].join(" ")}
                />
              </a>
            ))}
          </div>

          <div className="flex shrink-0 items-center justify-end gap-2 sm:gap-2.5">
            <ThemeToggle className="hidden sm:inline-flex" />
            <LanguageSwitcher
              variant="pill"
              className="hidden md:inline-flex"
            />
            <motion.div
              whileHover={{ y: -1 }}
              whileTap={{ scale: 0.97 }}
              transition={{ duration: 0.2, ease: PREMIUM_EASE }}
              className="hidden xl:block"
            >
              <Link href="/login">
                <Button variant="ghost" size="sm">
                  {t("common.signIn")}
                </Button>
              </Link>
            </motion.div>
            <motion.div
              whileHover={{ y: -2 }}
              whileTap={{ scale: 0.97 }}
              transition={{ duration: 0.2, ease: PREMIUM_EASE }}
              className="hidden sm:block"
            >
              <Link href="/register">
                <Button
                  variant="primary"
                  size="sm"
                  className="whitespace-nowrap"
                >
                  {t("common.getStarted")}
                </Button>
              </Link>
            </motion.div>
            {mobileOpen ? (
              <button
                type="button"
                className="inline-flex h-9 w-9 items-center justify-center rounded-lg border border-border-light bg-bg-secondary text-text-primary xl:hidden"
                aria-label={t("common.close")}
                onClick={() => setMenuOpen(false)}
              >
                <X size={18} />
              </button>
            ) : (
              <button
                type="button"
                className="inline-flex h-9 w-9 items-center justify-center rounded-lg border border-border-light text-text-secondary xl:hidden"
                aria-label="Menu"
                aria-expanded={false}
                onClick={() => setMenuOpen(true)}
              >
                <Menu size={18} />
              </button>
            )}
          </div>
        </div>

        <AnimatePresence>
          {mobileOpen ? (
            <motion.div
              key="landing-mobile-nav"
              initial={{ opacity: 0, y: -6 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -6 }}
              transition={{ duration: 0.2, ease: PREMIUM_EASE }}
              className="absolute inset-x-0 top-full z-[60] xl:hidden"
            >
              <div className="border-b border-border-light bg-bg-primary shadow-lg">
                <div className="mx-auto max-w-7xl px-4 py-4 sm:px-6 lg:px-8">
                  <div className="flex flex-col gap-0.5">
                    {links.map((link) => (
                      <a
                        key={link.href}
                        href={link.href}
                        onClick={() => setMenuOpen(false)}
                        className="rounded-lg px-3 py-2.5 text-sm font-medium text-text-secondary transition-colors hover:bg-bg-secondary hover:text-accent"
                      >
                        {link.label}
                      </a>
                    ))}
                  </div>
                  <div className="mt-3 flex flex-col gap-2 border-t border-border-light pt-3">
                    <div className="flex items-center justify-center gap-2">
                      <ThemeToggle />
                      <LanguageSwitcher
                        variant="pill"
                        className="md:hidden w-full justify-center"
                      />
                    </div>
                    <Link href="/login" onClick={() => setMenuOpen(false)}>
                      <Button
                        variant="ghost"
                        size="sm"
                        className="w-full xl:hidden"
                      >
                        {t("common.signIn")}
                      </Button>
                    </Link>
                    <Link
                      href="/register"
                      onClick={() => setMenuOpen(false)}
                      className="sm:hidden"
                    >
                      <Button variant="primary" size="sm" className="w-full">
                        {t("common.getStarted")}
                      </Button>
                    </Link>
                  </div>
                </div>
              </div>
            </motion.div>
          ) : null}
        </AnimatePresence>
      </div>
    </motion.nav>
  );
}

/* =====================================================================
 * HERO
 * ===================================================================== */
function HeroSection({ navMenuOpen = false }: { navMenuOpen?: boolean }) {
  const { t, language, dir } = useLanguage();
  const sectionRef = useRef<HTMLElement>(null);
  const reduceMotion = useReducedMotion();

  // Subtle parallax on background as the hero scrolls past.
  const { scrollY } = useScroll();
  const bgY = useTransform(scrollY, [0, 800], [0, reduceMotion ? 0 : 60]);

  // Headline reveal — split into 3 segments (LTR/RTL natural).
  const headlineParts: { key: string; highlight?: boolean }[] = [
    { key: "hero.title.1" },
    { key: "hero.title.highlight", highlight: true },
    { key: "hero.title.2" },
  ];

  return (
    <section
      ref={sectionRef}
      className={[
        "relative min-h-[92vh] w-full overflow-hidden",
        navMenuOpen
          ? "pt-24 max-xl:pt-[18rem] xl:pt-24"
          : "pt-[4.75rem] sm:pt-20 md:pt-24",
      ].join(" ")}
    >
      {/* ---- Background stack (z-0 → z-20) ---- */}
      <motion.div
        style={{ y: bgY }}
        className="absolute inset-0 z-0 will-change-transform"
      >
        {/* Live data layer — HeroMap is the hero background. */}
        <div className="absolute inset-0">
          <HeroMap />
        </div>
        {/* Soft tonal overlays — token-driven, no fixed colors. */}
        <div className="absolute inset-0 bg-gradient-to-b from-bg-primary via-bg-primary/85 to-transparent" />
        <div className="absolute inset-0 bg-gradient-to-l from-bg-primary/70 via-transparent to-bg-primary/70" />
      </motion.div>

      {/* ---- Foreground content ---- */}
      <div className="relative z-30 min-h-[92vh] flex flex-col items-center justify-center text-center px-4 py-16">
        <motion.div
          variants={containerVariants}
          initial="hidden"
          animate="visible"
          className="max-w-4xl mx-auto"
        >
          {/* Eyebrow badge */}
          <motion.div
            variants={itemVariants}
            className="inline-flex items-center gap-2 rounded-full border border-accent/30 bg-accent/10 px-4 py-1.5 text-xs font-semibold text-accent mb-6"
          >
            <span className="relative flex h-1.5 w-1.5">
              <span
                aria-hidden
                className="absolute inset-0 rounded-full bg-accent animate-pulse-ring"
              />
              <span className="relative inline-flex h-1.5 w-1.5 rounded-full bg-accent" />
            </span>
            {t("hero.badge")}
          </motion.div>

          {/* Headline — segments revealed individually with a moving sheen on
              the highlighted word. */}
          <motion.h1
            variants={containerVariants}
            className="text-3xl md:text-5xl font-extrabold text-text-primary mb-5 leading-tight"
          >
            {headlineParts.map((p, i) => (
              <React.Fragment key={p.key}>
                <motion.span
                  variants={itemVariants}
                  className={[
                    "inline-block",
                    p.highlight
                      ? [
                          "text-transparent bg-clip-text",
                          language === "ar"
                            ? "bg-gradient-to-l from-accent to-brand-light"
                            : "bg-gradient-to-r from-accent to-brand-light",
                          "bg-[length:200%_auto] animate-bg-pan",
                        ].join(" ")
                      : "",
                  ].join(" ")}
                >
                  {t(p.key)}
                </motion.span>
                {i < headlineParts.length - 1 && " "}
              </React.Fragment>
            ))}
          </motion.h1>

          <motion.p
            variants={itemVariants}
            className="text-base md:text-lg text-text-secondary mb-8 leading-relaxed max-w-2xl mx-auto"
          >
            {t("hero.subtitle")}
          </motion.p>

          <motion.div
            variants={itemVariants}
            className="flex flex-col sm:flex-row items-center justify-center gap-3 mb-10"
          >
            <motion.div
              whileHover={{ y: -2 }}
              whileTap={{ scale: 0.98 }}
              transition={{ duration: 0.2, ease: PREMIUM_EASE }}
            >
              <Link href="/register">
                <Button variant="primary" size="lg" className="px-8">
                  {t("hero.cta.primary")}
                </Button>
              </Link>
            </motion.div>
            <motion.div
              whileHover={{ y: -2 }}
              whileTap={{ scale: 0.98 }}
              transition={{ duration: 0.2, ease: PREMIUM_EASE }}
            >
              <Link href="#tracking">
                <Button variant="outline" size="lg" className="px-8">
                  {t("hero.cta.secondary")}
                </Button>
              </Link>
            </motion.div>
          </motion.div>

          {/* Stat strip — labels/values come from i18n and may include +, %, or
              non-Latin digits, so we keep them as text and animate the card. */}
          <motion.div
            variants={itemVariants}
            className="grid grid-cols-2 md:grid-cols-4 gap-4"
          >
            {[1, 2, 3, 4].map((i) => (
              <motion.div
                key={i}
                className="glass rounded-lg p-3.5"
                whileHover={{ scale: 1.04, y: -2 }}
                transition={{ duration: 0.25, ease: PREMIUM_EASE }}
              >
                <div className="text-xl md:text-2xl font-bold text-accent">
                  {t(`hero.stat.${i}.label`)}
                </div>
                <div className="text-xs text-text-secondary">
                  {t(`hero.stat.${i}.value`)}
                </div>
              </motion.div>
            ))}
          </motion.div>
        </motion.div>

        {/* ---- Floating decorative chips (desktop emphasis) ---- */}
        <FloatingChip
          delay={0}
          className="hidden md:flex absolute top-32 left-6 lg:left-12 items-center gap-2"
        >
          <span className="relative flex h-2 w-2">
            <span
              aria-hidden
              className="absolute inset-0 rounded-full bg-status-success animate-pulse-ring"
            />
            <span className="relative inline-flex h-2 w-2 rounded-full bg-status-success" />
          </span>
          {t("hero.chip.live")}
        </FloatingChip>

        <FloatingChip
          delay={1.2}
          className="hidden md:flex absolute top-44 right-8 lg:right-16 items-center gap-2"
        >
          <span className="text-text-secondary">{t("hero.chip.eta")}</span>
          {/* TODO(i18n): demo-only value, not user-facing */}
          <span className="font-mono text-accent">12:40</span>
        </FloatingChip>

        <FloatingChip
          delay={2.4}
          className="hidden lg:flex absolute bottom-44 left-10 items-center gap-2"
        >
          <span className="text-text-secondary">{t("hero.chip.shipment")}</span>
          {/* TODO(i18n): demo-only value, not user-facing */}
          <span className="font-mono text-text-primary">SHAM-9032</span>
        </FloatingChip>

        <FloatingChip
          delay={3.0}
          className="hidden lg:flex absolute bottom-56 right-10 items-center gap-2"
        >
          <span className="text-text-secondary">{t("hero.chip.risk")}</span>
          <span className="font-semibold text-status-success">
            <AnimatedCounter
              value={6}
              duration={1.4}
              formatter={(n) => (language === "ar" ? `٪${n}` : `${n}%`)}
            />
          </span>
        </FloatingChip>

        <FloatingChip
          delay={1.8}
          className="hidden xl:flex absolute top-1/2 right-4 items-center gap-2"
        >
          <span className="text-text-secondary">{t("hero.chip.route")}</span>
          {/* TODO(i18n): demo-only value */}
          <span className="text-text-primary">
            {dir === "rtl" ? "AMM ← DXB" : "DXB → AMM"}
          </span>
        </FloatingChip>
      </div>
    </section>
  );
}

/* =====================================================================
 * PUBLIC TRACKING (replaces former partners band — anchor for #tracking)
 * ===================================================================== */
function LandingTrackingSection() {
  const { t } = useLanguage();

  return (
    <section
      id="tracking"
      className="relative py-16 px-4 sm:px-6 lg:px-8 border-y border-border-light bg-bg-secondary/40"
    >
      <div className="max-w-7xl mx-auto">
        <Reveal variants={slideUp} className="text-center mb-8">
          <div className="inline-flex items-center gap-2 rounded-full border border-border-light bg-bg-card px-3 py-1 text-[11px] font-semibold uppercase tracking-wider text-text-secondary">
            {t("nav.tracking")}
          </div>
          <h2 className="mt-4 text-2xl md:text-3xl font-bold text-text-primary mb-3">
            {t("landing.track.sectionTitle")}
          </h2>
          <p className="text-sm text-text-secondary max-w-2xl mx-auto">
            {t("landing.track.hint")}
          </p>
        </Reveal>

        <Reveal variants={scaleIn}>
          <Card className="relative overflow-hidden p-6 md:p-8">
            <CustomerTrackPanel />
          </Card>
        </Reveal>
      </div>
    </section>
  );
}

/* =====================================================================
 * USE CASES (locale-aware background videos)
 * ===================================================================== */
interface UseCaseItem {
  /** Base filename without locale suffix, e.g. `manufacturing` → `/videos/manufacturing_ar.mp4`. */
  videoSlug: string;
  title: string;
  description: string;
}

function UseCaseCard({ item }: { item: UseCaseItem }) {
  const { language } = useLanguage();
  const reduceMotion = useReducedMotion();
  const localeSuffix = language === "ar" ? "ar" : "en";
  const videoSrc = cdnAssetUrl(
    `/videos/${item.videoSlug}_${localeSuffix}.mp4`,
  );

  const videoMotion = reduceMotion
    ? "h-full w-full object-cover object-center"
    : [
        "h-full w-full object-cover object-center",
        "motion-safe:transition-[transform,filter] motion-safe:duration-700 motion-safe:ease-out",
        "group-hover:scale-[1.045]",
        "motion-safe:group-hover:brightness-[1.06]",
      ].join(" ");

  return (
    <motion.article
      variants={itemVariants}
      whileHover={
        reduceMotion
          ? { y: -3 }
          : {
              y: -10,
              scale: 1.015,
              transition: { duration: 0.38, ease: PREMIUM_EASE },
            }
      }
      transition={{ duration: 0.38, ease: PREMIUM_EASE }}
      className="group relative h-full focus-within:outline-none"
    >
      <h3 className="sr-only">{item.title}</h3>
      <p className="sr-only">{item.description}</p>
      <Card
        className={[
          "relative h-full overflow-hidden border-border-light p-0 shadow-soft",
          "transition-[box-shadow,border-color,transform] duration-300 ease-out",
          "group-hover:border-accent/55 group-hover:shadow-elevated group-hover:shadow-accent/[0.12]",
          // Specular edge read — keeps cards readable on busy footage.
          "ring-1 ring-inset ring-black/[0.04] dark:ring-white/[0.06]",
          "group-hover:ring-accent/20",
        ].join(" ")}
      >
        <div className="relative aspect-video w-full overflow-hidden bg-bg-secondary">
          <video
            key={videoSrc}
            src={videoSrc}
            autoPlay
            muted
            loop
            playsInline
            preload="metadata"
            aria-hidden
            className={`absolute inset-0 ${videoMotion}`}
          />
          {/* Hover sheen — decorative only */}
          {!reduceMotion && (
            <span
              aria-hidden
              className="pointer-events-none absolute inset-0 opacity-0 transition-opacity duration-500 group-hover:opacity-100"
            >
              <span className="absolute inset-0 bg-gradient-to-tr from-transparent via-white/[0.07] to-transparent dark:via-white/[0.05]" />
            </span>
          )}
        </div>
      </Card>
    </motion.article>
  );
}

function UseCasesSection() {
  const { t } = useLanguage();
  const cases: UseCaseItem[] = [
    {
      videoSlug: "manufacturing",
      title: t("useCases.manufacturing.title"),
      description: t("useCases.manufacturing.desc"),
    },
    {
      videoSlug: "warehouse",
      title: t("useCases.warehouse.title"),
      description: t("useCases.warehouse.desc"),
    },
    {
      videoSlug: "transport",
      title: t("useCases.transport.title"),
      description: t("useCases.transport.desc"),
    },
    {
      videoSlug: "delivery",
      title: t("useCases.delivery.title"),
      description: t("useCases.delivery.desc"),
    },
  ];

  return (
    <section className="relative py-24 px-4 sm:px-6 lg:px-8 bg-bg-secondary/30">
      <div className="max-w-7xl mx-auto">
        <Reveal variants={slideUp} className="text-center mb-14">
          <div className="inline-flex items-center gap-2 rounded-full border border-accent/30 bg-accent/10 px-3 py-1 text-[11px] font-semibold uppercase tracking-wider text-accent mb-4">
            {t("useCases.eyebrow")}
          </div>
          <h2 className="text-3xl md:text-4xl font-bold text-text-primary mb-3">
            {t("useCases.title")}
          </h2>
          <p className="text-base text-text-secondary max-w-2xl mx-auto">
            {t("useCases.subtitle")}
          </p>
        </Reveal>

        <Reveal
          variants={containerVariants}
          className="grid grid-cols-1 md:grid-cols-2 gap-6"
        >
          {cases.map((c) => (
            <UseCaseCard key={c.videoSlug} item={c} />
          ))}
        </Reveal>
      </div>
    </section>
  );
}

/* =====================================================================
 * FEATURES
 * ===================================================================== */

/**
 * One feature card. The themed `.mp4` clip fills the tile and swaps source URL
 * when the user toggles light/dark; the emoji icon survives
 * as the fallback for missing/disabled video.
 */
interface FeatureItem {
  /** Slug used to build the asset path (e.g. `01_real_time_gps_tracking`). */
  videoBase: string;
  /** Used as `<source>` when the user is on the dark theme. */
  videoBaseDark?: string;
  fallbackIcon: string;
  fallbackLabel: string;
  titleKey: string;
  descKey: string;
  accent: "pulse" | "shine" | "none";
}

function FeatureCard({ item }: { item: FeatureItem }) {
  const { t } = useLanguage();
  const { resolvedTheme } = useTheme();
  const isDark = resolvedTheme === "dark";
  const base = isDark ? (item.videoBaseDark ?? item.videoBase) : item.videoBase;
  const src = cdnAssetUrl(`/videos/${base}.mp4`);
  const ariaLabel = `${t(item.titleKey)} — ${t(item.descKey)}`;

  return (
    <motion.div
      variants={itemVariants}
      whileHover={{ y: -6 }}
      transition={{ duration: 0.3, ease: PREMIUM_EASE }}
      className="h-full"
    >
      <TiltCard className="h-full" max={5}>
        <Card
          className="group h-full p-0 overflow-hidden aspect-video hover:border-accent/50 hover:shadow-lg hover:shadow-accent/10"
          aria-label={ariaLabel}
        >
          {/* The card IS the video — no text overlay, just a clean motion tile. */}
          <div className="relative h-full w-full overflow-hidden bg-bg-secondary/60">
            {/* Screen-reader-only context so the cards still convey meaning. */}
            <h3 className="sr-only">{t(item.titleKey)}</h3>
            <p className="sr-only">{t(item.descKey)}</p>

            <VideoLayer
              src={src}
              skipProbe
              className="absolute inset-0 overflow-hidden"
              videoClassName="h-full w-full object-cover transition-transform duration-500 ease-out group-hover:scale-[1.03]"
              fallback={
                <div className="absolute inset-0 grid place-items-center">
                  <span
                    aria-hidden
                    className="relative text-5xl text-text-primary/80"
                  >
                    {item.fallbackIcon}
                    {item.accent === "pulse" && (
                      <span
                        aria-hidden
                        className="absolute -inset-3 rounded-full bg-accent/25 animate-pulse-ring"
                      />
                    )}
                  </span>
                </div>
              }
            />

            {/* AI card gets the moving sheen overlay, untouched by other cards. */}
            {item.accent === "shine" && (
              <span
                aria-hidden
                className="pointer-events-none absolute inset-0 bg-gradient-to-r from-transparent via-accent/15 to-transparent bg-[length:200%_100%] animate-bg-pan"
              />
            )}
          </div>
        </Card>
      </TiltCard>
    </motion.div>
  );
}

function FeaturesSection() {
  const { t } = useLanguage();
  const features: FeatureItem[] = [
    {
      videoBase: "01_real_time_gps_tracking",
      videoBaseDark: "01_real_time_gps_tracking_dark",
      fallbackIcon: "GPS",
      fallbackLabel: "GPS",
      titleKey: "features.gps.title",
      descKey: "features.gps.desc",
      accent: "pulse",
    },
    {
      videoBase: "02_ai_delay_prediction",
      videoBaseDark: "02_ai_delay_prediction_dark",
      fallbackIcon: "AI",
      fallbackLabel: "AI",
      titleKey: "features.ai.title",
      descKey: "features.ai.desc",
      accent: "shine",
    },
    {
      videoBase: "03_route_optimization",
      videoBaseDark: "03_route_optimization_dark",
      fallbackIcon: "🛣️",
      fallbackLabel: "Route optimization",
      titleKey: "features.routes.title",
      descKey: "features.routes.desc",
      accent: "none",
    },
    {
      videoBase: "04_multi_tenant_by_design",
      videoBaseDark: "04_multi_tenant_by_design_dark",
      fallbackIcon: "🏢",
      fallbackLabel: "Multi-tenant by design",
      titleKey: "features.multitenant.title",
      descKey: "features.multitenant.desc",
      accent: "none",
    },
    {
      videoBase: "05_analytics_dashboard",
      videoBaseDark: "05_analytics_dashboard_dark",
      fallbackIcon: "📊",
      fallbackLabel: "Analytics dashboard",
      titleKey: "features.analytics.title",
      descKey: "features.analytics.desc",
      accent: "none",
    },
    {
      videoBase: "06_usage_based_billing",
      videoBaseDark: "06_usage_based_billing_dark",
      fallbackIcon: "💳",
      fallbackLabel: "Usage-based billing",
      titleKey: "features.billing.title",
      descKey: "features.billing.desc",
      accent: "none",
    },
  ];

  return (
    <section
      id="features"
      className="relative py-24 px-4 sm:px-6 lg:px-8 overflow-hidden"
    >
      {/* Faint connecting grid behind the cards (decorative, desktop only). */}
      <div
        aria-hidden
        className="hidden md:block absolute inset-0 pointer-events-none opacity-40"
        style={{
          backgroundImage:
            "linear-gradient(rgb(var(--border-light)) 1px, transparent 1px), linear-gradient(90deg, rgb(var(--border-light)) 1px, transparent 1px)",
          backgroundSize: "64px 64px",
          maskImage:
            "radial-gradient(ellipse at 50% 30%, black 40%, transparent 75%)",
          WebkitMaskImage:
            "radial-gradient(ellipse at 50% 30%, black 40%, transparent 75%)",
        }}
      />

      <div className="relative max-w-7xl mx-auto">
        <Reveal variants={slideUp} className="text-center mb-14">
          <h2 className="text-3xl md:text-4xl font-bold text-text-primary mb-3">
            {t("features.title")}
          </h2>
          <p className="text-base text-text-secondary max-w-2xl mx-auto">
            {t("features.subtitle")}
          </p>
        </Reveal>

        <Reveal
          variants={containerVariants}
          className="grid grid-cols-1 md:grid-cols-2 gap-6 md:gap-8"
        >
          {features.map((feature) => (
            <FeatureCard key={feature.titleKey} item={feature} />
          ))}
        </Reveal>
      </div>
    </section>
  );
}

/* =====================================================================
 * LIVE TRACKING
 * ===================================================================== */
function LiveTrackingSection() {
  const { t, dir } = useLanguage();

  return (
    <section className="relative py-24 px-4 sm:px-6 lg:px-8 bg-bg-secondary/30">
      <div className="max-w-7xl mx-auto">
        <Reveal variants={slideUp} className="text-center mb-12">
          <div className="inline-flex items-center gap-2 mb-3">
            <span className="relative flex h-2 w-2">
              <span
                aria-hidden
                className="absolute inset-0 rounded-full bg-status-success animate-pulse-ring"
              />
              <span className="relative inline-flex h-2 w-2 rounded-full bg-status-success" />
            </span>
            <span className="text-[11px] font-semibold uppercase tracking-wider text-status-success">
              {t("live.dashboardLabel")}
            </span>
          </div>
          <h2 className="text-3xl md:text-4xl font-bold text-text-primary mb-3">
            {t("live.title")}
          </h2>
          <p className="text-base text-text-secondary max-w-2xl mx-auto">
            {t("live.subtitle")}
          </p>
        </Reveal>

        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          <Reveal variants={imageReveal} className="lg:col-span-2">
            <Card className="relative h-[min(50vh,24rem)] min-h-[240px] overflow-hidden p-0 sm:h-96">
              <LiveTrackingMap />
            </Card>
          </Reveal>

          <div className="space-y-4">
            <Reveal as="header">
              <h3 className="text-lg font-bold text-text-primary mb-3">
                {t("live.updates")}
              </h3>
            </Reveal>
            {(
              [
                { tracking: "SHAM-ABC-123", status: "in_transit", idx: 1 },
                { tracking: "SHAM-DEF-456", status: "picked_up", idx: 2 },
                { tracking: "SHAM-GHI-789", status: "delivered", idx: 3 },
              ] satisfies ReadonlyArray<{
                tracking: string;
                status: ShipmentStatus;
                idx: 1 | 2 | 3;
              }>
            ).map((update, i) => (
              <Reveal
                key={update.tracking}
                variants={slideSide(dir, "end")}
                amount={0.3}
                transition={{ delay: i * 0.1 }}
              >
                <motion.div
                  whileHover={{ y: -3 }}
                  transition={{ duration: 0.25, ease: PREMIUM_EASE }}
                  className="glass rounded-lg p-4 hover:border-accent/40 transition-colors"
                >
                  <div className="font-mono text-sm text-accent mb-2">
                    {update.tracking}
                  </div>
                  <div className="flex items-center justify-between mb-2">
                    <Badge status={update.status}>
                      {t(`status.${update.status}`)}
                    </Badge>
                    {update.status === "in_transit" && (
                      <span
                        aria-hidden
                        className="h-1.5 w-1.5 rounded-full bg-status-info animate-pulse-soft"
                      />
                    )}
                  </div>
                  <div className="text-sm text-text-secondary mb-1">
                    {t(`live.update.${update.idx}.location`)}
                  </div>
                  <div className="text-sm font-semibold text-accent">
                    {t("live.eta")}: {t(`live.update.${update.idx}.eta`)}
                  </div>
                </motion.div>
              </Reveal>
            ))}
          </div>
        </div>
      </div>
    </section>
  );
}

/* =====================================================================
 * AI ENGINE
 * ===================================================================== */
function AIEngineSection() {
  const { t, language, dir } = useLanguage();
  const pct = (n: number) => (language === "ar" ? `٪${n}` : `${n}%`);
  const RISK = 35;
  const DELAY = 23;

  return (
    <section
      id="ai-engine"
      className="relative py-24 px-4 sm:px-6 lg:px-8 overflow-hidden"
    >
      <div className="max-w-7xl mx-auto">
        <Reveal variants={slideUp} className="text-center mb-12">
          <h2 className="text-3xl md:text-4xl font-bold text-text-primary mb-3">
            {t("ai.title")}
          </h2>
          <p className="text-base text-text-secondary max-w-2xl mx-auto">
            {t("ai.subtitle")}
          </p>
        </Reveal>

        <div className="grid grid-cols-1 lg:grid-cols-2 gap-10 items-center">
          {/* ---- Left: live AI dashboard card ---- */}
          <Reveal variants={slideSide(dir, "start")} amount={0.25}>
            <Card className="relative overflow-hidden">
              <div
                aria-hidden
                className="absolute inset-0 bg-gradient-to-br from-accent/5 to-transparent pointer-events-none"
              />
              <div className="relative z-10 space-y-7">
                <div>
                  <div className="text-sm text-text-secondary mb-2">
                    {t("ai.riskLevel")}
                  </div>
                  <div className="flex items-end gap-4">
                    <AnimatedCounter
                      value={RISK}
                      duration={1.6}
                      formatter={pct}
                      className="text-4xl font-bold text-accent"
                    />
                    <div className="text-sm text-text-secondary">
                      {t("ai.lowRisk")}
                    </div>
                  </div>
                </div>

                {/* Progress bar — uses scaleX (transform) instead of width. */}
                <div className="space-y-2">
                  <div className="relative h-7 bg-bg-secondary rounded-full overflow-hidden border border-border-light">
                    <motion.div
                      className={[
                        "h-full bg-gradient-to-" +
                          (language === "ar" ? "l" : "r"),
                        "from-status-success to-brand-primary",
                        "will-change-transform",
                      ].join(" ")}
                      initial={{ scaleX: 0 }}
                      whileInView={{ scaleX: (100 - RISK) / 100 }}
                      viewport={{ once: true, amount: 0.4 }}
                      transition={{ duration: 1.4, ease: PREMIUM_EASE }}
                      style={{
                        transformOrigin: dir === "rtl" ? "right" : "left",
                      }}
                    />
                    {/* Moving sheen — uses tokens via accent at low alpha. */}
                    <span
                      aria-hidden
                      className="pointer-events-none absolute inset-y-0 left-0 w-1/3 bg-gradient-to-r from-transparent via-accent/30 to-transparent animate-shine"
                    />
                  </div>
                  <div className="flex justify-between text-xs text-text-secondary">
                    <span>{t("ai.low")}</span>
                    <span>{t("ai.high")}</span>
                  </div>
                </div>

                <div className="border-t border-border-light pt-5">
                  <div className="text-sm text-text-secondary mb-2">
                    {t("ai.delayProb")}
                  </div>
                  <AnimatedCounter
                    value={DELAY}
                    duration={1.6}
                    formatter={pct}
                    className="text-3xl font-bold text-accent"
                  />
                </div>

                <div className="border-t border-border-light pt-5">
                  <div className="text-sm text-text-secondary mb-3">
                    {t("ai.riskFactors")}
                  </div>
                  <ul className="space-y-2">
                    {[
                      t("ai.factor.weather"),
                      t("ai.factor.traffic"),
                      t("ai.factor.history"),
                    ].map((factor, i) => (
                      <Reveal
                        key={factor}
                        as="li"
                        variants={itemVariants}
                        transition={{ delay: i * 0.1 }}
                      >
                        <motion.span
                          whileHover={{ x: 3 }}
                          transition={{ duration: 0.2, ease: PREMIUM_EASE }}
                          className="text-sm text-text-secondary flex items-center gap-2"
                        >
                          <span
                            aria-hidden
                            className="w-2 h-2 bg-accent rounded-full animate-pulse-soft"
                          />
                          {factor}
                        </motion.span>
                      </Reveal>
                    ))}
                  </ul>
                </div>
              </div>
            </Card>
          </Reveal>

          {/* ---- Right: how-it-works timeline ---- */}
          <Reveal
            variants={slideSide(dir, "end")}
            amount={0.25}
            className="space-y-6"
          >
            <div>
              <h3 className="text-2xl font-bold text-text-primary mb-6">
                {t("ai.howItWorks")}
              </h3>
              <ol className="relative">
                {/* Vertical connector */}
                <span
                  aria-hidden
                  className={[
                    "absolute top-2 bottom-2 w-px bg-gradient-to-b from-accent/40 via-border-primary to-transparent",
                    dir === "rtl" ? "right-3" : "left-3",
                  ].join(" ")}
                />
                {[1, 2, 3].map((i) => (
                  <Reveal
                    as="li"
                    key={i}
                    variants={itemVariants}
                    transition={{ delay: i * 0.1 }}
                    className={[
                      "relative pb-7 last:pb-0",
                      dir === "rtl" ? "pr-10" : "pl-10",
                    ].join(" ")}
                  >
                    <span
                      aria-hidden
                      className={[
                        "absolute top-0 flex h-6 w-6 items-center justify-center rounded-full",
                        "bg-bg-card border border-accent/40 text-[11px] font-bold text-accent",
                        dir === "rtl" ? "right-0" : "left-0",
                      ].join(" ")}
                    >
                      {language === "ar" ? `٠${i}`.slice(-2) : i}
                    </span>
                    <h4 className="text-lg font-semibold text-text-primary mb-2">
                      {t(`ai.step.${i}.title`)}
                    </h4>
                    <p className="text-text-secondary">
                      {t(`ai.step.${i}.desc`)}
                    </p>
                  </Reveal>
                ))}
              </ol>
            </div>

            {/* Floating mini-cards — desktop only, decorative ambience. */}
            <div className="hidden lg:block relative h-0">
              <FloatingChip
                delay={0}
                className="absolute -top-12 right-0 max-w-[10rem]"
              >
                {t("ai.floating.prediction")}
              </FloatingChip>
              <FloatingChip
                delay={1.4}
                className="absolute -top-2 -right-4 max-w-[10rem]"
              >
                {t("ai.floating.anomaly")}
              </FloatingChip>
              <FloatingChip
                delay={2.6}
                className="absolute top-12 right-12 max-w-[10rem]"
              >
                {t("ai.floating.score")}
              </FloatingChip>
            </div>
          </Reveal>
        </div>
      </div>
    </section>
  );
}

/* =====================================================================
 * CUSTOMER SHOWCASE
 * ===================================================================== */
function CustomerShowcase() {
  const { t, language, dir } = useLanguage();

  return (
    <section className="relative py-24 px-4 sm:px-6 lg:px-8">
      <div className="max-w-7xl mx-auto grid grid-cols-1 lg:grid-cols-2 gap-10 items-center">
        {/* ---- Visual column ---- */}
        <Reveal
          variants={slideSide(dir, "start")}
          amount={0.25}
          className="relative"
        >
          <motion.div
            whileHover={{ y: -4 }}
            transition={{ duration: 0.4, ease: PREMIUM_EASE }}
            className="relative rounded-3xl overflow-hidden border border-border-light shadow-elevated aspect-[4/3]"
          >
            <CdnAssetImage
              key={language}
              path={
                language === "ar"
                  ? "/images/customer_ar.png"
                  : "/images/customer_en.png"
              }
              alt={t("showcase.eyebrow")}
              fill
              sizes="(max-width: 1024px) 100vw, 50vw"
              className="absolute inset-0 h-full w-full object-cover transition-transform duration-700 ease-out hover:scale-[1.02]"
            />
            <div
              aria-hidden
              className="absolute inset-0 bg-gradient-to-tr from-bg-primary/40 via-transparent to-transparent pointer-events-none"
            />
            {/* Floating mini-card overlay (UI illusion). */}
            <FloatingChip
              delay={0.4}
              className={[
                "absolute bottom-4 max-w-[14rem] flex-col items-start gap-1",
                dir === "rtl" ? "right-4" : "left-4",
              ].join(" ")}
            >
              <span className="text-[11px] uppercase tracking-wider text-text-muted">
                {t("showcase.floating.label")}
              </span>
              <span className="text-base font-bold text-accent">
                <AnimatedCounter
                  value={87}
                  duration={1.6}
                  formatter={(n) => (language === "ar" ? `٪${n}` : `${n}%`)}
                />
              </span>
              <span className="text-[11px] text-text-secondary">
                {t("showcase.floating.value")}
              </span>
            </FloatingChip>
          </motion.div>
          <div
            aria-hidden
            className={[
              "pointer-events-none absolute -z-10 -top-8 h-40 w-40 rounded-full bg-accent/20 blur-3xl",
              dir === "rtl" ? "-right-8" : "-left-8",
            ].join(" ")}
          />
        </Reveal>

        {/* ---- Text column ---- */}
        <Reveal variants={containerVariants} amount={0.3}>
          <motion.div
            variants={itemVariants}
            className="inline-flex items-center gap-2 rounded-full border border-accent/30 bg-accent/10 px-3 py-1 text-[11px] font-semibold uppercase tracking-wider text-accent mb-4"
          >
            {t("showcase.eyebrow")}
          </motion.div>
          <motion.h2
            variants={itemVariants}
            className="text-3xl md:text-4xl font-bold text-text-primary mb-4 leading-tight"
          >
            {t("showcase.title.1")}{" "}
            <span className="text-accent">{t("showcase.title.highlight")}</span>
          </motion.h2>
          <motion.p
            variants={itemVariants}
            className="text-text-secondary mb-6 leading-relaxed"
          >
            {t("showcase.desc")}
          </motion.p>
          <motion.ul variants={containerVariants} className="space-y-3 mb-6">
            {[1, 2, 3, 4].map((i) => (
              <motion.li
                key={i}
                variants={itemVariants}
                className="flex items-center gap-3 text-text-secondary"
              >
                <motion.span
                  initial={{ scale: 0 }}
                  whileInView={{ scale: 1 }}
                  viewport={{ once: true }}
                  transition={{
                    type: "spring",
                    stiffness: 320,
                    damping: 20,
                    delay: i * 0.05,
                  }}
                  className="flex h-6 w-6 items-center justify-center rounded-full bg-accent/15 border border-accent/30"
                >
                  <span className="h-2 w-2 rounded-full bg-accent" />
                </motion.span>
                {t(`showcase.item.${i}`)}
              </motion.li>
            ))}
          </motion.ul>
          <motion.div
            variants={itemVariants}
            whileHover={{ y: -2 }}
            whileTap={{ scale: 0.98 }}
            transition={{ duration: 0.2, ease: PREMIUM_EASE }}
            className="inline-block"
          >
            <Link href="/register">
              <Button variant="primary" size="lg">
                {t("showcase.cta")}
              </Button>
            </Link>
          </motion.div>
        </Reveal>
      </div>
    </section>
  );
}

/* =====================================================================
 * ENTERPRISE CTA
 * ===================================================================== */
function EnterpriseCTASection() {
  const { t, language } = useLanguage();

  return (
    <section
      id="enterprise"
      className="relative py-24 px-4 sm:px-6 lg:px-8 overflow-hidden"
    >
      {/* Decorative gradient backdrop — direction-aware. */}
      <div
        aria-hidden
        className={
          language === "ar"
            ? "absolute inset-0 bg-gradient-to-l from-brand-primary/20 via-bg-primary to-accent/10"
            : "absolute inset-0 bg-gradient-to-r from-brand-primary/20 via-bg-primary to-accent/10"
        }
      />
      <div
        aria-hidden
        className={
          language === "ar"
            ? "absolute inset-0 bg-gradient-to-l from-bg-primary/85 via-bg-primary/65 to-bg-primary/85"
            : "absolute inset-0 bg-gradient-to-r from-bg-primary/85 via-bg-primary/65 to-bg-primary/85"
        }
      />

      <div className="relative z-10 max-w-4xl mx-auto text-center">
        <Reveal variants={containerVariants}>
          <motion.h2
            variants={slideUp}
            className="text-3xl md:text-4xl font-bold text-text-primary mb-3"
          >
            {t("cta.title")}
          </motion.h2>
          <motion.p
            variants={itemVariants}
            className="text-base text-text-secondary mb-6"
          >
            {t("cta.subtitle")}
          </motion.p>

          <motion.div variants={scaleIn}>
            <ContactSalesForms />
          </motion.div>

          <Reveal
            variants={containerVariants}
            className="grid grid-cols-2 md:grid-cols-4 gap-4"
          >
            {[1, 2, 3, 4].map((i) => (
              <motion.div
                key={i}
                variants={itemVariants}
                whileHover={{ y: -4 }}
                transition={{ duration: 0.25, ease: PREMIUM_EASE }}
                className="glass rounded-lg p-4"
              >
                <div className="font-bold text-accent">
                  {t(`cta.trust.${i}.label`)}
                </div>
                <div className="text-sm text-text-secondary">
                  {t(`cta.trust.${i}.value`)}
                </div>
              </motion.div>
            ))}
          </Reveal>
        </Reveal>
      </div>
    </section>
  );
}

/* =====================================================================
 * FOOTER
 * ===================================================================== */
function Footer() {
  const { t, dir } = useLanguage();

  const socials = [
    { label: "X (Twitter)", href: "#", Icon: XLogo },
    { label: "LinkedIn", href: "#", Icon: LinkedInLogo },
    { label: "GitHub", href: "#", Icon: GitHubLogo },
    { label: "Facebook", href: "#", Icon: FacebookLogo },
    { label: "Instagram", href: "#", Icon: InstagramLogo },
    { label: "WhatsApp", href: "#", Icon: WhatsAppLogo },
  ];

  const columns = [
    {
      title: t("footer.product"),
      links: [
        t("footer.link.features"),
        t("footer.link.pricing"),
        t("footer.link.security"),
        t("footer.link.roadmap"),
      ],
    },
    {
      title: t("footer.company"),
      links: [
        t("footer.link.about"),
        t("footer.link.blog"),
        t("footer.link.careers"),
        t("footer.link.contact"),
      ],
    },
    {
      title: t("footer.resources"),
      links: [
        t("footer.link.docs"),
        t("footer.link.api"),
        t("footer.link.community"),
        t("footer.link.support"),
      ],
    },
    {
      title: t("footer.legal"),
      links: [
        t("footer.link.privacy"),
        t("footer.link.terms"),
        t("footer.link.cookies"),
        t("footer.link.dpa"),
      ],
    },
  ];

  // Direction-aware micro-shift for link hover.
  const linkHoverClass =
    dir === "rtl" ? "hover:-translate-x-1" : "hover:translate-x-1";

  return (
    <footer className="relative border-t border-border-light px-4 py-14 sm:px-6 lg:px-8">
      <div className="mx-auto max-w-7xl">
        <Reveal
          variants={containerVariants}
          className="mb-10 grid grid-cols-1 gap-10 sm:grid-cols-2 lg:grid-cols-6"
        >
          <motion.div
            variants={itemVariants}
            className="min-w-0 sm:col-span-2 lg:col-span-2"
          >
            <div className="mb-4">
              <BrandMark />
            </div>
            <p className="mb-4 max-w-sm text-pretty text-sm leading-relaxed text-text-secondary">
              {t("footer.desc")}
            </p>
            <div className="inline-flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-accent">
              <span aria-hidden>🇸🇾</span>
              {t("footer.madeIn")}
            </div>
          </motion.div>

          {columns.map((column) => (
            <motion.div
              key={column.title}
              variants={itemVariants}
              className="min-w-0"
            >
              <h4 className="font-semibold text-text-primary mb-3">
                {column.title}
              </h4>
              <ul className="space-y-2">
                {column.links.map((link) => (
                  <li key={link}>
                    <a
                      href="#"
                      className={[
                        "inline-block text-sm text-text-secondary hover:text-accent",
                        "transition-[color,transform] duration-200 ease-out",
                        linkHoverClass,
                        "focus:outline-none focus-visible:ring-2 focus-visible:ring-accent/40 rounded-sm",
                      ].join(" ")}
                    >
                      {link}
                    </a>
                  </li>
                ))}
              </ul>
            </motion.div>
          ))}
        </Reveal>

        <Reveal variants={fadeIn} className="border-t border-border-light pt-6">
          <div className="flex flex-col md:flex-row items-center justify-between gap-4">
            <p className="text-sm text-text-secondary">{t("footer.rights")}</p>
            <div className="flex items-center gap-3">
              {socials.map(({ label, href, Icon }) => (
                <motion.a
                  key={label}
                  href={href}
                  aria-label={label}
                  whileHover={{ y: -2, scale: 1.05, rotate: 2 }}
                  whileTap={{ scale: 0.94 }}
                  transition={{ duration: 0.2, ease: PREMIUM_EASE }}
                  className={[
                    "flex h-9 w-9 items-center justify-center rounded-full",
                    "border border-border-light bg-bg-secondary/60 text-text-secondary",
                    "transition-colors duration-200",
                    "hover:border-accent hover:text-accent",
                    "focus:outline-none focus-visible:ring-2 focus-visible:ring-accent/40",
                  ].join(" ")}
                >
                  <Icon className="h-4 w-4" />
                </motion.a>
              ))}
            </div>
          </div>
        </Reveal>
      </div>
    </footer>
  );
}

/* =====================================================================
 * MAIN
 * ===================================================================== */
export default function Home() {
  const [navMenuOpen, setNavMenuOpen] = useState(false);

  return (
    <main className="min-h-screen overflow-x-hidden bg-bg-primary">
      <Navbar onMenuOpenChange={setNavMenuOpen} />
      <HeroSection navMenuOpen={navMenuOpen} />
      <LandingTrackingSection />
      <UseCasesSection />
      <FeaturesSection />
      <LiveTrackingSection />
      <AIEngineSection />
      <CustomerShowcase />
      <PricingSection />
      <EnterpriseCTASection />
      <Footer />
    </main>
  );
}
