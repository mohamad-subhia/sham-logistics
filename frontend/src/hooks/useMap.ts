"use client";

import { useEffect, useRef, useCallback } from "react";
import mapboxgl, {
  Map as MapboxMap,
  Marker,
  Popup,
  GeoJSONSource,
  LineLayer,
  SymbolLayer,
} from "mapbox-gl";

mapboxgl.accessToken = process.env.NEXT_PUBLIC_MAPBOX_TOKEN || "";

export interface MapMarker {
  id: string;
  lat: number;
  lng: number;
  title?: string;
  description?: string;
  color?: string;
}

export interface MapRoute {
  id: string;
  coordinates: [number, number][];
  color?: string;
  width?: number;
}

export function useMap(container: React.RefObject<HTMLDivElement>) {
  const mapRef = useRef<MapboxMap | null>(null);
  const markersRef = useRef<Map<string, Marker>>(new Map());
  const routesRef = useRef<Set<string>>(new Set());

  // Initialize map
  useEffect(() => {
    if (!container.current) return;

    const map = new mapboxgl.Map({
      container: container.current,
      style: "mapbox://styles/mapbox/dark-v11",
      center: [0, 20],
      zoom: 2,
      pitch: 0,
      bearing: 0,
    });

    map.on("load", () => {
      // Add event layer for better interaction
      if (!map.getLayer("data")) {
        map.addSource("data", {
          type: "geojson",
          data: {
            type: "FeatureCollection",
            features: [],
          },
        });
      }
    });

    mapRef.current = map;

    return () => {
      map.remove();
    };
  }, [container]);

  const addMarker = useCallback((marker: MapMarker) => {
    if (!mapRef.current) return;

    const el = document.createElement("div");
    el.className = "marker";
    el.style.width = "32px";
    el.style.height = "32px";
    el.style.backgroundImage = `url('data:image/svg+xml;charset=utf-8,<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="%23${marker.color || "C8A951"}"><path d="M12 0C7.03 0 3 4.03 3 9c0 5.25 9 15 9 15s9-9.75 9-15c0-4.97-4.03-9-9-9zm0 12c-1.66 0-3-1.34-3-3s1.34-3 3-3 3 1.34 3 3-1.34 3-3 3z"/></svg>')`;
    el.style.backgroundSize = "100%";
    el.style.cursor = "pointer";

    const mapMarker = new mapboxgl.Marker(el)
      .setLngLat([marker.lng, marker.lat])
      .addTo(mapRef.current);

    if (marker.title || marker.description) {
      const popup = new mapboxgl.Popup({ offset: 25 }).setHTML(
        `<div style="color: #F0F0F0"><strong>${marker.title || "Marker"}</strong><p>${
          marker.description || ""
        }</p></div>`,
      );
      mapMarker.setPopup(popup);
    }

    markersRef.current.set(marker.id, mapMarker);
  }, []);

  const removeMarker = useCallback((id: string) => {
    const marker = markersRef.current.get(id);
    if (marker) {
      marker.remove();
      markersRef.current.delete(id);
    }
  }, []);

  const updateMarker = useCallback((id: string, lat: number, lng: number) => {
    const marker = markersRef.current.get(id);
    if (marker) {
      marker.setLngLat([lng, lat]);
    }
  }, []);

  const addRoute = useCallback((route: MapRoute) => {
    if (!mapRef.current) return;

    const sourceId = `route-${route.id}`;
    const layerId = `route-line-${route.id}`;

    // Remove if already exists
    if (routesRef.current.has(route.id)) {
      if (mapRef.current.getLayer(layerId)) {
        mapRef.current.removeLayer(layerId);
      }
      if (mapRef.current.getSource(sourceId)) {
        mapRef.current.removeSource(sourceId);
      }
    }

    // Add source
    mapRef.current.addSource(sourceId, {
      type: "geojson",
      data: {
        type: "Feature",
        geometry: {
          type: "LineString",
          coordinates: route.coordinates,
        },
        properties: {},
      },
    });

    // Add layer
    mapRef.current.addLayer({
      id: layerId,
      type: "line",
      source: sourceId,
      paint: {
        "line-color": `#${route.color || "C8A951"}`,
        "line-width": route.width || 2,
        "line-opacity": 0.7,
      },
    });

    routesRef.current.add(route.id);
  }, []);

  const fitBounds = useCallback((coordinates: [number, number][]) => {
    if (!mapRef.current || coordinates.length === 0) return;

    const bounds: [number, number][] = [];

    coordinates.forEach((coord) => {
      bounds.push(coord);
    });

    if (bounds.length === 0) return;

    const bbox = bounds.reduce(
      (acc, coord) => {
        return [
          Math.min(acc[0], coord[0]),
          Math.min(acc[1], coord[1]),
          Math.max(acc[2], coord[0]),
          Math.max(acc[3], coord[1]),
        ];
      },
      [Infinity, Infinity, -Infinity, -Infinity],
    );

    mapRef.current.fitBounds(
      [
        [bbox[0], bbox[1]],
        [bbox[2], bbox[3]],
      ],
      { padding: 100, maxZoom: 15 },
    );
  }, []);

  const getMap = useCallback(() => mapRef.current, []);

  return {
    map: getMap,
    addMarker,
    removeMarker,
    updateMarker,
    addRoute,
    fitBounds,
  };
}
