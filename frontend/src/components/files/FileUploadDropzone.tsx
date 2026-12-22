"use client";

import {
  useCallback,
  useId,
  useRef,
  useState,
  type DragEvent,
  type ReactNode,
} from "react";
import { ImagePlus, Loader2, Upload } from "lucide-react";

import { Button } from "@/components/ui/Button";
import { CdnImage } from "@/components/files/CdnImage";

type Props = {
  accept: string;
  disabled?: boolean;
  maxPreviewHeight?: number;
  previewUrl?: string | null;
  onFileSelected: (
    file: File,
    helpers: { setProgress: (n: number) => void },
  ) => Promise<void>;
  labels: {
    dropHint: string;
    browse: string;
    uploading: string;
    previewAlt: string;
  };
  children?: ReactNode;
};

export function FileUploadDropzone({
  accept,
  disabled,
  maxPreviewHeight = 160,
  previewUrl,
  onFileSelected,
  labels,
  children,
}: Props) {
  const inputId = useId();
  const inputRef = useRef<HTMLInputElement>(null);
  const [dragOver, setDragOver] = useState(false);
  const [localPreview, setLocalPreview] = useState<string | null>(null);
  const [uploading, setUploading] = useState(false);
  const [progress, setProgress] = useState(0);
  const [error, setError] = useState<string | null>(null);

  const displayPreview = localPreview || previewUrl || null;

  const processFile = useCallback(
    async (file: File) => {
      setError(null);
      if (file.type.startsWith("image/")) {
        const url = URL.createObjectURL(file);
        setLocalPreview(url);
      } else {
        setLocalPreview(null);
      }
      setUploading(true);
      setProgress(0);
      try {
        await onFileSelected(file, { setProgress });
      } catch (err: unknown) {
        setLocalPreview(null);
        setError(err instanceof Error ? err.message : "Upload failed");
        throw err;
      } finally {
        setUploading(false);
        setProgress(0);
        if (inputRef.current) inputRef.current.value = "";
      }
    },
    [onFileSelected],
  );

  function onDrop(e: DragEvent) {
    e.preventDefault();
    setDragOver(false);
    if (disabled || uploading) return;
    const file = e.dataTransfer.files?.[0];
    if (file) void processFile(file).catch(() => undefined);
  }

  return (
    <div className="space-y-3">
      <div
        role="button"
        tabIndex={0}
        onKeyDown={(e) => {
          if (e.key === "Enter" || e.key === " ") inputRef.current?.click();
        }}
        onDragOver={(e) => {
          e.preventDefault();
          if (!disabled && !uploading) setDragOver(true);
        }}
        onDragLeave={() => setDragOver(false)}
        onDrop={onDrop}
        onClick={() => !disabled && !uploading && inputRef.current?.click()}
        className={[
          "flex min-h-[120px] cursor-pointer flex-col items-center justify-center gap-2 rounded-xl border-2 border-dashed p-4 text-center transition-colors",
          dragOver
            ? "border-accent bg-accent/10"
            : "border-border-light bg-bg-secondary/40 hover:border-accent/50",
          disabled || uploading ? "pointer-events-none opacity-60" : "",
        ].join(" ")}
      >
        {uploading ? (
          <Loader2 className="h-8 w-8 animate-spin text-accent" />
        ) : (
          <Upload className="h-8 w-8 text-text-muted" />
        )}
        <p className="text-sm text-text-muted">{labels.dropHint}</p>
        <Button
          type="button"
          variant="secondary"
          size="sm"
          disabled={disabled || uploading}
          onClick={(e) => {
            e.stopPropagation();
            inputRef.current?.click();
          }}
        >
          <ImagePlus size={16} />
          {uploading ? labels.uploading : labels.browse}
        </Button>
        <input
          id={inputId}
          ref={inputRef}
          type="file"
          accept={accept}
          className="hidden"
          disabled={disabled || uploading}
          onChange={(e) => {
            const file = e.target.files?.[0];
            if (file) void processFile(file).catch(() => undefined);
          }}
        />
      </div>

      {uploading && progress > 0 ? (
        <div className="h-1.5 w-full overflow-hidden rounded-full bg-bg-muted">
          <div
            className="h-full bg-accent transition-all duration-200"
            style={{ width: `${progress}%` }}
          />
        </div>
      ) : null}

      {displayPreview ? (
        <div className="overflow-hidden rounded-lg border border-border-light bg-bg-secondary/50 p-2">
          <CdnImage
            src={displayPreview}
            alt={labels.previewAlt}
            width={400}
            height={maxPreviewHeight}
            className="mx-auto max-h-40 w-auto object-contain"
          />
        </div>
      ) : null}

      {error ? <p className="text-xs text-danger">{error}</p> : null}
      {children}
    </div>
  );
}
