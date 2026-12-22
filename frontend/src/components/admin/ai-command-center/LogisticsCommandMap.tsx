"use client";

/**
 * Multi-tenant fleet map for AI command center — risk-colored routes and selection.
 */

import { useCallback, useEffect, useRef } from "react";
import mapboxgl from "mapbox-gl";
import "mapbox-gl/dist/mapbox-gl.css";
import type {
  LogisticsMapPoint,
  LogisticsRoute,
} from "@/types/aiCommandCenter";
import { riskSignalColor } from "@/lib/aiCommandCenterUi";
import { useTheme } from "@/context/ThemeContext";
import { useLanguage } from "@/context/LanguageContext";

const MAPBOX_TOKEN = process.env.NEXT_PUBLIC_MAPBOX_TOKEN?.trim() || "";
if (MAPBOX_TOKEN) mapboxgl.accessToken = MAPBOX_TOKEN;

/**
 * Cap rendered routes for Mapbox performance.
 */
const ROUTE_LIMIT = 48;
/**
 * Default map center (Syria region) when no points exist.
 */
const DEFAULT_CENTER: [number, number] = [38.5, 35.2];

interface LogisticsCommandMapProps {
  points: LogisticsMapPoint[];
  routes: LogisticsRoute[];
  selectedShipmentId: string | null;
  onSelectShipment: (id: string) => void;
  className?: string;
}

function isValidCoord(lat: unknown, lng: unknown): boolean {
  return (
    Number.isFinite(lat) && Number.isFinite(lng) && !(lat === 0 && lng === 0)
  );
}

export function LogisticsCommandMap({
  points,
  routes,
  selectedShipmentId,
  onSelectShipment,
  className = "",
}: LogisticsCommandMapProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const mapRef = useRef<mapboxgl.Map | null>(null);
  const initialFitDone = useRef(false);
  const onSelectRef = useRef(onSelectShipment);
  const { resolvedTheme } = useTheme();
  const { t } = useLanguage();
  const hasMapbox = MAPBOX_TOKEN.length > 0;
  const mapStyle =
    resolvedTheme === "dark"
      ? "mapbox://styles/mapbox/dark-v11"
      : "mapbox://styles/mapbox/light-v11";

  onSelectRef.current = onSelectShipment;

  const syncMapData = useCallback(
    (map: mapboxgl.Map) => {
      const shipments = points.filter(
        (p) => p.kind === "shipment" && isValidCoord(p.lat, p.lng),
      );
      const warehouses = points.filter(
        (p) => p.kind === "warehouse" && isValidCoord(p.lat, p.lng),
      );

      const routeFeatures = routes.slice(0, ROUTE_LIMIT).flatMap((r) => {
        if (!isValidCoord(r.origin.lat, r.origin.lng)) return [];
        if (!isValidCoord(r.destination.lat, r.destination.lng)) return [];
        const coords: [number, number][] = [[r.origin.lng, r.origin.lat]];
        if (isValidCoord(r.current.lat, r.current.lng)) {
          coords.push([r.current.lng, r.current.lat]);
        }
        coords.push([r.destination.lng, r.destination.lat]);
        return [
          {
            type: "Feature" as const,
            properties: {
              color: riskSignalColor(r.risk_score, r.delay_probability),
            },
            geometry: {
              type: "LineString" as const,
              coordinates: coords,
            },
          },
        ];
      });

      const shipmentFeatures = shipments.map((s) => {
        const sid = s.shipment_id || s.id;
        return {
          type: "Feature" as const,
          properties: {
            id: sid,
            kind: "shipment",
            color: riskSignalColor(s.risk_score, s.delay_probability),
            urgent: s.is_urgent ? 1 : 0,
            selected: selectedShipmentId === sid ? 1 : 0,
            label: s.label || sid,
          },
          geometry: {
            type: "Point" as const,
            coordinates: [s.lng, s.lat] as [number, number],
          },
        };
      });

      const warehouseFeatures = warehouses.map((w) => ({
        type: "Feature" as const,
        properties: {
          id: w.id,
          kind: "warehouse",
          label: w.label || w.id,
        },
        geometry: {
          type: "Point" as const,
          coordinates: [w.lng, w.lat] as [number, number],
        },
      }));

      const upsert = (id: string, data: GeoJSON.FeatureCollection) => {
        const src = map.getSource(id) as mapboxgl.GeoJSONSource | undefined;
        if (src) src.setData(data);
        else map.addSource(id, { type: "geojson", data });
      };

      upsert("command-routes", {
        type: "FeatureCollection",
        features: routeFeatures,
      });
      upsert("command-points", {
        type: "FeatureCollection",
        features: [...shipmentFeatures, ...warehouseFeatures],
      });

      if (!map.getLayer("command-routes-line")) {
        map.addLayer({
          id: "command-routes-line",
          type: "line",
          source: "command-routes",
          paint: {
            "line-color": ["get", "color"],
            "line-width": 2,
            "line-opacity": 0.65,
            "line-dasharray": [2, 2],
          },
        });
      }

      if (!map.getLayer("command-warehouses")) {
        map.addLayer({
          id: "command-warehouses",
          type: "circle",
          source: "command-points",
          filter: ["==", ["get", "kind"], "warehouse"],
          paint: {
            "circle-color": "#60a5fa",
            "circle-radius": 7,
            "circle-stroke-width": 2,
            "circle-stroke-color": "#ffffff",
          },
        });
      }

      if (!map.getLayer("command-shipments")) {
        map.addLayer({
          id: "command-shipments",
          type: "circle",
          source: "command-points",
          filter: ["==", ["get", "kind"], "shipment"],
          paint: {
            "circle-color": ["get", "color"],
            "circle-radius": [
              "case",
              ["==", ["get", "selected"], 1],
              11,
              ["==", ["get", "urgent"], 1],
              8,
              6,
            ],
            "circle-stroke-width": [
              "case",
              ["==", ["get", "selected"], 1],
              3,
              1.5,
            ],
            "circle-stroke-color": "#ffffff",
            "circle-opacity": 0.92,
          },
        });
      }

      const bounds = new mapboxgl.LngLatBounds();
      let hasBounds = false;
      const extend = (lng: number, lat: number) => {
        bounds.extend([lng, lat]);
        hasBounds = true;
      };

      for (const s of shipments) extend(s.lng, s.lat);
      for (const w of warehouses) extend(w.lng, w.lat);
      for (const r of routes.slice(0, ROUTE_LIMIT)) {
        if (isValidCoord(r.origin.lat, r.origin.lng))
          extend(r.origin.lng, r.origin.lat);
        if (isValidCoord(r.destination.lat, r.destination.lng)) {
          extend(r.destination.lng, r.destination.lat);
        }
        if (isValidCoord(r.current.lat, r.current.lng))
          extend(r.current.lng, r.current.lat);
      }

      if (hasBounds && !initialFitDone.current) {
        map.fitBounds(bounds, { padding: 56, maxZoom: 8, duration: 0 });
        initialFitDone.current = true;
      }

      const selected = shipments.find(
        (s) => (s.shipment_id || s.id) === selectedShipmentId,
      );
      if (selected && isValidCoord(selected.lat, selected.lng)) {
        map.easeTo({
          center: [selected.lng, selected.lat],
          zoom: Math.max(map.getZoom(), 7),
          duration: 500,
        });
      }
    },
    [points, routes, selectedShipmentId],
  );

  useEffect(() => {
    if (!containerRef.current || !hasMapbox || mapRef.current) return;

    const map = new mapboxgl.Map({
      container: containerRef.current,
      style: mapStyle,
      center: DEFAULT_CENTER,
      zoom: 5.5,
      interactive: true,
    });
    mapRef.current = map;
    map.addControl(
      new mapboxgl.NavigationControl({ showCompass: false }),
      "top-left",
    );

    const onShipmentClick = (
      e: mapboxgl.MapMouseEvent & { features?: mapboxgl.GeoJSONFeature[] },
    ) => {
      const id = e.features?.[0]?.properties?.id;
      if (id) onSelectRef.current(String(id));
    };

    const onEnter = () => {
      map.getCanvas().style.cursor = "pointer";
    };
    const onLeave = () => {
      map.getCanvas().style.cursor = "";
    };

    map.on("load", () => {
      syncMapData(map);
      map.on("click", "command-shipments", onShipmentClick);
      map.on("mouseenter", "command-shipments", onEnter);
      map.on("mouseleave", "command-shipments", onLeave);
    });

    return () => {
      map.off("click", "command-shipments", onShipmentClick);
      map.off("mouseenter", "command-shipments", onEnter);
      map.off("mouseleave", "command-shipments", onLeave);
      map.remove();
      mapRef.current = null;
      initialFitDone.current = false;
    };
  }, [hasMapbox, mapStyle, syncMapData]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !hasMapbox) return;
    if (map.isStyleLoaded()) syncMapData(map);
    else map.once("load", () => syncMapData(map));
  }, [hasMapbox, syncMapData]);

  if (!hasMapbox) {
    return (
      <div
        className={`flex min-h-[420px] items-center justify-center rounded-2xl border border-white/10 bg-bg-secondary/40 px-4 text-center text-sm text-text-muted ${className}`}
      >
        {t("track.mapUnavailable")}
      </div>
    );
  }

  return (
    <div
      className={`relative min-h-[420px] w-full overflow-hidden rounded-2xl border border-white/10 bg-bg-secondary/30 ${className}`}
    >
      <div ref={containerRef} className="absolute inset-0 h-full w-full" />
      <div className="pointer-events-none absolute bottom-10 left-3 right-3 z-10 flex flex-wrap items-center gap-2 text-[11px] sm:bottom-11">
        <LegendDot color="#34d399" label={t("adminAi.risk.low")} />
        <LegendDot color="#fbbf24" label={t("adminAi.risk.moderate")} />
        <LegendDot color="#fb923c" label={t("adminAi.risk.elevated")} />
        <LegendDot color="#f87171" label={t("adminAi.risk.high")} />
        <LegendDot color="#60a5fa" label={t("adminAi.map.warehouse")} />
        <span className="ms-auto hidden max-w-[12rem] text-end text-[10px] font-medium leading-snug text-text-secondary sm:inline dark:text-text-muted">
          {t("adminAi.map.clickHint")}
        </span>
      </div>
    </div>
  );
}

function LegendDot({ color, label }: { color: string; label: string }) {
  return (
    <span className="inline-flex items-center gap-1.5 rounded-full border border-border-light bg-bg-card/95 px-2.5 py-1 font-medium text-text-primary shadow-sm backdrop-blur-sm dark:border-white/10 dark:bg-black/55 dark:text-text-secondary">
      <span
        className="h-2 w-2 shrink-0 rounded-full"
        style={{ backgroundColor: color }}
      />
      {label}
    </span>
  );
}
