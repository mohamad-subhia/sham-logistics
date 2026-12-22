"use client";

import { useState } from "react";
import { X } from "lucide-react";

import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";
import { FileUploadDropzone } from "@/components/files/FileUploadDropzone";
import { CdnImage } from "@/components/files/CdnImage";
import { uploadResultDisplayUrl } from "@/lib/cdn";
import { filesApi } from "@/lib/api/filesApi";
import { apiErrorFromUnknown } from "@/lib/utils";

type Props = {
  logoUrl: string;
  disabled?: boolean;
  onLogoUrlChange: (url: string) => void;
  onUploaded: (tenant: { logo_url?: string | null }) => void;
  labels: {
    title: string;
    upload: string;
    uploading: string;
    urlLabel: string;
    urlHint: string;
    previewAlt: string;
    remove: string;
    uploadFailed: string;
    fileTypes: string;
    dropHint: string;
    browse: string;
  };
};

const ACCEPT = "image/png,image/jpeg,image/webp,image/gif";

export function TenantLogoField({
  logoUrl,
  disabled,
  onLogoUrlChange,
  onUploaded,
  labels,
}: Props) {
  const [uploadError, setUploadError] = useState<string | null>(null);

  return (
    <div className="md:col-span-2 space-y-3">
      <div className="text-sm font-medium text-text-primary">
        {labels.title}
      </div>

      {logoUrl ? (
        <div className="flex items-center gap-4 rounded-lg border border-border-light bg-bg-secondary/50 p-3">
          <CdnImage
            src={logoUrl}
            alt={labels.previewAlt}
            width={200}
            height={56}
            className="h-14 max-w-[200px] object-contain rounded"
          />
          {!disabled && (
            <Button
              type="button"
              variant="ghost"
              size="sm"
              onClick={() => onLogoUrlChange("")}
              aria-label={labels.remove}
            >
              <X size={16} />
              {labels.remove}
            </Button>
          )}
        </div>
      ) : null}

      <FileUploadDropzone
        accept={ACCEPT}
        disabled={disabled}
        previewUrl={logoUrl || null}
        labels={{
          dropHint: labels.dropHint,
          browse: labels.browse,
          uploading: labels.uploading,
          previewAlt: labels.previewAlt,
        }}
        onFileSelected={async (file, { setProgress }) => {
          setUploadError(null);
          try {
            const result = await filesApi.uploadCompanyLogo(file, setProgress);
            const resolved = uploadResultDisplayUrl(result);
            onLogoUrlChange(resolved);
            onUploaded({ logo_url: resolved });
          } catch (err: unknown) {
            setUploadError(apiErrorFromUnknown(err, labels.uploadFailed));
            throw err;
          }
        }}
      />
      <p className="text-xs text-text-muted">{labels.fileTypes}</p>
      {uploadError ? <p className="text-xs text-danger">{uploadError}</p> : null}

      <div>
        <Input
          type="url"
          value={logoUrl}
          onChange={(e) => onLogoUrlChange(e.target.value)}
          disabled={disabled}
          placeholder={labels.urlLabel}
        />
        <p className="mt-1.5 text-xs text-text-muted">{labels.urlHint}</p>
      </div>
    </div>
  );
}
