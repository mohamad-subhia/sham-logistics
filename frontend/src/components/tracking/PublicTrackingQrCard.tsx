"use client";

import { useEffect, useState } from "react";
import { Copy, Download, QrCode } from "lucide-react";
import { Button } from "@/components/ui/Button";
import { useLanguage } from "@/context/LanguageContext";
import { buildPublicTrackingUrl } from "@/lib/trackingQr";

interface PublicTrackingQrCardProps {
  trackingNumber: string;
}

export function PublicTrackingQrCard({
  trackingNumber,
}: PublicTrackingQrCardProps) {
  const { t } = useLanguage();
  const [qrDataUrl, setQrDataUrl] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);
  const url = buildPublicTrackingUrl(trackingNumber);

  useEffect(() => {
    let cancelled = false;
    import("qrcode")
      .then((QR) =>
        QR.toDataURL(url, {
          width: 180,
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
  }, [url]);

  async function copyLink() {
    try {
      await navigator.clipboard.writeText(url);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 2000);
    } catch {
      /* ignore */
    }
  }

  function downloadQr() {
    if (!qrDataUrl) return;
    const a = document.createElement("a");
    a.href = qrDataUrl;
    a.download = `track-${trackingNumber}.png`;
    a.click();
  }

  return (
    <div className="glass rounded-xl border border-border-light p-5 space-y-3">
      <h3 className="font-semibold flex items-center gap-2 text-sm">
        <QrCode size={16} className="text-accent" />
        {t("track.shareQr")}
      </h3>
      {qrDataUrl ? (
        <div className="flex flex-col items-center gap-3">
          <div className="rounded-lg bg-white p-2">
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img
              src={qrDataUrl}
              alt=""
              width={160}
              height={160}
              className="h-40 w-40"
            />
          </div>
          <div className="flex w-full flex-col gap-2 sm:flex-row">
            <Button
              type="button"
              variant="outline"
              size="sm"
              className="flex-1"
              onClick={copyLink}
            >
              <Copy size={14} className="inline mr-2" />
              {copied ? t("detail.linkCopied") : t("track.copyLink")}
            </Button>
            <Button
              type="button"
              variant="secondary"
              size="sm"
              className="flex-1"
              onClick={downloadQr}
            >
              <Download size={14} className="inline mr-2" />
              {t("track.downloadQr")}
            </Button>
          </div>
          <p className="text-[11px] text-text-muted break-all text-center">
            {url}
          </p>
        </div>
      ) : (
        <p className="text-xs text-text-muted">{t("common.loading")}</p>
      )}
    </div>
  );
}
