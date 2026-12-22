"use client";

import { useEffect, useRef, useState } from "react";
import mapboxgl from "mapbox-gl";
import "mapbox-gl/dist/mapbox-gl.css";
import { Loader2 } from "lucide-react";
import { useLanguage } from "@/context/LanguageContext";
import { useWebSocket } from "@/hooks/useWebSocket";
import { dispatchOpsApi, type ActiveDriver } from "@/lib/api/dispatchOpsApi";

mapboxgl.accessToken = process.env.NEXT_PUBLIC_MAPBOX_TOKEN || "";

export function ActiveDriversMap() {
  const { t } = useLanguage();
  const mapContainer = useRef<HTMLDivElement>(null);
  const mapRef = useRef<mapboxgl.Map | null>(null);
  const markersRef = useRef<mapboxgl.Marker[]>([]);
  const [drivers, setDrivers] = useState<ActiveDriver[]>([]);
  const [loading, setLoading] = useState(true);
  const { subscribe, unsubscribe, isConnected } = useWebSocket(true);
  const refreshDebounceRef = useRef<number | null>(null);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const data = await dispatchOpsApi.getActiveDrivers();
        if (!cancelled) setDrivers(data.drivers);
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    if (!isConnected) return;
    const refresh = async () => {
      if (refreshDebounceRef.current) {
        window.clearTimeout(refreshDebounceRef.current);
      }
      refreshDebounceRef.current = window.setTimeout(async () => {
        const data = await dispatchOpsApi.getActiveDrivers();
        setDrivers(data.drivers);
      }, 400);
    };
    const subId = subscribe("driver_availability_update", refresh);
    return () => {
      if (subId) unsubscribe("driver_availability_update", subId);
      if (refreshDebounceRef.current) {
        window.clearTimeout(refreshDebounceRef.current);
        refreshDebounceRef.current = null;
      }
    };
  }, [isConnected, subscribe, unsubscribe]);

  useEffect(() => {
    if (!mapContainer.current || !mapboxgl.accessToken) return;

    if (!mapRef.current) {
      mapRef.current = new mapboxgl.Map({
        container: mapContainer.current,
        style: "mapbox://styles/mapbox/dark-v11",
        center: [36.2765, 33.5138],
        zoom: 10,
      });
    }

    markersRef.current.forEach((m) => m.remove());
    markersRef.current = [];

    const withLocation = drivers.filter((d) => d.location);
    withLocation.forEach((driver) => {
      if (!driver.location) return;
      const marker = new mapboxgl.Marker({
        color: driver.is_available ? "#22c55e" : "#f97316",
      })
        .setLngLat([driver.location.lng, driver.location.lat])
        .setPopup(
          new mapboxgl.Popup({ offset: 25 }).setHTML(
            `<strong>${driver.full_name}</strong><br/>${driver.active_shipments} ${t("dispatchOps.activeShipments")}`,
          ),
        )
        .addTo(mapRef.current!);
      markersRef.current.push(marker);
    });

    if (withLocation.length > 0) {
      const bounds = new mapboxgl.LngLatBounds();
      withLocation.forEach((d) => {
        if (d.location) bounds.extend([d.location.lng, d.location.lat]);
      });
      mapRef.current.fitBounds(bounds, { padding: 40, maxZoom: 12 });
    }

    return () => {
      markersRef.current.forEach((m) => m.remove());
    };
  }, [drivers, t]);

  if (!mapboxgl.accessToken) {
    return (
      <p className="py-8 text-center text-sm text-text-muted">
        {t("dispatchOps.mapUnavailable")}
      </p>
    );
  }

  if (loading) {
    return (
      <div className="flex h-64 items-center justify-center gap-2 text-text-muted">
        <Loader2 size={18} className="animate-spin" />
        {t("common.loading")}
      </div>
    );
  }

  return (
    <div className="space-y-3">
      <p className="text-sm text-text-muted">
        {t("dispatchOps.activeDrivers")}: {drivers.length}
      </p>
      <div
        ref={mapContainer}
        className="h-72 w-full overflow-hidden rounded-xl border border-border-light"
      />
    </div>
  );
}
