"use client";

import Image, { type ImageProps } from "next/image";
import { useState } from "react";
import { cdnAssetUrl, isAbsoluteMediaUrl } from "@/lib/cdn";

type CdnAssetImageProps = Omit<ImageProps, "src"> & {
  /** Public asset path, e.g. `/images/customer_en.png`. */
  path: string;
};

function normalizePublicPath(path: string): string {
  return path.startsWith("/") ? path : `/${path}`;
}

/**
 * Static marketing assets from R2/CDN or local /public.
 * Uses a native `<img>` for absolute CDN URLs because Next/Image `fill`
 * can fail silently on external R2 hosts while `<video>` works fine.
 * Falls back to `/public` when the CDN object is missing (404).
 */
export function CdnAssetImage({
  path,
  alt,
  fill,
  className,
  sizes,
  priority,
  style,
  ...rest
}: CdnAssetImageProps) {
  const publicPath = normalizePublicPath(path);
  const [src, setSrc] = useState(() => cdnAssetUrl(publicPath));

  const handleError = () => {
    if (src !== publicPath) {
      setSrc(publicPath);
    }
  };

  const loading = priority ? "eager" : "lazy";

  if (fill) {
    return (
      // eslint-disable-next-line @next/next/no-img-element
      <img
        src={src}
        alt={alt}
        loading={loading}
        decoding="async"
        sizes={sizes}
        className={className}
        style={style}
        onError={handleError}
        {...(rest as React.ImgHTMLAttributes<HTMLImageElement>)}
      />
    );
  }

  if (isAbsoluteMediaUrl(src)) {
    const width = typeof rest.width === "number" ? rest.width : undefined;
    const height = typeof rest.height === "number" ? rest.height : undefined;
    return (
      // eslint-disable-next-line @next/next/no-img-element
      <img
        src={src}
        alt={alt}
        loading={loading}
        decoding="async"
        width={width}
        height={height}
        className={className}
        style={style}
        onError={handleError}
        {...(rest as React.ImgHTMLAttributes<HTMLImageElement>)}
      />
    );
  }

  return (
    <Image
      src={src}
      alt={alt}
      fill={fill}
      className={className}
      sizes={sizes}
      priority={priority}
      style={style}
      onError={handleError}
      {...rest}
    />
  );
}
