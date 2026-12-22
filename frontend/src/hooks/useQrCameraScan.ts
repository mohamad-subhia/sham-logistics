"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { decodeQrFromVideoFrame } from "@/lib/trackingQr";

export type QrCameraScanStatus =
  | "idle"
  | "starting"
  | "scanning"
  | "denied"
  | "unsupported"
  | "error";

interface UseQrCameraScanOptions {
  onDetect: (rawValue: string) => void;
  enabled: boolean;
}

export function useQrCameraScan({ onDetect, enabled }: UseQrCameraScanOptions) {
  const videoRef = useRef<HTMLVideoElement>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const rafRef = useRef<number | null>(null);
  const busyRef = useRef(false);
  const [status, setStatus] = useState<QrCameraScanStatus>("idle");

  const onDetectRef = useRef(onDetect);
  onDetectRef.current = onDetect;

  const stopStream = useCallback(() => {
    if (rafRef.current != null) {
      cancelAnimationFrame(rafRef.current);
      rafRef.current = null;
    }
    const stream = streamRef.current;
    if (stream) {
      for (const track of stream.getTracks()) {
        track.stop();
      }
      streamRef.current = null;
    }
    const video = videoRef.current;
    if (video) {
      video.srcObject = null;
    }
    busyRef.current = false;
    setStatus("idle");
  }, []);

  const scanFrame = useCallback(async () => {
    const video = videoRef.current;
    if (!video || !streamRef.current || busyRef.current) {
      rafRef.current = requestAnimationFrame(() => {
        void scanFrame();
      });
      return;
    }

    busyRef.current = true;
    try {
      const raw = await decodeQrFromVideoFrame(video);
      if (raw) {
        onDetectRef.current(raw);
        stopStream();
        return;
      }
    } catch {
      /* ignore frame errors */
    } finally {
      busyRef.current = false;
    }

    rafRef.current = requestAnimationFrame(() => {
      void scanFrame();
    });
  }, [stopStream]);

  useEffect(() => {
    if (!enabled) {
      stopStream();
      return;
    }

    if (
      typeof window === "undefined" ||
      !navigator.mediaDevices?.getUserMedia
    ) {
      setStatus("unsupported");
      return;
    }

    let cancelled = false;
    setStatus("starting");

    navigator.mediaDevices
      .getUserMedia({
        video: { facingMode: { ideal: "environment" } },
        audio: false,
      })
      .then((stream) => {
        if (cancelled) {
          for (const track of stream.getTracks()) track.stop();
          return;
        }
        streamRef.current = stream;
        const video = videoRef.current;
        if (video) {
          video.srcObject = stream;
          void video.play().then(() => {
            if (!cancelled) {
              setStatus("scanning");
              rafRef.current = requestAnimationFrame(() => {
                void scanFrame();
              });
            }
          });
        }
      })
      .catch((err: DOMException) => {
        if (cancelled) return;
        if (
          err.name === "NotAllowedError" ||
          err.name === "PermissionDeniedError"
        ) {
          setStatus("denied");
        } else if (err.name === "NotFoundError") {
          setStatus("unsupported");
        } else {
          setStatus("error");
        }
      });

    return () => {
      cancelled = true;
      stopStream();
    };
  }, [enabled, scanFrame, stopStream]);

  return { videoRef, status, stopStream };
}
