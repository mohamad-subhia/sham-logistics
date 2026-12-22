"use client";

import Image from "next/image";
import Link from "next/link";
import { useLanguage } from "@/context/LanguageContext";
import { cdnAssetUrl } from "@/lib/cdn";

type Size = "xs" | "sm" | "md" | "lg" | "xl";

const DIMENSIONS: Record<Size, { box: number; font: string }> = {
  xs: { box: 56, font: "text-[11px]" },
  sm: { box: 72, font: "text-xs" },
  md: { box: 88, font: "text-sm" },
  lg: { box: 120, font: "text-base" },
  xl: { box: 176, font: "text-lg" },
};

interface BrandLogoProps {
  /** Size of the square logo mark */
  size?: Size;
  /** Whether to show the brand wordmark beside the logo */
  showWordmark?: boolean;
  /** Optional tagline under the wordmark */
  tagline?: string | null;
  /** Wrap the logo in a Link to "/" */
  href?: string | null;
  /** Add a subtle status dot (e.g. to indicate "live") */
  statusDot?: boolean;
  /** Additional class names applied to the root element */
  className?: string;
  /** Additional class names applied to the logo mark wrapper only */
  markClassName?: string;
  /** Hide wordmark on small screens (sm:hidden breakpoint) */
  responsiveWordmark?: boolean;
}

/**
 * Unified brand lockup. Renders the localized logo image (Arabic / English)
 * with an optional wordmark and tagline. Use this everywhere instead of the
 * previous gradient + single-letter placeholder.
 */
export function BrandLogo({
  size = "md",
  showWordmark = true,
  tagline = null,
  href = "/",
  statusDot = false,
  className = "",
  markClassName = "",
  responsiveWordmark = false,
}: BrandLogoProps) {
  const { language, t } = useLanguage();
  const { box } = DIMENSIONS[size];
  const src = cdnAssetUrl(
    language === "ar" ? "/logo/Logo-ar.png" : "/logo/Logo-en.png",
  );
  const alt = t("brand.name");

  const markerSide = language === "ar" ? "-right-0.5" : "-left-0.5";

  const mark = (
    <div
      className={`relative shrink-0 ${markClassName}`}
      style={{ width: box, height: box }}
    >
      <Image
        src={src}
        alt={alt}
        width={box * 2}
        height={box * 2}
        priority
        className="h-full w-full object-contain select-none drop-shadow-[0_4px_10px_rgba(200,169,81,0.25)]"
      />
      {statusDot && (
        <span
          className={`absolute ${markerSide} -top-0.5 h-2.5 w-2.5 rounded-full border-2 border-bg-secondary bg-status-success`}
        />
      )}
    </div>
  );

  const lockup = (
    <div className={`flex items-center gap-2.5 ${className}`}>
      {mark}
      {showWordmark && (
        <div className="leading-tight">
          <div
            className={`font-bold text-text-primary tracking-tight ${
              responsiveWordmark ? "hidden md:block text-sm lg:text-base" : ""
            }`}
          >
            {t("brand.name")}
          </div>
          {tagline !== null && (
            <div
              className={`text-[10px] uppercase tracking-[0.14em] text-text-muted lg:tracking-[0.18em] ${
                responsiveWordmark
                  ? "hidden md:block max-w-[10rem] truncate lg:max-w-none lg:whitespace-normal"
                  : ""
              }`}
            >
              {tagline ?? t("brand.tagline")}
            </div>
          )}
        </div>
      )}
    </div>
  );

  if (href) {
    return (
      <Link href={href} className="inline-flex items-center group">
        {lockup}
      </Link>
    );
  }

  return lockup;
}
