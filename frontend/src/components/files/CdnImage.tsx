"use client";

import Image, { type ImageProps } from "next/image";

import { useSignedFileUrl, resolveDisplayUrl } from "@/hooks/useSignedFileUrl";
import { isAbsoluteMediaUrl, isBlobMediaUrl, normalizeMediaSrc } from "@/lib/cdn";
import type { ImageVariant } from "@/lib/api/filesApi";

type CdnImageProps = Omit<ImageProps, "src"> & {
  src: string;
  /** When src is signed://{fileId}, fetch a short-lived URL. */
  fileId?: string | null;
  variant?: ImageVariant;
};

/**
 * Lazy-loaded image with CDN, signed URL, or Next/Image local paths.
 */
export function CdnImage({
  src,
  alt,
  loading = "lazy",
  fileId,
  variant = "medium",
  ...rest
}: CdnImageProps) {
  const normalizedSrc = normalizeMediaSrc(src) ?? src;

  const resolvedFileId =
    fileId ??
    (normalizedSrc.startsWith("signed://")
      ? normalizedSrc.replace("signed://", "")
      : null);

  const { url: signedUrl, loading: signing } = useSignedFileUrl({
    fileId: resolvedFileId,
    variant,
    enabled:
      !isBlobMediaUrl(normalizedSrc) &&
      (Boolean(resolvedFileId) || normalizedSrc.startsWith("signed://")),
  });

  const display = resolveDisplayUrl(normalizedSrc, signedUrl);

  if (isBlobMediaUrl(display)) {
    return (
      // eslint-disable-next-line @next/next/no-img-element
      <img
        src={display ?? undefined}
        alt={alt}
        loading={loading}
        decoding="async"
        className={rest.className}
        style={{ ...rest.style, width: "auto", height: "auto" }}
      />
    );
  }

  if (!display || signing) {
    return (
      <div
        className={rest.className}
        style={{ ...rest.style, minHeight: 48 }}
        aria-label={alt}
        role="img"
      />
    );
  }

  if (isAbsoluteMediaUrl(display)) {
    return (
      // eslint-disable-next-line @next/next/no-img-element
      <img
        src={display}
        alt={alt}
        loading={loading}
        decoding="async"
        className={rest.className}
        style={{ ...rest.style, width: "auto", height: "auto" }}
        width={typeof rest.width === "number" ? rest.width : undefined}
        height={typeof rest.height === "number" ? rest.height : undefined}
        onError={(e) => {
          const img = e.currentTarget;
          if (!img.dataset.retried) {
            img.dataset.retried = "1";
            img.src = `${display.split("?")[0]}?v=${Date.now()}`;
          }
        }}
      />
    );
  }

  return <Image src={display} alt={alt} loading={loading} {...rest} />;
}
