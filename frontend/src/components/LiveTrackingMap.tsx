"use client";

import { useEffect, useRef, useState } from "react";
import mapboxgl from "mapbox-gl";
import "mapbox-gl/dist/mapbox-gl.css";

const MAPBOX_TOKEN = process.env.NEXT_PUBLIC_MAPBOX_TOKEN?.trim() || "";
mapboxgl.accessToken = MAPBOX_TOKEN;

export default function LiveTrackingMap() {
  const mapContainer = useRef<HTMLDivElement>(null);
  const map = useRef<mapboxgl.Map | null>(null);
  const animationRef = useRef<number | null>(null);

  useEffect(() => {
    if (!mapContainer.current || !MAPBOX_TOKEN) return;

    map.current = new mapboxgl.Map({
      container: mapContainer.current,
      style: "mapbox://styles/mapbox/dark-v11",
      center: [38.0, 35.2],
      zoom: 6.3,
      pitch: 0,
      bearing: 0,
      interactive: true,
    });

    // Syrian logistics corridors (animated)
    const shipments = [
      // Damascus → Aleppo (M5 corridor)
      {
        id: 1,
        start: [36.2765, 33.5138],
        end: [37.1343, 36.2021],
        color: "#166C50",
      },
      // Latakia port → Aleppo
      {
        id: 2,
        start: [35.7914, 35.5138],
        end: [37.1343, 36.2021],
        color: "#C8A951",
      },
      // Homs → Deir ez-Zor
      {
        id: 3,
        start: [36.7137, 34.7324],
        end: [40.1467, 35.3333],
        color: "#C8A951",
      },
    ];

    let animationProgress = 0;

    map.current.on("load", () => {
      // Add sources and layers for each shipment
      shipments.forEach((shipment) => {
        const sourceId = `shipment-${shipment.id}`;
        const layerId = `shipment-line-${shipment.id}`;
        const markerLayerId = `shipment-marker-${shipment.id}`;

        // Add route source
        map.current?.addSource(sourceId, {
          type: "geojson",
          data: {
            type: "Feature",
            geometry: {
              type: "LineString",
              coordinates: [shipment.start, shipment.end],
            },
            properties: {},
          },
        });

        // Add route layer
        map.current?.addLayer({
          id: layerId,
          type: "line",
          source: sourceId,
          paint: {
            "line-color": shipment.color,
            "line-width": 2,
            "line-opacity": 0.6,
          },
        });

        // Add marker source
        map.current?.addSource(`${sourceId}-marker`, {
          type: "geojson",
          data: {
            type: "Feature",
            geometry: {
              type: "Point",
              coordinates: shipment.start,
            },
            properties: {},
          },
        });

        // Add marker layer
        map.current?.addLayer({
          id: markerLayerId,
          type: "circle",
          source: `${sourceId}-marker`,
          paint: {
            "circle-radius": 6,
            "circle-color": shipment.color,
            "circle-opacity": 0.8,
            "circle-stroke-width": 2,
            "circle-stroke-color": "#F0F0F0",
            "circle-stroke-opacity": 0.3,
          },
        });
      });

      // Animation loop
      const animate = () => {
        animationProgress += 0.003;
        if (animationProgress > 1) animationProgress = 0;

        shipments.forEach((shipment) => {
          const sourceId = `shipment-${shipment.id}`;

          // Calculate intermediate position
          const current = [
            shipment.start[0] +
              (shipment.end[0] - shipment.start[0]) * animationProgress,
            shipment.start[1] +
              (shipment.end[1] - shipment.start[1]) * animationProgress,
          ];

          // Update marker position
          const markerSource = map.current?.getSource(
            `${sourceId}-marker`,
          ) as any;
          if (markerSource) {
            markerSource.setData({
              type: "Feature",
              geometry: {
                type: "Point",
                coordinates: current,
              },
              properties: {},
            });
          }
        });

        animationRef.current = requestAnimationFrame(animate);
      };

      animationRef.current = requestAnimationFrame(animate);
    });

    return () => {
      if (animationRef.current) {
        cancelAnimationFrame(animationRef.current);
      }
      map.current?.remove();
    };
  }, []);

  if (!MAPBOX_TOKEN) {
    return <div style={{ width: "100%", height: "100%" }} />;
  }
  return <div ref={mapContainer} style={{ width: "100%", height: "100%" }} />;
}
