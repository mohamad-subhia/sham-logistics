/**
 * CDN URL helpers — platform assets may live on R2 or fall back to Next.js /public.
 */

const ASSETS_CDN = (process.env.NEXT_PUBLIC_ASSETS_CDN_URL || "").replace(
  /\/$/,
  "",
);

/** Resolve a static asset path (e.g. `/logo/Logo-en.png`) to CDN or local public URL. */
export function cdnAssetUrl(path: string): string {
  const normalized = path.startsWith("/") ? path : `/${path}`;
  if (ASSETS_CDN) {
    const key = normalized.replace(/^\//, "");
    return `${ASSETS_CDN}/assets/${key}`;
  }
  return normalized;
}

/** True when the URL is already absolute (R2 CDN, external, etc.). */
export function isAbsoluteMediaUrl(url: string | null | undefined): boolean {
  if (!url) return false;
  return /^https?:\/\//i.test(url);
}

const UUID_RE =
  /^[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;

/** Normalize legacy bare file IDs and signed placeholders for display/upload hooks. */
export function normalizeMediaSrc(src: string | null | undefined): string | null {
  if (!src) return null;
  const trimmed = src.trim();
  if (!trimmed) return null;
  if (UUID_RE.test(trimmed)) return `signed://${trimmed}`;
  const legacyLogo = trimmed.match(/\/public\/tenant-logos\/([0-9a-f-]{36})/i);
  if (legacyLogo) {
    const cdn = (process.env.NEXT_PUBLIC_ASSETS_CDN_URL || "").replace(/\/$/, "");
    if (cdn) return `${cdn}/images/${legacyLogo[1]}/medium.webp`;
  }
  return trimmed;
}

export function isBlobMediaUrl(url: string | null | undefined): boolean {
  return Boolean(url?.startsWith("blob:"));
}

/** Bust immutable CDN/browser cache after re-uploads to the same object key. */
export function withCacheBust(
  url: string | null | undefined,
  version?: string | number,
): string | null {
  if (!url) return null;
  const trimmed = url.trim();
  if (!trimmed || isBlobMediaUrl(trimmed) || trimmed.startsWith("signed://")) {
    return trimmed;
  }
  if (!isAbsoluteMediaUrl(trimmed)) return trimmed;
  const base = trimmed.split("?")[0];
  const v = version ?? Date.now();
  return `${base}?v=${encodeURIComponent(String(v))}`;
}

/** Resolve profile/tenant image URL from an upload API response. */
export function uploadResultDisplayUrl(result: {
  file_url: string;
  variant_keys?: Record<string, string> | null;
  version_count?: number;
}): string {
  const cdn = (process.env.NEXT_PUBLIC_ASSETS_CDN_URL || "").replace(/\/$/, "");
  const medium = result.variant_keys?.medium;
  const base =
    cdn && medium ? `${cdn}/${medium.replace(/^\//, "")}` : result.file_url;
  return withCacheBust(base, result.version_count) ?? base;
}
