"use client";

/**
 * Reusable building blocks for the landing page.
 *
 * - `VideoLayer`     — lazy-loaded background video with graceful image/DOM fallback.
 * - `AnimatedCounter`— rAF counter that only starts when scrolled into view.
 * - `Reveal`         — `whileInView` wrapper bound to shared variants.
 * - `MarqueeRow`     — direction-aware infinite marquee (CSS keyframes).
 * - `TiltCard`       — subtle 3D pointer tilt (desktop only, reduced-motion safe).
 * - `FloatingChip`   — small glassy decorative chip with a slow vertical bob.
 *
 * Every helper:
 *   - inherits its visuals from existing Tailwind theme tokens / utility classes.
 *   - respects `prefers-reduced-motion`.
 *   - degrades cleanly if assets are missing (esp. video files).
 */

import {
  motion,
  useInView,
  useMotionValue,
  useReducedMotion,
  useSpring,
  useTransform,
  type MotionProps,
  type Variants,
} from "framer-motion";
import {
  useEffect,
  useRef,
  useState,
  type CSSProperties,
  type ReactNode,
} from "react";
import { itemVariants } from "./motion";

/* =====================================================================
 * VideoLayer
 * ===================================================================== */

/**
 * Per-session existence cache. We probe each video URL once with a
 * lightweight HEAD request and remember the result, so:
 *   1. Missing assets never end up mounting a `<video>` element (which
 *      would emit `404` + `MEDIA_ELEMENT_ERROR` noise in the console).
 *   2. Present assets only pay the HEAD cost once per session.
 *
 * Anything other than a 2xx (including network errors, CORS denials, or
 * `disabled = true`) resolves to `false` → fallback only.
 */
const videoExistsCache = new Map<string, Promise<boolean>>();

const videosDisabled =
  typeof process !== "undefined" &&
  process.env.NEXT_PUBLIC_DISABLE_LANDING_VIDEOS === "true";

function checkVideoExists(src: string): Promise<boolean> {
  if (videosDisabled) return Promise.resolve(false);
  if (typeof window === "undefined" || typeof fetch === "undefined") {
    return Promise.resolve(false);
  }
  let cached = videoExistsCache.get(src);
  if (cached) return cached;
  cached = fetch(src, { method: "HEAD", cache: "force-cache" })
    .then((r) => r.ok)
    .catch(() => false);
  videoExistsCache.set(src, cached);
  return cached;
}

/**
 * Derive the right `<source type="...">` value from the file extension so
 * the component handles `.mp4`, `.webm`, `.ogv`, and `.mov` without callers
 * having to pass a MIME prop.
 */
function deriveMimeType(src: string): string {
  const lower = src.toLowerCase().split("?")[0];
  if (lower.endsWith(".webm")) return "video/webm";
  if (lower.endsWith(".ogg") || lower.endsWith(".ogv")) return "video/ogg";
  if (lower.endsWith(".mov")) return "video/quicktime";
  return "video/mp4";
}

interface VideoLayerProps {
  /** Path under `/public`, e.g. `/videos/hero-logistics.mp4`. */
  src: string;
  /** Optional poster image shown while video loads. */
  poster?: string;
  /** Wrapper className. Defaults to absolute fill. */
  className?: string;
  /** Inner <video> className. Defaults to object-cover full-bleed. */
  videoClassName?: string;
  /** If true, load eagerly (use only for above-the-fold hero). */
  priority?: boolean;
  /** If true (default), `aria-hidden` and `pointer-events-none`. */
  decorative?: boolean;
  /**
   * Rendered behind the video as the persistent base layer. If the video
   * fails to load (missing asset, decoder error, etc.), the fallback is
   * what the user sees — so the page never breaks.
   */
  fallback?: ReactNode;
  /** Inline style passthrough (e.g. for opacity control via tokens). */
  style?: CSSProperties;
  /**
   * Skip the HEAD existence probe and mount the <video> immediately when
   * near the viewport. Use this when you *know* the asset is present —
   * relies on the <video>'s own `onError` to fall back if it isn't.
   */
  skipProbe?: boolean;
}

export function VideoLayer({
  src,
  poster,
  className = "absolute inset-0 overflow-hidden",
  videoClassName = "h-full w-full object-cover",
  priority = false,
  decorative = true,
  fallback,
  style,
  skipProbe = false,
}: VideoLayerProps) {
  const wrapperRef = useRef<HTMLDivElement>(null);
  const videoRef = useRef<HTMLVideoElement>(null);
  /**
   * Lifecycle (per VideoLayer instance):
   *   probing  → HEAD has not resolved yet
   *   ok       → HEAD said 2xx, mount the `<video>`
   *   missing  → HEAD failed or videos disabled, render only fallback
   */
  const initialState: "probing" | "ok" | "missing" = videosDisabled
    ? "missing"
    : skipProbe
      ? "ok"
      : "probing";
  const [state, setState] = useState<"probing" | "ok" | "missing">(
    initialState,
  );
  const [nearViewport, setNearViewport] = useState(priority);
  /**
   * Becomes `true` once the browser confirms it can paint frames
   * (`canplay` / `playing`). Used to cross-fade the fallback out and the
   * `<video>` in, so the user never sees a one-frame static "poster" gap.
   */
  const [videoReady, setVideoReady] = useState(false);

  // Reset the state machine when `src` changes (e.g. theme swap → different
  // URL). Effect runs post-render, so the previous frame may briefly show
  // the old video; `key={src}` on the <video> below also forces a remount.
  useEffect(() => {
    setState(initialState);
    setVideoReady(false);
    // We intentionally depend on `src` (the changing input) rather than
    // `initialState`, because the latter is derived from props and a
    // theme/src swap is what triggers a real reset.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [src]);

  // Defer probing/loading until the section is near the viewport.
  useEffect(() => {
    if (priority || nearViewport) return;
    const node = wrapperRef.current;
    if (!node || typeof IntersectionObserver === "undefined") {
      setNearViewport(true);
      return;
    }
    const obs = new IntersectionObserver(
      (entries) => {
        for (const e of entries) {
          if (e.isIntersecting) {
            setNearViewport(true);
            obs.disconnect();
            break;
          }
        }
      },
      { rootMargin: "300px" },
    );
    obs.observe(node);
    return () => obs.disconnect();
  }, [priority, nearViewport]);

  // Probe the asset once the layer is near viewport; mount video only on success.
  useEffect(() => {
    if (skipProbe) return; // caller guarantees the asset exists
    if (!nearViewport || state !== "probing") return;
    let cancelled = false;
    checkVideoExists(src).then((ok) => {
      if (cancelled) return;
      setState(ok ? "ok" : "missing");
    });
    return () => {
      cancelled = true;
    };
  }, [nearViewport, state, src, skipProbe]);

  /**
   * Reliable autoplay across browsers:
   *   1. Force `muted = true` imperatively — React's `muted` prop has a
   *      long-standing hydration quirk where the DOM attribute can be
   *      missing on first paint, which kills autoplay.
   *   2. Call `play()` once the element is mounted.
   *   3. Re-arm play() every time the layer scrolls back into view, and
   *      pause when it leaves to save CPU/battery and free Chrome's
   *      concurrent-autoplay budget for other videos on the page.
   *
   * Deps include `nearViewport` because the <video> element is only mounted
   * once we cross that gate — without it the effect would run with a null
   * `videoRef` on first pass and never re-fire.
   */
  useEffect(() => {
    if (state !== "ok" || !nearViewport) return;
    const node = wrapperRef.current;
    const v = videoRef.current;
    if (!node || !v) return;

    const start = () => {
      const el = videoRef.current;
      if (!el) return;
      el.muted = true;
      el.defaultMuted = true;
      el.playsInline = true;
      el.loop = true;
      // If the element thinks it's already playing but no frames are
      // flowing (Chrome's autoplay budget throttling), nudging
      // currentTime forces the decoder to wake up.
      if (el.paused || el.readyState < 2) {
        const p = el.play();
        if (p && typeof p.catch === "function") p.catch(() => {});
      }
    };

    start();
    // Some browsers need a second nudge after the codec/track is wired up.
    const t = window.setTimeout(start, 250);

    if (typeof IntersectionObserver === "undefined") {
      return () => window.clearTimeout(t);
    }
    const obs = new IntersectionObserver(
      (entries) => {
        for (const e of entries) {
          const el = videoRef.current;
          if (!el) return;
          if (e.isIntersecting) {
            start();
          } else {
            el.pause();
          }
        }
      },
      { threshold: 0 },
    );
    obs.observe(node);
    return () => {
      window.clearTimeout(t);
      obs.disconnect();
    };
  }, [state, nearViewport]);

  // Once we know the asset is mountable (`state === 'ok'`) AND the layer is
  // close to the viewport, render the <video>. Skipping the `nearViewport`
  // gate would cause every video on the page to start fetching on first
  // paint — which is exactly what we're trying to avoid.
  const shouldMountVideo = state === "ok" && nearViewport;
  // When mounted we're always "close enough" to load aggressively, so the
  // first frame is ready by the time the user is looking at the card.
  const preloadAttr = shouldMountVideo ? "auto" : "none";

  return (
    <div
      ref={wrapperRef}
      className={`${className} ${decorative ? "pointer-events-none" : ""}`}
      style={style}
      aria-hidden={decorative ? true : undefined}
    >
      {fallback && (
        <div
          aria-hidden
          className={`absolute inset-0 transition-opacity duration-500 ease-out ${
            videoReady ? "opacity-0" : "opacity-100"
          }`}
        >
          {fallback}
        </div>
      )}
      {shouldMountVideo && (
        <video
          ref={videoRef}
          key={src}
          className={`relative ${videoClassName}`}
          style={{
            opacity: videoReady ? 1 : 0,
            transition: "opacity 500ms ease-out",
          }}
          autoPlay
          muted
          loop
          playsInline
          preload={preloadAttr}
          poster={poster}
          aria-hidden={decorative ? true : undefined}
          onLoadedMetadata={(e) => {
            // Final safety: at metadata-loaded time, ensure muted is set
            // and try to play. Some browsers (Chrome on battery saver,
            // Safari) sometimes need this extra nudge.
            const el = e.currentTarget;
            el.muted = true;
            const p = el.play();
            if (p && typeof p.catch === "function") p.catch(() => {});
          }}
          // Only fade in once frames are *actually* flowing — `canplay`
          // would lie about it and leave us with a fade-out fallback over
          // a blank video element if the browser throttled autoplay.
          onPlaying={() => setVideoReady(true)}
          onPause={() => {
            // Pausing happens when the IO scrolls us off-screen; if we kept
            // `videoReady` true the cross-fade would skip and re-show a
            // blank frame on the next intersect. Re-arm the fallback.
            setVideoReady(false);
          }}
          onError={() => {
            setVideoReady(false);
            setState("missing");
          }}
        >
          <source src={src} type={deriveMimeType(src)} />
        </video>
      )}
    </div>
  );
}

/* =====================================================================
 * AnimatedCounter
 * ===================================================================== */

interface AnimatedCounterProps {
  value: number;
  duration?: number; // seconds
  prefix?: string;
  suffix?: string;
  /** Custom integer/float formatter (e.g. for Arabic-Indic digits). */
  formatter?: (n: number) => string;
  /** When true (default), only animate after entering the viewport. */
  startWhenVisible?: boolean;
  className?: string;
}

export function AnimatedCounter({
  value,
  duration = 1.6,
  prefix = "",
  suffix = "",
  formatter,
  startWhenVisible = true,
  className,
}: AnimatedCounterProps) {
  const ref = useRef<HTMLSpanElement>(null);
  const inView = useInView(ref, { once: true, margin: "-50px" });
  const reduce = useReducedMotion();
  const [display, setDisplay] = useState(reduce ? value : 0);

  useEffect(() => {
    if (reduce) {
      setDisplay(value);
      return;
    }
    if (startWhenVisible && !inView) return;
    let raf = 0;
    const start = performance.now();
    const tick = (now: number) => {
      const t = Math.min(1, (now - start) / (duration * 1000));
      const eased = 1 - Math.pow(1 - t, 3); // easeOutCubic
      setDisplay(Math.round(value * eased));
      if (t < 1) raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [value, duration, inView, startWhenVisible, reduce]);

  const formatted = formatter ? formatter(display) : String(display);
  return (
    <span ref={ref} className={className}>
      {prefix}
      {formatted}
      {suffix}
    </span>
  );
}

/* =====================================================================
 * Reveal
 * ===================================================================== */

type Tag = "div" | "section" | "article" | "header" | "span" | "li" | "ul";

interface RevealProps extends Omit<MotionProps, "children" | "variants"> {
  children: ReactNode;
  variants?: Variants;
  amount?: number;
  className?: string;
  as?: Tag;
}

export function Reveal({
  children,
  variants = itemVariants,
  amount = 0.2,
  className,
  as = "div",
  ...rest
}: RevealProps) {
  // Map element name → corresponding motion component.
  const Comp =
    as === "section"
      ? motion.section
      : as === "article"
        ? motion.article
        : as === "header"
          ? motion.header
          : as === "span"
            ? motion.span
            : as === "li"
              ? motion.li
              : as === "ul"
                ? motion.ul
                : motion.div;
  return (
    <Comp
      initial="hidden"
      whileInView="visible"
      viewport={{ once: true, amount }}
      variants={variants}
      className={className}
      {...rest}
    >
      {children}
    </Comp>
  );
}

/* =====================================================================
 * MarqueeRow
 * ===================================================================== */

interface MarqueeRowProps {
  children: ReactNode;
  /** Loop duration in seconds. Lower = faster. */
  speed?: number;
  className?: string;
  /** Track wrapper className. */
  trackClassName?: string;
  /** Pause CSS animation on hover (desktop). */
  pauseOnHover?: boolean;
  /**
   * Travel direction in document order: `forward` is the default visual
   * scan direction (left in LTR, right in RTL via the global CSS rule).
   * `reverse` flips it.
   */
  reverse?: boolean;
}

export function MarqueeRow({
  children,
  speed = 32,
  className = "",
  trackClassName = "gap-12",
  pauseOnHover = true,
  reverse = false,
}: MarqueeRowProps) {
  const reduce = useReducedMotion();

  if (reduce) {
    // Static row — still readable, no infinite motion.
    return (
      <div
        className={`flex flex-wrap items-center justify-center ${trackClassName} ${className}`}
      >
        {children}
      </div>
    );
  }

  const animClass = reverse ? "animate-marquee-right" : "animate-marquee-left";
  return (
    <div className={`group overflow-hidden ${className}`}>
      <div
        className={`flex w-max ${animClass} ${
          pauseOnHover ? "group-hover:[animation-play-state:paused]" : ""
        }`}
        style={{ animationDuration: `${speed}s` }}
      >
        <div className={`flex shrink-0 items-center ${trackClassName}`}>
          {children}
        </div>
        <div
          className={`flex shrink-0 items-center ${trackClassName}`}
          aria-hidden
        >
          {children}
        </div>
      </div>
    </div>
  );
}

/* =====================================================================
 * TiltCard — subtle pointer-driven 3D tilt (desktop only)
 * ===================================================================== */

interface TiltCardProps {
  children: ReactNode;
  className?: string;
  /** Max rotation in degrees on each axis. Keep tasteful. */
  max?: number;
}

export function TiltCard({ children, className, max = 6 }: TiltCardProps) {
  const ref = useRef<HTMLDivElement>(null);
  const reduce = useReducedMotion();
  const x = useMotionValue(0);
  const y = useMotionValue(0);
  const sx = useSpring(x, { stiffness: 220, damping: 24, mass: 0.6 });
  const sy = useSpring(y, { stiffness: 220, damping: 24, mass: 0.6 });
  const rotateX = useTransform(sy, (v) => -v * max);
  const rotateY = useTransform(sx, (v) => v * max);

  if (reduce) return <div className={className}>{children}</div>;

  const onMove = (e: React.PointerEvent<HTMLDivElement>) => {
    // Skip on touch / coarse pointers (also keeps mobile light).
    if (e.pointerType !== "mouse") return;
    const r = ref.current?.getBoundingClientRect();
    if (!r) return;
    x.set((e.clientX - r.left) / r.width - 0.5);
    y.set((e.clientY - r.top) / r.height - 0.5);
  };
  const onLeave = () => {
    x.set(0);
    y.set(0);
  };

  return (
    <motion.div
      ref={ref}
      onPointerMove={onMove}
      onPointerLeave={onLeave}
      style={{ rotateX, rotateY, transformPerspective: 1000 }}
      className={className}
    >
      {children}
    </motion.div>
  );
}

/* =====================================================================
 * FloatingChip — small glassy decorative chip with vertical bob
 * ===================================================================== */

interface FloatingChipProps {
  children: ReactNode;
  className?: string;
  /** Animation delay in seconds (use to desync sibling chips). */
  delay?: number;
}

export function FloatingChip({
  children,
  className = "",
  delay = 0,
}: FloatingChipProps) {
  const reduce = useReducedMotion();
  const animationStyle: CSSProperties = reduce
    ? {}
    : { animationDelay: `${delay}s` };
  return (
    <div
      className={`glass rounded-xl px-3 py-2 text-xs font-medium text-text-primary shadow-soft ${
        reduce ? "" : "animate-float-y"
      } ${className}`}
      style={animationStyle}
    >
      {children}
    </div>
  );
}
