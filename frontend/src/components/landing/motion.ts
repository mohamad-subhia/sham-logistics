/**
 * Shared Framer Motion variants & easing for the landing page.
 *
 * - All transforms are GPU-friendly (opacity / x / y / scale / blur).
 * - Premium ease-out used everywhere by default.
 * - `prefers-reduced-motion` is handled at component level via
 *   `useReducedMotion()` from framer-motion.
 */
import type { Variants } from "framer-motion";

/** Premium ease-out cubic — Webflow-style polish. */
export const PREMIUM_EASE: [number, number, number, number] = [
  0.22, 1, 0.36, 1,
];

/* ---------- group / item ---------- */

export const containerVariants: Variants = {
  hidden: { opacity: 0 },
  visible: {
    opacity: 1,
    transition: {
      staggerChildren: 0.08,
      delayChildren: 0.15,
    },
  },
};

export const itemVariants: Variants = {
  hidden: { opacity: 0, y: 24, filter: "blur(6px)" },
  visible: {
    opacity: 1,
    y: 0,
    filter: "blur(0px)",
    transition: { duration: 0.55, ease: PREMIUM_EASE },
  },
};

/* ---------- atomic reveals ---------- */

export const fadeIn: Variants = {
  hidden: { opacity: 0 },
  visible: { opacity: 1, transition: { duration: 0.45, ease: PREMIUM_EASE } },
};

export const slideUp: Variants = {
  hidden: { opacity: 0, y: 32 },
  visible: {
    opacity: 1,
    y: 0,
    transition: { duration: 0.6, ease: PREMIUM_EASE },
  },
};

/**
 * Direction-aware horizontal slide. `from` is in document order:
 *   - `start` = visually leading edge (left in LTR, right in RTL)
 *   - `end`   = visually trailing edge (right in LTR, left in RTL)
 *
 * Use the helper `slideSide()` below to pick a value at runtime.
 */
export const slideSideLTR_start: Variants = {
  hidden: { opacity: 0, x: -32 },
  visible: {
    opacity: 1,
    x: 0,
    transition: { duration: 0.6, ease: PREMIUM_EASE },
  },
};

export const slideSideLTR_end: Variants = {
  hidden: { opacity: 0, x: 32 },
  visible: {
    opacity: 1,
    x: 0,
    transition: { duration: 0.6, ease: PREMIUM_EASE },
  },
};

/** Returns the appropriate variants for a `start` or `end`-side reveal under the current dir. */
export function slideSide(dir: "ltr" | "rtl", from: "start" | "end"): Variants {
  const ltrSign = from === "start" ? -1 : 1;
  const sign = dir === "rtl" ? -ltrSign : ltrSign;
  return {
    hidden: { opacity: 0, x: sign * 32 },
    visible: {
      opacity: 1,
      x: 0,
      transition: { duration: 0.6, ease: PREMIUM_EASE },
    },
  };
}

export const scaleIn: Variants = {
  hidden: { opacity: 0, scale: 0.96 },
  visible: {
    opacity: 1,
    scale: 1,
    transition: { duration: 0.55, ease: PREMIUM_EASE },
  },
};

export const imageReveal: Variants = {
  hidden: { opacity: 0, scale: 1.04, filter: "blur(8px)" },
  visible: {
    opacity: 1,
    scale: 1,
    filter: "blur(0px)",
    transition: { duration: 0.7, ease: PREMIUM_EASE },
  },
};

export const sectionHeaderReveal: Variants = {
  hidden: {},
  visible: {
    transition: { staggerChildren: 0.1, delayChildren: 0.05 },
  },
};

/* ---------- looping motion (used inline via animate prop) ---------- */

export const floatingLoop = {
  y: [0, -8, 0],
  transition: { duration: 7, ease: "easeInOut" as const, repeat: Infinity },
};

export const pulseLoop = {
  scale: [1, 1.04, 1],
  opacity: [0.85, 1, 0.85],
  transition: { duration: 2.4, ease: "easeInOut" as const, repeat: Infinity },
};

/* ---------- hover ---------- */

export const cardHover = {
  y: -6,
  transition: { duration: 0.3, ease: PREMIUM_EASE },
};

export const cardHoverStrong = {
  y: -8,
  transition: { duration: 0.3, ease: PREMIUM_EASE },
};

/* ---------- helpers ---------- */

/** Sign helper for direction-aware x animation. LTR → +1, RTL → -1. */
export const dirX = (dir: "ltr" | "rtl", value = 1) =>
  dir === "rtl" ? -value : value;
