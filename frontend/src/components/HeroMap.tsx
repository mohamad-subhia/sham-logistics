"use client";

import { useEffect, useRef } from "react";
import mapboxgl from "mapbox-gl";
import "mapbox-gl/dist/mapbox-gl.css";
import { useTheme } from "@/context/ThemeContext";

const MAPBOX_TOKEN = process.env.NEXT_PUBLIC_MAPBOX_TOKEN?.trim() || "";
mapboxgl.accessToken = MAPBOX_TOKEN;

export default function HeroMap() {
  const mapContainer = useRef<HTMLDivElement>(null);
  const map = useRef<mapboxgl.Map | null>(null);
  const markersRef = useRef<
    { marker: mapboxgl.Marker; lat: number; lng: number }[]
  >([]);
  const { resolvedTheme } = useTheme();
  const borderColor = resolvedTheme === "dark" ? "#0A0F0D" : "#FFFFFF";

  useEffect(() => {
    if (!mapContainer.current || !MAPBOX_TOKEN) return;

    const style =
      resolvedTheme === "dark"
        ? "mapbox://styles/mapbox/dark-v11"
        : "mapbox://styles/mapbox/light-v11";

    map.current = new mapboxgl.Map({
      container: mapContainer.current,
      style,
      center: [38.5, 35.0], // Syria center
      zoom: 6.2,
      pitch: 0,
      bearing: 0,
      interactive: false,
    });

    // Syrian logistics hubs
    const cities = [
      { name: "دمشق", lat: 33.5138, lng: 36.2765 },
      { name: "حلب", lat: 36.2021, lng: 37.1343 },
      { name: "حمص", lat: 34.7324, lng: 36.7137 },
      { name: "حماة", lat: 35.1318, lng: 36.7578 },
      { name: "اللاذقية", lat: 35.5138, lng: 35.7914 },
      { name: "طرطوس", lat: 34.8959, lng: 35.8867 },
      { name: "دير الزور", lat: 35.3333, lng: 40.1467 },
      { name: "الرقة", lat: 35.9528, lng: 39.0078 },
      { name: "درعا", lat: 32.6189, lng: 36.1021 },
      { name: "السويداء", lat: 32.7094, lng: 36.5694 },
      { name: "الحسكة", lat: 36.5024, lng: 40.7477 },
      { name: "إدلب", lat: 35.9306, lng: 36.6339 },
    ];

    // Animated shipment routes between major Syrian hubs
    const drawRoutes = () => {
      const routeIndices = [
        [0, 2], // Damascus → Homs
        [2, 3], // Homs → Hama
        [3, 1], // Hama → Aleppo
        [2, 4], // Homs → Latakia
        [4, 5], // Latakia → Tartus
        [1, 6], // Aleppo → Deir ez-Zor
        [6, 7], // Deir ez-Zor → Raqqa
        [0, 8], // Damascus → Daraa
        [0, 9], // Damascus → Sweida
        [6, 10], // Deir ez-Zor → Hasakah
        [1, 11], // Aleppo → Idlib
      ];

      routeIndices.forEach((route, idx) => {
        const start = cities[route[0]];
        const end = cities[route[1]];

        const sourceId = `route-${idx}`;
        const layerId = `route-line-${idx}`;

        map.current?.addSource(sourceId, {
          type: "geojson",
          data: {
            type: "Feature",
            geometry: {
              type: "LineString",
              coordinates: [
                [start.lng, start.lat],
                [end.lng, end.lat],
              ],
            },
            properties: {},
          },
        });

        map.current?.addLayer({
          id: layerId,
          type: "line",
          source: sourceId,
          paint: {
            "line-color": "#C8A951",
            "line-width": 1.5,
            "line-opacity": 0.4,
          },
        });
      });
    };

    // Add city markers
    const addMarkers = () => {
      cities.forEach((city) => {
        const el = document.createElement("div");
        el.style.width = "12px";
        el.style.height = "12px";
        el.style.backgroundColor = "#C8A951";
        el.style.borderRadius = "50%";
        el.style.border = `2px solid ${borderColor}`;
        el.style.boxShadow = "0 0 10px rgba(200, 169, 81, 0.6)";

        const marker = new mapboxgl.Marker(el)
          .setLngLat([city.lng, city.lat])
          .addTo(map.current!);

        markersRef.current.push({ marker, lat: city.lat, lng: city.lng });
      });
    };

    // Animate markers with pulse effect
    const animateMarkers = () => {
      let scale = 1;
      let direction = 1;

      const pulse = () => {
        scale += direction * 0.05;
        if (scale > 1.8) direction = -1;
        if (scale < 1) direction = 1;

        markersRef.current.forEach(({ marker }) => {
          const el = marker.getElement();
          el.style.transform = `scale(${scale})`;
          el.style.opacity = String(2 - scale);
        });

        requestAnimationFrame(pulse);
      };

      pulse();
    };

    map.current.on("load", () => {
      drawRoutes();
      addMarkers();
      animateMarkers();
    });

    return () => {
      map.current?.remove();
      map.current = null;
      markersRef.current = [];
    };
  }, [resolvedTheme, borderColor]);

  if (!MAPBOX_TOKEN) {
    return <div style={{ width: "100%", height: "100%" }} />;
  }
  return <div ref={mapContainer} style={{ width: "100%", height: "100%" }} />;
}
