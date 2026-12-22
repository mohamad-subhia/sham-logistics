"use client";

import { useEffect, useState } from "react";

import { FileUploadDropzone } from "@/components/files/FileUploadDropzone";
import { CdnImage } from "@/components/files/CdnImage";
import { uploadResultDisplayUrl, withCacheBust } from "@/lib/cdn";
import { filesApi } from "@/lib/api/filesApi";
import { apiErrorFromUnknown } from "@/lib/utils";

const ACCEPT = "image/png,image/jpeg,image/webp,image/gif";

type Props = {
  avatarUrl: string | null | undefined;
  disabled?: boolean;
  onUpdated: (avatarUrl: string) => void | Promise<void>;
  labels: {
    title: string;
    dropHint: string;
    browse: string;
    uploading: string;
    previewAlt: string;
    uploadFailed: string;
    fileTypes: string;
  };
};

export function ProfileAvatarField({
  avatarUrl,
  disabled,
  onUpdated,
  labels,
}: Props) {
  const [error, setError] = useState<string | null>(null);
  const [displayUrl, setDisplayUrl] = useState<string | null>(
    avatarUrl ? withCacheBust(avatarUrl) : null,
  );

  useEffect(() => {
    setDisplayUrl(avatarUrl ? withCacheBust(avatarUrl) : null);
  }, [avatarUrl]);

  return (
    <div className="space-y-3">
      <div className="text-sm font-medium text-text-primary">{labels.title}</div>
      {displayUrl ? (
        <div className="flex items-center gap-4">
          <CdnImage
            src={displayUrl}
            alt={labels.previewAlt}
            width={64}
            height={64}
            className="h-16 w-16 rounded-full object-cover ring-2 ring-border-light"
          />
        </div>
      ) : null}
      <FileUploadDropzone
        accept={ACCEPT}
        disabled={disabled}
        previewUrl={displayUrl}
        labels={{
          dropHint: labels.dropHint,
          browse: labels.browse,
          uploading: labels.uploading,
          previewAlt: labels.previewAlt,
        }}
        onFileSelected={async (file, { setProgress }) => {
          setError(null);
          try {
            const result = await filesApi.uploadProfileImage(file, setProgress);
            const resolved = uploadResultDisplayUrl(result);
            setDisplayUrl(resolved);
            await onUpdated(resolved);
          } catch (err) {
            setError(apiErrorFromUnknown(err, labels.uploadFailed));
            throw err;
          }
        }}
      />
      <p className="text-xs text-text-muted">{labels.fileTypes}</p>
      {error ? <p className="text-xs text-danger">{error}</p> : null}
    </div>
  );
}
