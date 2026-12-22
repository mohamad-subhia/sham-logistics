/**
 * Safe parsing of Sham Logistics tracking QR payloads (client-side only).
 */

const UUID_RE =
  /^[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;

/** Known system prefixes (SHIP from API, SHAM from demo/brand). */
const RAW_TRACKING_RE = /^(?:SHIP|SHAM)-[\w-]+$/i;

const UNSAFE_SCHEME_RE = /^(javascript|data|vbscript):/i;

export type TrackingQrParseResult =
  | { ok: true; trackingNumber: string }
  | { ok: false; reason: "empty" | "unsafe" | "external" | "invalid" | "uuid" };

function configuredOrigins(): string[] {
  const origins: string[] = [];
  if (typeof window !== "undefined") {
    origins.push(window.location.origin);
  }
  const configured = process.env.NEXT_PUBLIC_FRONTEND_URL?.trim();
  if (configured) {
    try {
      origins.push(new URL(configured).origin);
    } catch {
      /* ignore malformed env */
    }
  }
  return Array.from(new Set(origins));
}

export function isLikelyUuid(value: string): boolean {
  return UUID_RE.test(value.trim());
}

export function isValidRawTrackingNumber(value: string): boolean {
  const t = value.trim();
  if (!t || isLikelyUuid(t)) return false;
  return RAW_TRACKING_RE.test(t);
}

function normalizeTrackingSegment(segment: string): string | null {
  let decoded = segment;
  try {
    decoded = decodeURIComponent(segment);
  } catch {
    decoded = segment;
  }
  const t = decoded.trim();
  if (!t || isLikelyUuid(t)) return null;
  if (!RAW_TRACKING_RE.test(t)) return null;
  return t;
}

function trackingFromPath(pathname: string): string | null {
  const match = pathname.match(/^\/tracking\/([^/?#]+)$/);
  if (!match) return null;
  return normalizeTrackingSegment(match[1]);
}

/**
 * Extract a safe tracking number from decoded QR text.
 * Rejects external URLs, unsafe schemes, UUID-only links, and unrelated text.
 */
export function parseTrackingFromQrContent(raw: string): TrackingQrParseResult {
  const trimmed = raw.trim();
  if (!trimmed) return { ok: false, reason: "empty" };

  if (UNSAFE_SCHEME_RE.test(trimmed)) {
    return { ok: false, reason: "unsafe" };
  }

  if (isValidRawTrackingNumber(trimmed)) {
    return { ok: true, trackingNumber: trimmed.trim() };
  }

  if (trimmed.startsWith("/")) {
    const tn = trackingFromPath(trimmed.split("?")[0].split("#")[0]);
    if (tn) return { ok: true, trackingNumber: tn };
    return { ok: false, reason: "invalid" };
  }

  try {
    const url = new URL(trimmed);
    if (UNSAFE_SCHEME_RE.test(url.protocol)) {
      return { ok: false, reason: "unsafe" };
    }
    const allowed = configuredOrigins();
    if (!allowed.includes(url.origin)) {
      return { ok: false, reason: "external" };
    }
    const tn = trackingFromPath(url.pathname);
    if (tn) return { ok: true, trackingNumber: tn };
    return { ok: false, reason: "invalid" };
  } catch {
    /* not a URL — only raw SHIP/SHAM numbers accepted */
  }

  if (isLikelyUuid(trimmed)) return { ok: false, reason: "uuid" };
  return { ok: false, reason: "invalid" };
}

export function buildPublicTrackingPath(trackingNumber: string): string {
  return `/tracking/${encodeURIComponent(trackingNumber.trim())}`;
}

export function buildPublicTrackingUrl(trackingNumber: string): string {
  const path = buildPublicTrackingPath(trackingNumber);
  if (typeof window !== "undefined") {
    return `${window.location.origin}${path}`;
  }
  const base = process.env.NEXT_PUBLIC_FRONTEND_URL?.replace(/\/$/, "") || "";
  return base ? `${base}${path}` : path;
}

async function decodeWithBarcodeDetector(
  source: ImageBitmapSource,
): Promise<string | null> {
  if (typeof window === "undefined" || !("BarcodeDetector" in window)) {
    return null;
  }
  try {
    const Detector = (
      window as Window & {
        BarcodeDetector?: new (opts?: { formats?: string[] }) => {
          detect: (src: ImageBitmapSource) => Promise<{ rawValue?: string }[]>;
        };
      }
    ).BarcodeDetector;
    if (!Detector) return null;
    const detector = new Detector({ formats: ["qr_code"] });
    const codes = await detector.detect(source);
    const value = codes?.[0]?.rawValue?.trim();
    return value || null;
  } catch {
    return null;
  }
}

async function decodeWithJsQr(image: HTMLImageElement): Promise<string | null> {
  const canvas = document.createElement("canvas");
  canvas.width = image.naturalWidth;
  canvas.height = image.naturalHeight;
  const ctx = canvas.getContext("2d");
  if (!ctx || canvas.width === 0 || canvas.height === 0) return null;
  ctx.drawImage(image, 0, 0);
  const imageData = ctx.getImageData(0, 0, canvas.width, canvas.height);
  const { default: jsQR } = await import("jsqr");
  const result = jsQR(imageData.data, imageData.width, imageData.height);
  return result?.data?.trim() || null;
}

export async function decodeQrFromImageFile(
  file: File,
): Promise<string | null> {
  if (!file.type.startsWith("image/")) return null;

  const objectUrl = URL.createObjectURL(file);
  try {
    const img = await new Promise<HTMLImageElement>((resolve, reject) => {
      const el = new Image();
      el.onload = () => resolve(el);
      el.onerror = () => reject(new Error("image_load_failed"));
      el.src = objectUrl;
    });

    const fromNative = await decodeWithBarcodeDetector(img);
    if (fromNative) return fromNative;
    return decodeWithJsQr(img);
  } catch {
    return null;
  } finally {
    URL.revokeObjectURL(objectUrl);
  }
}

export async function decodeQrFromVideoFrame(
  video: HTMLVideoElement,
): Promise<string | null> {
  if (video.videoWidth === 0 || video.videoHeight === 0) return null;

  const fromNative = await decodeWithBarcodeDetector(video);
  if (fromNative) return fromNative;

  const canvas = document.createElement("canvas");
  canvas.width = video.videoWidth;
  canvas.height = video.videoHeight;
  const ctx = canvas.getContext("2d");
  if (!ctx) return null;
  ctx.drawImage(video, 0, 0);
  const imageData = ctx.getImageData(0, 0, canvas.width, canvas.height);
  const { default: jsQR } = await import("jsqr");
  const result = jsQR(imageData.data, imageData.width, imageData.height);
  return result?.data?.trim() || null;
}

export function isCameraApiAvailable(): boolean {
  return (
    typeof window !== "undefined" &&
    Boolean(navigator.mediaDevices?.getUserMedia)
  );
}
