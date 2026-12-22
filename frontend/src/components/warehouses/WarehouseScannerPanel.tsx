"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { Camera, CheckCircle2, Loader2, ScanLine, Search } from "lucide-react";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";
import { FormAlert } from "@/components/ui/FormAlert";
import { Badge } from "@/components/ui/Badge";
import { useLanguage } from "@/context/LanguageContext";
import { warehouseOpsApi, type ScanResult } from "@/lib/api/warehouseOpsApi";
import { warehouseApi } from "@/lib/api/warehouseApi";
import {
  decodeQrFromImageFile,
  decodeQrFromVideoFrame,
  isCameraApiAvailable,
  parseTrackingFromQrContent,
} from "@/lib/trackingQr";
import { apiErrorFromUnknown } from "@/lib/utils";

interface WarehouseScannerPanelProps {
  defaultWarehouseId?: string;
}

export function WarehouseScannerPanel({
  defaultWarehouseId,
}: WarehouseScannerPanelProps) {
  const { t } = useLanguage();
  const [warehouses, setWarehouses] = useState<{ id: string; name: string }[]>(
    [],
  );
  const [warehouseId, setWarehouseId] = useState(defaultWarehouseId ?? "");
  const [tracking, setTracking] = useState("");
  const [result, setResult] = useState<ScanResult | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [cameraOn, setCameraOn] = useState(false);
  const videoRef = useRef<HTMLVideoElement>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const scanLoopRef = useRef<number | null>(null);

  useEffect(() => {
    void warehouseApi
      .listWarehouses({ active_only: true, limit: 100 })
      .then((res) => {
        setWarehouses(res.items.map((w) => ({ id: w.id, name: w.name })));
        if (!warehouseId && res.items[0]) setWarehouseId(res.items[0].id);
      });
  }, [warehouseId]);

  const stopCamera = useCallback(() => {
    if (scanLoopRef.current) cancelAnimationFrame(scanLoopRef.current);
    scanLoopRef.current = null;
    streamRef.current?.getTracks().forEach((t) => t.stop());
    streamRef.current = null;
    setCameraOn(false);
  }, []);

  useEffect(() => () => stopCamera(), [stopCamera]);

  async function handleLookup(verify = false) {
    if (!tracking.trim()) return;
    setLoading(true);
    setError(null);
    setResult(null);
    try {
      const data =
        verify && warehouseId
          ? await warehouseOpsApi.scanVerify(warehouseId, tracking.trim())
          : await warehouseOpsApi.scanLookup(
              tracking.trim(),
              warehouseId || undefined,
            );
      setResult(data);
    } catch (err) {
      setError(apiErrorFromUnknown(err, t("warehouseOps.scanFailed")));
    } finally {
      setLoading(false);
    }
  }

  async function startCamera() {
    if (!isCameraApiAvailable()) {
      setError(t("warehouseOps.cameraUnavailable"));
      return;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: "environment" },
      });
      streamRef.current = stream;
      if (videoRef.current) {
        videoRef.current.srcObject = stream;
        await videoRef.current.play();
      }
      setCameraOn(true);

      const tick = async () => {
        if (!videoRef.current) return;
        const raw = await decodeQrFromVideoFrame(videoRef.current);
        if (raw) {
          const parsed = parseTrackingFromQrContent(raw);
          if (parsed.ok) {
            setTracking(parsed.trackingNumber);
            stopCamera();
            await handleLookup(true);
            return;
          }
        }
        scanLoopRef.current = requestAnimationFrame(tick);
      };
      scanLoopRef.current = requestAnimationFrame(tick);
    } catch {
      setError(t("warehouseOps.cameraDenied"));
    }
  }

  async function onFileUpload(file: File) {
    const raw = await decodeQrFromImageFile(file);
    if (!raw) {
      setError(t("warehouseOps.qrDecodeFailed"));
      return;
    }
    const parsed = parseTrackingFromQrContent(raw);
    if (!parsed.ok) {
      setError(t("warehouseOps.qrInvalid"));
      return;
    }
    setTracking(parsed.trackingNumber);
    await handleLookup(true);
  }

  return (
    <div className="space-y-4">
      {error ? <FormAlert tone="danger">{error}</FormAlert> : null}

      <div className="grid gap-3 sm:grid-cols-2">
        <div>
          <label className="mb-1 block text-sm font-medium">
            {t("warehouseOps.selectWarehouse")}
          </label>
          <select
            className="w-full rounded-lg border border-border-light bg-bg-card px-3 py-2 text-sm"
            value={warehouseId}
            onChange={(e) => setWarehouseId(e.target.value)}
          >
            {warehouses.map((w) => (
              <option key={w.id} value={w.id}>
                {w.name}
              </option>
            ))}
          </select>
        </div>
        <div>
          <Input
            value={tracking}
            onChange={(e) => setTracking(e.target.value)}
            placeholder={t("warehouseOps.trackingNumber")}
          />
        </div>
      </div>

      <div className="flex flex-wrap gap-2">
        <Button
          size="sm"
          onClick={() => handleLookup(false)}
          disabled={loading}
        >
          {loading ? (
            <Loader2 size={14} className="animate-spin" />
          ) : (
            <Search size={14} />
          )}
          {t("warehouseOps.lookup")}
        </Button>
        <Button
          size="sm"
          variant="outline"
          onClick={() => handleLookup(true)}
          disabled={loading || !warehouseId}
        >
          <CheckCircle2 size={14} />
          {t("warehouseOps.verify")}
        </Button>
        {isCameraApiAvailable() ? (
          <Button
            size="sm"
            variant="outline"
            onClick={cameraOn ? stopCamera : startCamera}
          >
            <Camera size={14} />
            {cameraOn
              ? t("warehouseOps.stopCamera")
              : t("warehouseOps.scanCamera")}
          </Button>
        ) : null}
        <label className="inline-flex cursor-pointer items-center gap-2 rounded-lg border border-border-light px-3 py-2 text-sm hover:bg-bg-card">
          <ScanLine size={14} />
          {t("warehouseOps.uploadQr")}
          <input
            type="file"
            accept="image/*"
            className="hidden"
            onChange={(e) => {
              const f = e.target.files?.[0];
              if (f) void onFileUpload(f);
            }}
          />
        </label>
      </div>

      {cameraOn ? (
        <div className="overflow-hidden rounded-xl border border-border-light bg-black/90">
          <video
            ref={videoRef}
            className="mx-auto max-h-64 w-full object-contain"
            muted
            playsInline
          />
        </div>
      ) : null}

      {result ? (
        <div className="rounded-xl border border-border-light bg-bg-card p-4">
          <div className="flex flex-wrap items-center gap-2">
            <span className="font-mono text-sm font-semibold">
              {result.tracking_number}
            </span>
            <Badge>{result.status}</Badge>
            {result.is_urgent ? (
              <Badge variant="warning">{t("warehouseOps.urgent")}</Badge>
            ) : null}
            {result.verified ? (
              <Badge variant="success">{t("warehouseOps.verified")}</Badge>
            ) : null}
          </div>
          <p className="mt-2 text-sm text-text-secondary">
            {result.description}
          </p>
          {result.warehouse_name ? (
            <p className="mt-1 text-xs text-text-muted">
              {result.warehouse_name}
            </p>
          ) : null}
        </div>
      ) : null}
    </div>
  );
}
