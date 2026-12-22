"use client";

import { useCallback, useEffect, useState } from "react";

import { filesApi, type ImageVariant } from "@/lib/api/filesApi";
import { isAbsoluteMediaUrl, normalizeMediaSrc } from "@/lib/cdn";

type Options = {
  fileId: string | null | undefined;
  variant?: ImageVariant;
  enabled?: boolean;
};

export function useSignedFileUrl({
  fileId,
  variant = "medium",
  enabled = true,
}: Options) {
  const [url, setUrl] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const refresh = useCallback(async () => {
    if (!fileId || !enabled) {
      setUrl(null);
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const access = await filesApi.getFileAccess(fileId, variant);
      setUrl(access.url);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to load file");
      setUrl(null);
    } finally {
      setLoading(false);
    }
  }, [fileId, variant, enabled]);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  return { url, loading, error, refresh };
}

/** Resolve display URL: absolute CDN, signed API, or passthrough. */
export function resolveDisplayUrl(
  src: string | null | undefined,
  signedUrl: string | null,
): string | null {
  const normalized = normalizeMediaSrc(src);
  if (!normalized) return null;
  if (isAbsoluteMediaUrl(normalized)) return normalized;
  if (normalized.startsWith("signed://") && signedUrl) return signedUrl;
  return signedUrl || normalized;
}
