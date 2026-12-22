"use client";

import Image from "next/image";
import { type CSSProperties, ReactNode, useState } from "react";
import { BrandLogo } from "@/components/ui/BrandLogo";
import { useLanguage } from "@/context/LanguageContext";

export type AuthMediaVariant = "fullBleed" | "card3d";
export type AuthMediaFitMode = "cover" | "contain";
export type AuthMediaOverlay = "light" | "dark" | "none";
export type AuthMediaBadge =
  | "liveTracking"
  | "qrReady"
  | "lastMile"
  | "tagline";

interface AuthMediaPanelProps {
  kind: "image" | "video";
  src: string;
  alt?: string;
  footer?: ReactNode;
  variant?: AuthMediaVariant;
  showBrand?: boolean;
  fitMode?: AuthMediaFitMode;
  objectPosition?: string;
  overlay?: AuthMediaOverlay;
  /** @deprecated Use `overlay` instead */
  overlayStrength?: AuthMediaOverlay;
  badges?: AuthMediaBadge[];
  /** Static fallback when video fails to load */
  fallbackSrc?: string;
}

const BADGE_I18N: Record<AuthMediaBadge, string> = {
  liveTracking: "auth.media.badge.liveTracking",
  qrReady: "auth.media.badge.qrReady",
  lastMile: "auth.media.badge.lastMile",
  tagline: "brand.tagline",
};

const BADGE_LAYOUT: Record<
  AuthMediaBadge,
  { className: string; accent?: boolean }
> = {
  liveTracking: {
    className: "top-3 left-3 sm:top-4 sm:left-4",
    accent: true,
  },
  qrReady: {
    className: "top-3 right-3 sm:top-4 sm:right-4",
  },
  lastMile: {
    className: "bottom-3 left-3 sm:bottom-4 sm:left-4",
  },
  tagline: {
    className: "bottom-3 right-3 sm:bottom-4 sm:right-4",
    accent: true,
  },
};

const OVERLAY_STYLES: Record<
  AuthMediaOverlay,
  { side: string; bottom: string; edge: string } | null
> = {
  light: {
    side: "from-bg-primary/30 via-bg-primary/8 to-transparent",
    bottom: "from-bg-primary/50 via-transparent to-transparent",
    edge: "from-bg-primary/20 to-transparent",
  },
  dark: {
    side: "from-bg-primary/55 via-bg-primary/22 to-transparent",
    bottom: "from-bg-primary/90 via-bg-primary/28 to-transparent",
    edge: "from-bg-primary/35 to-transparent",
  },
  none: null,
};

const DEFAULT_OBJECT_POSITION: Record<string, string> = {
  "image:cover": "center 26%",
  "video:cover": "center center",
  "video:contain": "center center",
};

const CARD3D_FRAME: CSSProperties = {
  width: "min(760px, calc(50vw - 4rem))",
  height: "calc(100vh - 3rem)",
  maxHeight: "calc(100vh - 3rem)",
};

function Card3DBadges({ badges }: { badges: AuthMediaBadge[] }) {
  const { t } = useLanguage();

  return (
    <>
      {badges.map((key) => {
        const layout = BADGE_LAYOUT[key];
        return (
          <span
            key={key}
            className={`pointer-events-none absolute z-20 max-w-[9.5rem] rounded-full border px-2 py-1 text-[9px] font-semibold shadow-md backdrop-blur-md sm:max-w-[11rem] sm:px-2.5 sm:py-1 sm:text-[10px] ${layout.className} ${
              key === "tagline"
                ? "normal-case tracking-normal leading-snug"
                : "uppercase tracking-wide"
            } ${
              layout.accent
                ? "border-accent/40 bg-accent/15 text-accent"
                : "border-white/15 bg-black/35 text-white/90"
            }`}
          >
            {t(BADGE_I18N[key])}
          </span>
        );
      })}
    </>
  );
}

function Card3DMediaSurface({
  kind,
  src,
  alt,
  fitMode,
  objectPosition,
  badges,
  fallbackSrc,
}: {
  kind: "image" | "video";
  src: string;
  alt: string;
  fitMode: AuthMediaFitMode;
  objectPosition: string;
  badges: AuthMediaBadge[];
  fallbackSrc?: string;
}) {
  const [mediaFailed, setMediaFailed] = useState(false);
  const showImage =
    kind === "image" || (kind === "video" && mediaFailed && fallbackSrc);
  const imageSrc = kind === "image" ? src : (fallbackSrc ?? src);
  const mediaFitClass =
    fitMode === "contain" ? "object-contain" : "object-cover";

  return (
    <div className="relative h-full min-h-0 w-full overflow-hidden bg-gradient-to-br from-[#0a2219] via-[#101820] to-[#1a1a2e]">
      {showImage ? (
        <Image
          src={imageSrc}
          alt={alt}
          fill
          priority
          sizes="(max-width: 1280px) 48vw, 760px"
          className={mediaFitClass}
          style={{ objectPosition }}
          onError={() => setMediaFailed(true)}
        />
      ) : (
        <video
          key={src}
          src={src}
          poster={fallbackSrc}
          autoPlay
          muted
          loop
          playsInline
          preload="auto"
          className={`absolute inset-0 h-full w-full ${mediaFitClass}`}
          style={{ objectPosition }}
          onError={() => setMediaFailed(true)}
        />
      )}
      <div
        className="pointer-events-none absolute inset-0 bg-gradient-to-t from-black/10 via-transparent to-transparent"
        aria-hidden
      />
      {badges.length > 0 ? <Card3DBadges badges={badges} /> : null}
    </div>
  );
}

function Card3DMedia({
  kind,
  src,
  alt,
  fitMode,
  objectPosition,
  badges,
  fallbackSrc,
}: {
  kind: "image" | "video";
  src: string;
  alt: string;
  fitMode: AuthMediaFitMode;
  objectPosition: string;
  badges: AuthMediaBadge[];
  fallbackSrc?: string;
}) {
  const { language } = useLanguage();
  const tilt =
    language === "ar"
      ? "[transform:rotateY(1deg)_rotateX(0.5deg)]"
      : "[transform:rotateY(-1deg)_rotateX(0.5deg)]";

  return (
    <aside
      className="relative hidden h-full min-h-0 w-full items-center justify-center overflow-hidden px-6 py-6 lg:flex xl:px-10"
      aria-label={alt}
    >
      <div
        className="pointer-events-none absolute inset-0 bg-[radial-gradient(ellipse_at_25%_20%,rgba(16,79,59,0.22),transparent_50%)]"
        aria-hidden
      />
      <div
        className="pointer-events-none absolute inset-0 bg-[radial-gradient(ellipse_at_75%_80%,rgba(200,169,81,0.12),transparent_45%)]"
        aria-hidden
      />
      <div
        className="pointer-events-none absolute inset-0 bg-gradient-to-br from-bg-primary via-[#101820] to-[#0d1512]"
        aria-hidden
      />

      <div
        className="relative z-10 mx-auto shrink-0 [perspective:1200px]"
        style={CARD3D_FRAME}
      >
        <div
          className={`relative h-full w-full ${tilt}`}
          style={{ transformStyle: "preserve-3d" }}
        >
          <div
            className="pointer-events-none absolute inset-0 rounded-[1.75rem] bg-gradient-to-br from-accent/20 via-brand-primary/10 to-transparent opacity-70 blur-xl sm:rounded-[2rem]"
            aria-hidden
          />

          <div className="relative flex h-full min-h-0 w-full flex-col overflow-hidden rounded-[1.75rem] border border-white/12 bg-[#080f0d] shadow-xl shadow-black/40 sm:rounded-[2rem]">
            <div className="flex h-14 shrink-0 items-center justify-center border-b border-white/5 bg-[#060b0a]">
              <div
                className="h-1.5 w-10 rounded-full bg-white/10"
                aria-hidden
              />
            </div>

            <div className="relative min-h-0 flex-1 overflow-hidden">
              <Card3DMediaSurface
                kind={kind}
                src={src}
                alt={alt}
                fitMode={fitMode}
                objectPosition={objectPosition}
                badges={badges}
                fallbackSrc={fallbackSrc}
              />
            </div>

            <div className="flex h-14 shrink-0 items-center justify-center border-t border-white/5 bg-[#060b0a]">
              <div className="h-1 w-14 rounded-full bg-white/10" aria-hidden />
            </div>
          </div>
        </div>
      </div>
    </aside>
  );
}

function sharedVideoProps(src: string) {
  return {
    src,
    autoPlay: true,
    muted: true,
    loop: true,
    playsInline: true,
    preload: "auto" as const,
  };
}

/**
 * Left media column for auth pages (desktop only, hidden below lg).
 */
export function AuthMediaPanel({
  kind,
  src,
  alt = "",
  footer,
  variant = "fullBleed",
  showBrand = true,
  fitMode = "cover",
  objectPosition,
  overlay,
  overlayStrength,
  badges = [],
  fallbackSrc,
}: AuthMediaPanelProps) {
  const { language } = useLanguage();
  const resolvedOverlay: AuthMediaOverlay =
    overlay ?? overlayStrength ?? (footer ? "dark" : "light");
  const pos =
    objectPosition ??
    DEFAULT_OBJECT_POSITION[`${kind}:${fitMode}`] ??
    "center center";

  if (variant === "card3d") {
    return (
      <Card3DMedia
        kind={kind}
        src={src}
        alt={alt}
        fitMode={fitMode}
        objectPosition={pos}
        badges={badges}
        fallbackSrc={fallbackSrc}
      />
    );
  }

  const overlayStyles = OVERLAY_STYLES[resolvedOverlay];
  const gradientSide =
    overlayStyles &&
    (language === "ar"
      ? `bg-gradient-to-l ${overlayStyles.side}`
      : `bg-gradient-to-r ${overlayStyles.side}`);
  const edgeBlend =
    overlayStyles &&
    (language === "ar"
      ? `bg-gradient-to-l ${overlayStyles.edge}`
      : `bg-gradient-to-r ${overlayStyles.edge}`);

  const renderFullBleedMedia = () => {
    if (fitMode === "contain") {
      return (
        <>
          <div
            className="absolute inset-0 bg-gradient-to-br from-brand-primary/20 via-bg-primary to-[#141820]"
            aria-hidden
          />
          <div className="absolute inset-0 flex items-center justify-center px-6 py-16">
            {kind === "video" ? (
              <video
                key={src}
                {...sharedVideoProps(src)}
                className="max-h-full max-w-full object-contain"
                style={{ objectPosition: pos }}
              />
            ) : (
              <div className="relative h-full w-full">
                <Image
                  key={src}
                  src={src}
                  alt={alt}
                  fill
                  priority
                  sizes="50vw"
                  className="object-contain"
                  style={{ objectPosition: pos }}
                />
              </div>
            )}
          </div>
        </>
      );
    }

    if (kind === "video") {
      return (
        <video
          key={src}
          {...sharedVideoProps(src)}
          className="absolute inset-0 h-full w-full object-cover"
          style={{ objectPosition: pos }}
        />
      );
    }

    return (
      <Image
        key={src}
        src={src}
        alt={alt}
        fill
        priority
        sizes="50vw"
        className="object-cover"
        style={{ objectPosition: pos }}
      />
    );
  };

  const hasChrome = showBrand || footer;

  return (
    <div className="relative hidden min-h-screen overflow-hidden lg:sticky lg:top-0 lg:block lg:h-screen lg:max-h-screen lg:min-h-0">
      <div className="relative h-full w-full">
        {renderFullBleedMedia()}

        {gradientSide ? (
          <div className={`absolute inset-0 ${gradientSide}`} aria-hidden />
        ) : null}
        {overlayStyles?.bottom ? (
          <div
            className={`absolute inset-0 bg-gradient-to-t ${overlayStyles.bottom}`}
            aria-hidden
          />
        ) : null}
        {edgeBlend ? (
          <div
            className={`absolute inset-y-0 ${language === "ar" ? "left-0 w-20" : "right-0 w-20"} ${edgeBlend}`}
            aria-hidden
          />
        ) : null}

        {hasChrome ? (
          <div className="relative z-10 flex h-full min-h-0 flex-col justify-between p-8 xl:p-10">
            {showBrand ? <BrandLogo size="md" tagline="" href="/" /> : <span />}
            {footer ? (
              <div className="max-w-sm shrink-0 pb-4 pt-6">{footer}</div>
            ) : (
              <span className="sr-only">{alt}</span>
            )}
          </div>
        ) : (
          <span className="sr-only">{alt}</span>
        )}
      </div>
    </div>
  );
}
