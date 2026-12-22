"use client";

/**
 * Mapbox route map for public/tenant tracking — origin, destination, progress line, marker.
 */

import { useEffect, useRef } from "react";
import mapboxgl from "mapbox-gl";
import "mapbox-gl/dist/mapbox-gl.css";
import type { Location, TrackingEvent } from "@/types/index";
import { useTheme } from "@/context/ThemeContext";
import { useLanguage } from "@/context/LanguageContext";

const MAPBOX_TOKEN = process.env.NEXT_PUBLIC_MAPBOX_TOKEN?.trim() || "";
mapboxgl.accessToken = MAPBOX_TOKEN;

interface ShipmentRouteMapProps {
  origin: Location;
  destination: Location;
  currentLocation?: Location | null;
  events?: TrackingEvent[];
  /**
 * 0–1 traveled portion (simulated or live).
 */
  routeProgress?: number;
  className?: string;
}

export function ShipmentRouteMap({
  origin,
  destination,
  currentLocation,
  events = [],
  routeProgress,
  className,
}: ShipmentRouteMapProps) {
  const container = useRef<HTMLDivElement>(null);
  const mapRef = useRef<mapboxgl.Map | null>(null);
  const markerRef = useRef<mapboxgl.Marker | null>(null);
  const { resolvedTheme } = useTheme();
  const { t } = useLanguage();
  const hasMapbox = MAPBOX_TOKEN.length > 0;
  const mapStyle =
    resolvedTheme === "dark"
      ? "mapbox://styles/mapbox/dark-v11"
      : "mapbox://styles/mapbox/light-v11";

  const hasCoords =
    origin &&
    destination &&
    Number.isFinite(origin.lat) &&
    Number.isFinite(origin.lng) &&
    Number.isFinite(destination.lat) &&
    Number.isFinite(destination.lng);

  // Initialize Mapbox once when coordinates and token are available.
  useEffect(() => {
    if (!container.current || mapRef.current || !hasCoords || !hasMapbox)
      return;

    const center: [number, number] = [
      (origin.lng + destination.lng) / 2,
      (origin.lat + destination.lat) / 2,
    ];

    const map = new mapboxgl.Map({
      container: container.current,
      style: mapStyle,
      center,
      zoom: 3,
      interactive: true,
    });
    mapRef.current = map;

    map.on("load", () => {
      const fullRoute: [number, number][] = [
        [origin.lng, origin.lat],
        [destination.lng, destination.lat],
      ];

      map.addSource("route-remaining", {
        type: "geojson",
        data: {
          type: "Feature",
          properties: {},
          geometry: { type: "LineString", coordinates: fullRoute },
        },
      });
      map.addSource("route-traveled", {
        type: "geojson",
        data: {
          type: "Feature",
          properties: {},
          geometry: { type: "LineString", coordinates: [fullRoute[0]] },
        },
      });

      map.addLayer({
        id: "route-remaining-line",
        type: "line",
        source: "route-remaining",
        paint: {
          "line-color": "#C8A951",
          "line-width": 3,
          "line-opacity": 0.45,
          "line-dasharray": [2, 2],
        },
      });
      map.addLayer({
        id: "route-traveled-line",
        type: "line",
        source: "route-traveled",
        paint: {
          "line-color": "#34d399",
          "line-width": 4,
          "line-opacity": 0.9,
        },
      });

      new mapboxgl.Marker({ color: "#0E5A42" })
        .setLngLat([origin.lng, origin.lat])
        .setPopup(
          new mapboxgl.Popup({ offset: 18 }).setHTML(
            `<strong>${t("track.origin")}</strong><br/>${origin.address || ""}`,
          ),
        )
        .addTo(map);

      new mapboxgl.Marker({ color: "#EF4444" })
        .setLngLat([destination.lng, destination.lat])
        .setPopup(
          new mapboxgl.Popup({ offset: 18 }).setHTML(
            `<strong>${t("track.destination")}</strong><br/>${destination.address || ""}`,
          ),
        )
        .addTo(map);

      const bounds = new mapboxgl.LngLatBounds()
        .extend([origin.lng, origin.lat])
        .extend([destination.lng, destination.lat]);
      map.fitBounds(bounds, { padding: 80, maxZoom: 7 });
    });

    return () => {
      mapRef.current?.remove();
      mapRef.current = null;
    };
  }, [
    hasCoords,
    origin?.lat,
    origin?.lng,
    origin?.address,
    destination?.lat,
    destination?.lng,
    destination?.address,
    mapStyle,
    t,
    hasMapbox,
  ]);

  // Move or create the live/simulated vehicle marker when location updates.
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;

    if (!currentLocation) {
      markerRef.current?.remove();
      markerRef.current = null;
      return;
    }

    const update = () => {
      if (markerRef.current) {
        markerRef.current.setLngLat([currentLocation.lng, currentLocation.lat]);
      } else {
        const el = document.createElement("div");
        el.className = "relative";
        el.innerHTML = `
          <div class="w-4 h-4 rounded-full bg-accent border-2 border-white shadow-lg"></div>
          <div class="absolute -inset-2 rounded-full bg-accent/30 animate-ping"></div>
        `;
        markerRef.current = new mapboxgl.Marker({ element: el })
          .setLngLat([currentLocation.lng, currentLocation.lat])
          .addTo(map);
      }
    };

    if (map.loaded()) update();
    else map.once("load", update);
  }, [currentLocation]);

  // Split route line into traveled (solid) vs remaining (dashed) segments.
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !hasCoords || routeProgress == null) return;

    const t = Math.max(0, Math.min(1, routeProgress));
    const traveled: [number, number][] = [
      [origin.lng, origin.lat],
      [
        origin.lng + (destination.lng - origin.lng) * t,
        origin.lat + (destination.lat - origin.lat) * t,
      ],
    ];
    const remaining: [number, number][] = [
      traveled[traveled.length - 1],
      [destination.lng, destination.lat],
    ];

    const apply = () => {
      const traveledSrc = map.getSource("route-traveled") as
        | mapboxgl.GeoJSONSource
        | undefined;
      const remainingSrc = map.getSource("route-remaining") as
        | mapboxgl.GeoJSONSource
        | undefined;
      if (!traveledSrc || !remainingSrc) return;
      traveledSrc.setData({
        type: "Feature",
        properties: {},
        geometry: { type: "LineString", coordinates: traveled },
      });
      remainingSrc.setData({
        type: "Feature",
        properties: {},
        geometry: { type: "LineString", coordinates: remaining },
      });
    };

    if (map.loaded()) apply();
    else map.once("load", apply);
  }, [
    hasCoords,
    routeProgress,
    origin.lat,
    origin.lng,
    destination.lat,
    destination.lng,
  ]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !hasCoords) return;

    const run = () => {
      const bounds = new mapboxgl.LngLatBounds()
        .extend([origin.lng, origin.lat])
        .extend([destination.lng, destination.lat]);
      if (
        currentLocation &&
        Number.isFinite(currentLocation.lat) &&
        Number.isFinite(currentLocation.lng)
      ) {
        bounds.extend([currentLocation.lng, currentLocation.lat]);
      }
      for (const e of events) {
        const la = e.latitude ?? e.location?.lat;
        const lo = e.longitude ?? e.location?.lng;
        if (
          la != null &&
          lo != null &&
          Number.isFinite(la) &&
          Number.isFinite(lo)
        ) {
          bounds.extend([lo, la]);
        }
      }
      map.fitBounds(bounds, { padding: 80, maxZoom: 7 });
    };

    if (map.loaded()) run();
    else map.once("load", run);
  }, [
    hasCoords,
    origin.lat,
    origin.lng,
    destination.lat,
    destination.lng,
    currentLocation,
    events,
  ]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || events.length === 0) return;

    const breadcrumbFeatures = events
      .filter(
        (e) =>
          e.latitude != null &&
          e.longitude != null &&
          Number.isFinite(e.latitude) &&
          Number.isFinite(e.longitude),
      )
      .map((e) => ({
        type: "Feature" as const,
        properties: { status: e.status },
        geometry: {
          type: "Point" as const,
          coordinates: [e.longitude as number, e.latitude as number],
        },
      }));

    const run = () => {
      if (map.getSource("breadcrumbs")) {
        (map.getSource("breadcrumbs") as mapboxgl.GeoJSONSource).setData({
          type: "FeatureCollection",
          features: breadcrumbFeatures,
        });
        return;
      }

      map.addSource("breadcrumbs", {
        type: "geojson",
        data: {
          type: "FeatureCollection",
          features: breadcrumbFeatures,
        },
      });
      map.addLayer({
        id: "breadcrumbs-layer",
        type: "circle",
        source: "breadcrumbs",
        paint: {
          "circle-radius": 4,
          "circle-color": "#3B82F6",
          "circle-opacity": 0.7,
          "circle-stroke-width": 1,
          "circle-stroke-color": "#F0F0F0",
        },
      });
    };

    if (map.loaded()) run();
    else map.once("load", run);
  }, [events]);

  if (!hasMapbox) {
    return (
      <div
        className={`${className} flex items-center justify-center bg-bg-secondary/40 text-text-muted text-sm text-center px-4`}
        style={{ width: "100%", minHeight: 400 }}
      >
        {t("track.mapUnavailable")}
      </div>
    );
  }

  if (!hasCoords) {
    return (
      <div className={className} style={{ width: "100%", minHeight: 400 }}>
        <div className="w-full h-full min-h-[400px] flex items-center justify-center bg-bg-secondary/40 text-text-muted text-sm px-4 text-center">
          {t("track.routeCoordsMissing")}
        </div>
      </div>
    );
  }

  return (
    <div
      ref={container}
      className={className}
      style={{ width: "100%", minHeight: 400 }}
    />
  );
}
