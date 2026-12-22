"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useRef, useState } from "react";
import {
  Camera,
  CameraOff,
  Download,
  QrCode,
  Search,
  Upload,
} from "lucide-react";

import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";
import { useLanguage } from "@/context/LanguageContext";
import { useQrCameraScan } from "@/hooks/useQrCameraScan";
import {
  buildPublicTrackingPath,
  buildPublicTrackingUrl,
  decodeQrFromImageFile,
  isCameraApiAvailable,
  parseTrackingFromQrContent,
} from "@/lib/trackingQr";

type Feedback =
  | { type: "success"; message: string }
  | { type: "error"; message: string }
  | null;

export function CustomerTrackPanel() {
  const { t } = useLanguage();
  const router = useRouter();
  const fileInputRef = useRef<HTMLInputElement>(null);
  const [code, setCode] = useState("");
  const [qrDataUrl, setQrDataUrl] = useState<string | null>(null);
  const [feedback, setFeedback] = useState<Feedback>(null);
  const [scanning, setScanning] = useState(false);
  const [uploading, setUploading] = useState(false);

  const applyParsedTracking = useCallback(
    (trackingNumber: string) => {
      setCode(trackingNumber);
      setFeedback({
        type: "success",
        message: t("landing.track.qrDecodedLoaded"),
      });
    },
    [t],
  );

  const rejectInvalidQr = useCallback(() => {
    setFeedback({
      type: "error",
      message: t("landing.track.invalidQr"),
    });
  }, [t]);

  const handleQrRaw = useCallback(
    (raw: string) => {
      const parsed = parseTrackingFromQrContent(raw);
      if (!parsed.ok) {
        rejectInvalidQr();
        return;
      }
      applyParsedTracking(parsed.trackingNumber);
      setScanning(false);
    },
    [applyParsedTracking, rejectInvalidQr],
  );

  const {
    videoRef,
    status: cameraStatus,
    stopStream,
  } = useQrCameraScan({
    enabled: scanning,
    onDetect: handleQrRaw,
  });

  useEffect(() => {
    if (cameraStatus === "denied") {
      setFeedback({ type: "error", message: t("landing.track.cameraDenied") });
      setScanning(false);
    } else if (cameraStatus === "unsupported" && scanning) {
      setFeedback({
        type: "error",
        message: t("landing.track.cameraUnavailable"),
      });
      setScanning(false);
    } else if (cameraStatus === "error" && scanning) {
      setFeedback({
        type: "error",
        message: t("landing.track.cameraUnavailable"),
      });
      setScanning(false);
    }
  }, [cameraStatus, scanning, t]);

  useEffect(() => {
    const trimmed = code.trim();
    if (!trimmed) {
      setQrDataUrl(null);
      return;
    }
    const url = buildPublicTrackingUrl(trimmed);
    let cancelled = false;
    import("qrcode")
      .then((QR) =>
        QR.toDataURL(url, {
          width: 200,
          margin: 2,
          color: { dark: "#0f172a", light: "#f8fafc" },
        }),
      )
      .then((dataUrl) => {
        if (!cancelled) setQrDataUrl(dataUrl);
      })
      .catch(() => {
        if (!cancelled) setQrDataUrl(null);
      });
    return () => {
      cancelled = true;
    };
  }, [code]);

  function goTrack() {
    const trimmed = code.trim();
    if (!trimmed) {
      setFeedback({
        type: "error",
        message: t("landing.track.emptyInput"),
      });
      return;
    }
    setFeedback(null);
    router.push(buildPublicTrackingPath(trimmed));
  }

  function downloadQr() {
    if (!qrDataUrl || !code.trim()) return;
    const a = document.createElement("a");
    a.href = qrDataUrl;
    a.download = `track-${code.trim()}.png`;
    a.click();
  }

  function startScanning() {
    setFeedback(null);
    if (!isCameraApiAvailable()) {
      setFeedback({
        type: "error",
        message: t("landing.track.cameraUnavailable"),
      });
      return;
    }
    setScanning(true);
  }

  function stopScanning() {
    stopStream();
    setScanning(false);
  }

  async function onUploadFile(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (!file) return;

    setUploading(true);
    setFeedback(null);
    try {
      const raw = await decodeQrFromImageFile(file);
      if (!raw) {
        rejectInvalidQr();
        return;
      }
      handleQrRaw(raw);
    } catch {
      rejectInvalidQr();
    } finally {
      setUploading(false);
    }
  }

  return (
    <div className="grid grid-cols-1 items-start gap-8 lg:grid-cols-2">
      <div className="space-y-4 text-start">
        <div className="flex flex-col gap-3 sm:flex-row">
          <Input
            value={code}
            onChange={(e) => {
              setCode(e.target.value);
              if (feedback?.type === "error") setFeedback(null);
            }}
            placeholder={t("landing.track.placeholder")}
            className="flex-1"
            dir="auto"
            onKeyDown={(e) => e.key === "Enter" && goTrack()}
            aria-invalid={feedback?.type === "error"}
          />
          <Button
            type="button"
            variant="primary"
            onClick={goTrack}
            className="sm:w-auto"
          >
            <Search size={16} className="inline mr-2" />
            {t("landing.track.button")}
          </Button>
        </div>

        <div className="flex flex-col gap-2 sm:flex-row sm:flex-wrap">
          <input
            ref={fileInputRef}
            type="file"
            accept="image/*"
            className="sr-only"
            aria-hidden
            onChange={(e) => void onUploadFile(e)}
          />
          <Button
            type="button"
            variant="outline"
            size="sm"
            className="w-full sm:w-auto"
            disabled={uploading || scanning}
            onClick={() => fileInputRef.current?.click()}
          >
            <Upload size={15} className="inline mr-2" />
            {uploading ? t("common.loading") : t("landing.track.uploadQr")}
          </Button>
          {scanning ? (
            <Button
              type="button"
              variant="secondary"
              size="sm"
              className="w-full sm:w-auto"
              onClick={stopScanning}
            >
              <CameraOff size={15} className="inline mr-2" />
              {t("landing.track.stopScanning")}
            </Button>
          ) : (
            <Button
              type="button"
              variant="outline"
              size="sm"
              className="w-full sm:w-auto"
              disabled={uploading}
              onClick={startScanning}
            >
              <Camera size={15} className="inline mr-2" />
              {t("landing.track.scanQr")}
            </Button>
          )}
        </div>

        <p className="text-xs text-text-muted">
          {t("landing.track.scanToTrack")}
        </p>

        {feedback ? (
          <p
            role="status"
            className={[
              "rounded-lg border px-3 py-2 text-sm",
              feedback.type === "success"
                ? "border-status-success/30 bg-status-success/10 text-status-success"
                : "border-status-danger/30 bg-status-danger/10 text-status-danger",
            ].join(" ")}
          >
            {feedback.message}
          </p>
        ) : null}

        {scanning ? (
          <div className="overflow-hidden rounded-xl border border-border-light bg-bg-secondary/40">
            <video
              ref={videoRef}
              className="aspect-video w-full max-h-56 object-cover bg-black"
              playsInline
              muted
              aria-label={t("landing.track.scanQr")}
            />
            <p className="px-3 py-2 text-xs text-text-muted">
              {t("landing.track.uploadQrHint")}
            </p>
          </div>
        ) : null}

        <p className="text-sm leading-relaxed text-text-secondary rounded-lg border border-border-light p-3 bg-bg-card/50">
          {t("landing.track.registerHint")}{" "}
          <Link
            href="/register/customer"
            className="font-medium text-accent hover:underline"
          >
            {t("landing.track.registerLink")}
          </Link>
          {" — "}
          {t("landing.track.registerFree")}
        </p>
        <p className="text-xs text-text-muted">
          {t("landing.track.manualFallback")}
        </p>
      </div>

      <div className="rounded-xl border border-border-light bg-bg-card/60 p-4">
        <div className="flex items-center gap-2 text-sm font-semibold text-text-primary">
          <QrCode size={18} className="shrink-0 text-accent" />
          {t("landing.track.qrTitle")}
        </div>
        {qrDataUrl ? (
          <div className="mt-3 space-y-3">
            <p className="text-xs text-text-secondary">
              {t("landing.track.qrHint")}
            </p>
            <div className="flex flex-col items-center gap-4 sm:flex-row sm:items-start">
              <div className="rounded-lg bg-white p-3">
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img
                  src={qrDataUrl}
                  alt=""
                  width={200}
                  height={200}
                  className="h-48 w-48"
                />
              </div>
              <div className="flex flex-col gap-2">
                <Button
                  type="button"
                  variant="secondary"
                  size="sm"
                  onClick={downloadQr}
                >
                  <Download size={14} className="inline mr-2" />
                  {t("landing.track.downloadQr")}
                </Button>
                <p className="max-w-xs text-xs text-text-muted">
                  {t("landing.track.scanHint")}
                </p>
              </div>
            </div>
          </div>
        ) : (
          <p className="mt-2 text-xs leading-relaxed text-text-muted">
            {t("landing.track.qrEmpty")}
          </p>
        )}
      </div>
    </div>
  );
}
