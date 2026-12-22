"use client";

/**
 * Public shipment tracking page — live status, Mapbox route, simulated movement, AI insights.
 */

import Link from "next/link";
import dynamic from "next/dynamic";
import { useCallback, useEffect, useMemo, useState } from "react";
import {
  AlertCircle,
  ArrowLeft,
  ArrowRight,
  Clock,
  MapPin,
  Navigation,
  Package,
  Truck,
  type LucideIcon,
} from "lucide-react";
import { Badge } from "@/components/ui/Badge";
import { AiRiskFactorsList } from "@/components/ai/AiRiskFactorsList";
import { Button } from "@/components/ui/Button";
import { LanguageSwitcher } from "@/components/ui/LanguageSwitcher";
import { BrandLogo } from "@/components/ui/BrandLogo";

const ShipmentRouteMap = dynamic(
  () =>
    import("@/components/maps/ShipmentRouteMap").then(
      (mod) => mod.ShipmentRouteMap,
    ),
  {
    ssr: false,
    loading: () => (
      <div className="h-[500px] w-full bg-bg-secondary animate-pulse" />
    ),
  },
);
import { apiClient } from "@/lib/api";
import { isAuthenticated } from "@/lib/auth";
import { useWebSocket, type WSConnectionState } from "@/hooks/useWebSocket";
import { useLanguage } from "@/context/LanguageContext";
import type {
  Location,
  Shipment,
  TrackingEvent,
  TrackingHistory,
} from "@/types/index";

import { formatShipmentMoney } from "@/lib/pricingDisplay";
import { PublicTrackingQrCard } from "@/components/tracking/PublicTrackingQrCard";

const CustomerAiIntelligenceCenter = dynamic(
  () =>
    import("@/components/tracking/cinematic/CustomerAiIntelligenceCenter").then(
      (m) => m.CustomerAiIntelligenceCenter,
    ),
  {
    ssr: false,
    loading: () => (
      <div className="min-h-[480px] rounded-3xl border border-border-light bg-bg-secondary/40 animate-pulse" />
    ),
  },
);
import type { PublicDeliveryInsight } from "@/types/publicTracking";
import { apiErrorFromUnknown, formatDate, getStatusLabel } from "@/lib/utils";

function isLikelyUuid(s: string): boolean {
  return /^[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i.test(
    s,
  );
}

function parsePublicDeliveryInsight(
  raw: unknown,
): PublicDeliveryInsight | null {
  if (!raw || typeof raw !== "object") return null;
  const o = raw as Record<string, unknown>;
  const delay = Number(o.delay_probability);
  if (!Number.isFinite(delay) && !o.risk_level && !o.factors) return null;
  return {
    delay_probability: Number.isFinite(delay)
      ? Math.max(0, Math.min(1, delay))
      : 0,
    risk_level: String(o.risk_level ?? "low"),
    summary: o.summary != null ? String(o.summary) : null,
    factors: o.factors,
  };
}

function mapPublicToShipment(
  data: Record<string, unknown>,
  trackingNumber: string,
): Shipment {
  const insight = parsePublicDeliveryInsight(data.delivery_insight);
  const riskScore =
    insight?.risk_level === "high"
      ? 0.8
      : insight?.risk_level === "medium"
        ? 0.5
        : insight
          ? 0.2
          : 0;
  const o = (data.origin as Location | undefined) || {
    lat: 0,
    lng: 0,
    address: "",
  };
  const d = (data.destination as Location | undefined) || {
    lat: 0,
    lng: 0,
    address: "",
  };
  const now = new Date().toISOString();
  return {
    id: `public-${trackingNumber}`,
    tenant_id: "",
    tracking_number: String(data.tracking_number ?? trackingNumber),
    status: data.status as Shipment["status"],
    origin: {
      ...o,
      lat: o.lat ?? 0,
      lng: o.lng ?? 0,
      address: o.address || "",
    },
    destination: {
      ...d,
      lat: d.lat ?? 0,
      lng: d.lng ?? 0,
      address: d.address || "",
    },
    current_location: data.current_location as Shipment["current_location"],
    customer_id: "",
    estimated_delivery: String(data.estimated_delivery ?? ""),
    ai_risk_score: riskScore,
    ai_delay_probability: insight?.delay_probability ?? 0,
    ai_risk_factors: insight?.factors,
    weight_kg: 0,
    package_type: "",
    description: "",
    base_price: 0,
    total_price: 0,
    currency: "USD",
    is_urgent: Boolean(data.is_urgent),
    created_at: now,
    updated_at: now,
  };
}

function pickFinite(...vals: unknown[]): number | undefined {
  for (const v of vals) {
    if (v === undefined || v === null || v === "") continue;
    const n = typeof v === "number" ? v : Number(v);
    if (Number.isFinite(n)) return n;
  }
  return undefined;
}

/** Latitude, longitude with a comma (public-safe). Omits missing half safely. */
function formatCoordinatePair(
  lat: unknown,
  lng: unknown,
  decimals = 4,
): string | null {
  const la =
    lat !== undefined && lat !== null && lat !== "" ? Number(lat) : Number.NaN;
  const lo =
    lng !== undefined && lng !== null && lng !== "" ? Number(lng) : Number.NaN;
  const hasLat = Number.isFinite(la);
  const hasLng = Number.isFinite(lo);
  if (hasLat && hasLng)
    return `${la.toFixed(decimals)}, ${lo.toFixed(decimals)}`;
  if (hasLat) return la.toFixed(decimals);
  if (hasLng) return lo.toFixed(decimals);
  return null;
}

function mapPublicHistory(data: Record<string, unknown>): TrackingHistory {
  const raw = (data.events as Record<string, unknown>[]) || [];
  const events: TrackingEvent[] = raw.map((e, idx) => {
    const locRaw = (e.location as Record<string, unknown> | null) || {};
    const lat = pickFinite(e.latitude, locRaw.lat, locRaw.latitude);
    const lng = pickFinite(e.longitude, locRaw.lng, locRaw.longitude);
    const address = typeof locRaw.address === "string" ? locRaw.address : "";
    const city =
      typeof locRaw.city === "string"
        ? locRaw.city
        : typeof locRaw.town === "string"
          ? locRaw.town
          : undefined;
    const eventType = String(e.event_type ?? "location_update");
    const srcRaw = e.source != null ? String(e.source).trim() : "";

    return {
      id: String(e.sequence ?? `evt-${idx + 1}`),
      shipment_id: "public",
      tenant_id: "",
      status: e.status as TrackingEvent["status"],
      location: {
        lat: lat ?? 0,
        lng: lng ?? 0,
        address,
        ...(city !== undefined ? { city } : {}),
      },
      latitude: lat ?? null,
      longitude: lng ?? null,
      speed: e.speed as number | undefined,
      heading: e.heading as number | undefined,
      altitude: e.altitude as number | undefined,
      notes: undefined,
      event_type: eventType,
      source: srcRaw || undefined,
      created_at: String(e.created_at ?? ""),
      event_time: e.event_time != null ? String(e.event_time) : undefined,
      delivery_insight:
        parsePublicDeliveryInsight(e.delivery_insight) ?? undefined,
    };
  });
  const cl = data.current_location as Location | undefined;
  const currentInsight = parsePublicDeliveryInsight(
    data.current_delivery_insight,
  );
  return {
    shipment_id: "public",
    current_status: data.current_status as TrackingHistory["current_status"],
    current_delivery_insight: currentInsight ?? undefined,
    current_location:
      cl?.lat != null
        ? {
            lat: cl.lat,
            lng: cl.lng ?? 0,
            address: cl.address || "",
          }
        : { lat: 0, lng: 0, address: "" },
    events,
    total_events: Number(data.total_events) || events.length,
  };
}

function eventSortKey(e: TrackingEvent): number {
  const raw = e.event_time || e.created_at;
  const n = new Date(raw).getTime();
  return Number.isNaN(n) ? 0 : n;
}

function wsStatusLabel(
  state: WSConnectionState,
  t: (k: string) => string,
): string {
  switch (state) {
    case "connecting":
      return t("track.ws.connecting");
    case "connected":
      return t("track.ws.connected");
    case "reconnecting":
      return t("track.ws.reconnecting");
    case "failed":
      return t("track.ws.failed");
    case "disconnected":
      return t("track.ws.disconnected");
    default:
      return t("track.ws.disconnected");
  }
}

function resolveEventSourceLabel(
  source: string | undefined,
  eventType: string | undefined,
  t: (k: string) => string,
): string {
  const src = (source || "").trim().toLowerCase();
  if (src === "gps") return t("track.source.gps");
  if (src === "manual") return t("track.source.manual");
  if (src === "system") return t("track.source.system");
  if (src === "simulation" || src === "sim")
    return t("track.source.simulation");

  const et = (eventType || "").trim().toLowerCase();
  if (et.includes("sim")) return t("track.source.simulation");
  if (et.includes("status_change") || et === "status_change") {
    return t("track.source.system");
  }

  return t("track.source.unknown");
}

export default function TrackingPage({ params }: { params: { id: string } }) {
  const { id } = params;
  const { t, language } = useLanguage();
  const [shipment, setShipment] = useState<Shipment | null>(null);
  const [history, setHistory] = useState<TrackingHistory | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [isPublicView, setIsPublicView] = useState(false);
  const [carrierLabel, setCarrierLabel] = useState<string | null>(null);
  const [publicInsight, setPublicInsight] =
    useState<PublicDeliveryInsight | null>(null);
  const [liveTick, setLiveTick] = useState(0);

  const preferPrivateApi =
    typeof window !== "undefined" && isAuthenticated() && isLikelyUuid(id);

  const { connectionState, subscribe, unsubscribe, send, isConnected } =
    useWebSocket(preferPrivateApi);

  const locale = language === "en" ? "en-US" : "ar-SY";
  const speedUnit = language === "en" ? "km/h" : "كم/س";
  const weightUnit = language === "en" ? "kg" : "كغ";
  const BackArrow = language === "ar" ? ArrowRight : ArrowLeft;
  const markerSide = language === "ar" ? "right-0" : "left-0";
  const lineSide = language === "ar" ? "right-1" : "left-1";
  const padSide = language === "ar" ? "pr-6" : "pl-6";
  const valueAlign = language === "ar" ? "text-left" : "text-right";

  const loadData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      if (preferPrivateApi) {
        const [shipmentData, historyData] = await Promise.all([
          apiClient.getShipment(id),
          apiClient.getTrackingHistory(id),
        ]);
        setShipment(shipmentData);
        setHistory(historyData as TrackingHistory);
        setIsPublicView(false);
        setCarrierLabel(null);
        setPublicInsight(null);
      } else {
        const decoded = decodeURIComponent(id);
        const [ps, ph] = await Promise.all([
          apiClient.getPublicShipment(decoded),
          apiClient.getPublicTrackingHistory(decoded),
        ]);
        const pRaw = ps as Record<string, unknown>;
        const tn = String(pRaw.tracking_number ?? decoded);
        setShipment(mapPublicToShipment(pRaw, tn));
        const mappedHistory = mapPublicHistory(ph as Record<string, unknown>);
        setHistory(mappedHistory);
        setIsPublicView(true);
        setPublicInsight(
          parsePublicDeliveryInsight(pRaw.delivery_insight) ??
            mappedHistory.current_delivery_insight ??
            null,
        );
        const carrier =
          (pRaw.tenant_name as string) ||
          (pRaw.carrier_name as string) ||
          (pRaw.carrier as string) ||
          null;
        setCarrierLabel(carrier?.trim() || null);
      }
    } catch (err: unknown) {
      setError(apiErrorFromUnknown(err, t("track.loadError")));
      setShipment(null);
      setHistory(null);
    } finally {
      setLoading(false);
    }
  }, [id, preferPrivateApi, t]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  useEffect(() => {
    if (!preferPrivateApi || connectionState !== "connected" || !shipment?.id)
      return;
    if (shipment.id.startsWith("public-")) return;

    const sid = shipment.id;
    const reg: { ev: string; subId: string }[] = [];

    try {
      send({ action: "subscribe", shipment_id: sid });
    } catch {
      /* ignore */
    }

    const sub1 = subscribe("shipment_location_update", (payload: unknown) => {
      const p = payload as {
        shipment_id?: string;
        lat?: number;
        lng?: number;
        status?: string;
        timestamp?: string;
      };
      if (p?.shipment_id !== sid) return;
      setLiveTick((x) => x + 1);
      setShipment((prev) =>
        prev
          ? {
              ...prev,
              current_location: {
                lat: Number(p.lat),
                lng: Number(p.lng),
                address: prev.current_location?.address || "",
              },
              ...(p.status ? { status: p.status as Shipment["status"] } : {}),
              updated_at: p.timestamp || new Date().toISOString(),
            }
          : prev,
      );
    });
    if (sub1) reg.push({ ev: "shipment_location_update", subId: sub1 });

    const sub2 = subscribe("shipment_status_update", (payload: unknown) => {
      const p = payload as {
        shipment_id?: string;
        status?: Shipment["status"];
      };
      if (p?.shipment_id !== sid) return;
      setLiveTick((x) => x + 1);
      setShipment((prev) =>
        prev && p.status ? { ...prev, status: p.status } : prev,
      );
    });
    if (sub2) reg.push({ ev: "shipment_status_update", subId: sub2 });

    return () => {
      for (const r of reg) {
        unsubscribe(r.ev, r.subId);
      }
      try {
        send({ action: "unsubscribe", shipment_id: sid });
      } catch {
        /* ignore */
      }
    };
  }, [
    preferPrivateApi,
    connectionState,
    shipment?.id,
    subscribe,
    unsubscribe,
    send,
  ]);

  const events = useMemo<TrackingEvent[]>(() => {
    const raw = history?.events || [];
    return [...raw].sort((a, b) => eventSortKey(a) - eventSortKey(b));
  }, [history]);

  const displayEvents = useMemo(
    () => [...events].slice(-20).reverse(),
    [events],
  );

  const currentLocation: Location | null = useMemo(() => {
    if (shipment?.current_location) {
      const cl = shipment.current_location;
      const la = pickFinite(cl.lat);
      const lo = pickFinite(cl.lng);
      if (la != null && lo != null) {
        return {
          ...cl,
          lat: la,
          lng: lo,
          address: cl.address || "",
        };
      }
    }
    if (events.length > 0) {
      const latest = events[events.length - 1];
      const la = pickFinite(latest.latitude, latest.location?.lat);
      const lo = pickFinite(latest.longitude, latest.location?.lng);
      if (la != null && lo != null) {
        return {
          lat: la,
          lng: lo,
          address: latest.location?.address || "",
        };
      }
    }
    return null;
  }, [shipment, events]);

  const latestEvent = events.length > 0 ? events[events.length - 1] : null;

  function formatDateTime(value?: string | null): string {
    if (!value) return "—";
    return formatDate(value, "long", language);
  }

  if (loading) {
    return (
      <div className="min-h-screen bg-bg-primary flex items-center justify-center">
        <div className="flex flex-col items-center gap-4">
          <div className="w-10 h-10 rounded-full border-2 border-accent border-t-transparent animate-spin" />
          <p className="text-text-secondary text-sm">
            {t("common.loadingShipment")}
          </p>
        </div>
      </div>
    );
  }

  if (error || !shipment) {
    return (
      <div className="min-h-screen bg-bg-primary flex items-center justify-center p-6">
        <div className="glass rounded-xl border border-status-danger/30 p-6 max-w-md text-center">
          <AlertCircle className="mx-auto mb-3 text-status-danger" size={32} />
          <h2 className="text-lg font-semibold mb-1">
            {t("track.cannotLoad")}
          </h2>
          <p className="text-text-secondary text-sm mb-4">
            {error || t("track.notFound")}
          </p>
          <div className="flex flex-col sm:flex-row gap-2 justify-center">
            <Button
              variant="secondary"
              size="sm"
              onClick={() => void loadData()}
            >
              {t("track.retryLoad")}
            </Button>
            <Link
              href="/dashboard"
              className="inline-flex items-center justify-center gap-2 text-sm text-accent hover:underline"
            >
              <BackArrow size={16} /> {t("common.backToDashboard")}
            </Link>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="relative min-h-screen bg-bg-primary">
      <div
        aria-hidden
        className="pointer-events-none fixed inset-0 -z-10 overflow-hidden"
      >
        <div className="absolute inset-0 bg-[radial-gradient(ellipse_at_top,_rgba(11,61,46,0.16),_transparent_55%)] dark:bg-[radial-gradient(ellipse_at_top,_rgba(11,61,46,0.32),_transparent_55%)]" />
        <div className="absolute inset-0 bg-[radial-gradient(ellipse_at_bottom,_rgba(200,169,81,0.10),_transparent_65%)]" />
      </div>

      <header className="sticky top-0 z-10 border-b border-border-light bg-bg-secondary/80 backdrop-blur-md">
        <div className="mx-auto flex max-w-7xl items-center justify-between gap-4 px-6 py-4">
          <div className="flex items-center gap-4 min-w-0">
            <BrandLogo size="sm" tagline={null} responsiveWordmark />
            <div className="h-6 w-px bg-border-light" />
            <div className="min-w-0">
              <div className="flex items-center gap-2 flex-wrap">
                <h1 className="text-lg font-bold font-mono truncate">
                  {shipment.tracking_number}
                </h1>
                <Badge status={shipment.status}>
                  {getStatusLabel(shipment.status, language)}
                </Badge>
                {shipment.is_urgent && (
                  <Badge variant="danger">{t("common.urgent")}</Badge>
                )}
              </div>
              {!isPublicView && (
                <p className="mt-0.5 text-[11px] text-text-muted font-mono">
                  {t("track.trackingId")} · {shipment.id.slice(0, 8)}…
                </p>
              )}
              {isPublicView && carrierLabel && (
                <p className="mt-0.5 text-[11px] text-text-muted">
                  {t("track.carrier")}: {carrierLabel}
                </p>
              )}
            </div>
          </div>
          <div className="flex items-center gap-3">
            <LanguageSwitcher variant="compact" />
            {!isPublicView && (
              <div className="hidden sm:flex flex-col items-end gap-0.5 text-xs">
                <div className="flex items-center gap-2">
                  <span
                    className={`h-2 w-2 rounded-full shrink-0 ${
                      isConnected
                        ? "bg-status-success"
                        : connectionState === "reconnecting" ||
                            connectionState === "connecting"
                          ? "bg-status-warning animate-pulse"
                          : "bg-text-muted"
                    }`}
                  />
                  <span className="text-text-secondary">
                    {wsStatusLabel(connectionState, t)}
                  </span>
                </div>
                {liveTick > 0 && (
                  <span className="text-[10px] text-accent">
                    {t("track.liveUpdateReceived")}
                  </span>
                )}
              </div>
            )}
          </div>
        </div>
      </header>

      <div
        className={
          isPublicView
            ? "mx-auto max-w-[96rem] px-4 py-6 sm:px-6"
            : "mx-auto max-w-7xl px-6 py-6"
        }
      >
        {isPublicView ? (
          <div className="space-y-5">
            <CustomerAiIntelligenceCenter
              shipment={shipment}
              insight={publicInsight}
              currentLocation={currentLocation}
              events={displayEvents}
              carrierLabel={carrierLabel}
            />
            <PublicTrackingQrCard trackingNumber={shipment.tracking_number} />
          </div>
        ) : (
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
            <div className="lg:col-span-2 space-y-4">
              <div className="glass rounded-xl border border-border-light overflow-hidden">
                <ShipmentRouteMap
                  origin={shipment.origin}
                  destination={shipment.destination}
                  currentLocation={currentLocation}
                  events={events}
                  className="h-[500px]"
                />
              </div>

              {(currentLocation || latestEvent) && (
                <div className="glass rounded-xl border border-border-light p-4 grid grid-cols-1 sm:grid-cols-2 gap-3 text-sm">
                  <div>
                    <div className="text-xs text-text-muted mb-1">
                      {t("track.currentPosition")}
                    </div>
                    {currentLocation && (
                      <div className="font-mono text-text-primary">
                        {formatCoordinatePair(
                          currentLocation.lat,
                          currentLocation.lng,
                          5,
                        ) ?? "—"}
                      </div>
                    )}
                    {!currentLocation && (
                      <div className="text-text-muted">—</div>
                    )}
                  </div>
                  <div>
                    <div className="text-xs text-text-muted mb-1">
                      {t("track.lastUpdate")}
                    </div>
                    <div className="text-text-primary">
                      {formatDateTime(
                        shipment.updated_at ||
                          latestEvent?.event_time ||
                          latestEvent?.created_at,
                      )}
                    </div>
                  </div>
                  {latestEvent != null && (
                    <>
                      <div>
                        <div className="text-xs text-text-muted mb-1">
                          {t("track.speed")}
                        </div>
                        <div className="text-text-primary">
                          {latestEvent.speed != null
                            ? `${latestEvent.speed.toFixed(0)} ${speedUnit}`
                            : "—"}
                        </div>
                      </div>
                      <div>
                        <div className="text-xs text-text-muted mb-1">
                          {t("track.heading")}
                        </div>
                        <div className="text-text-primary">
                          {latestEvent.heading != null
                            ? `${latestEvent.heading.toFixed(0)}${t("track.degrees")}`
                            : "—"}
                        </div>
                      </div>
                      <div className="sm:col-span-2">
                        <div className="text-xs text-text-muted mb-1">
                          {t("track.eventSource")}
                        </div>
                        <div className="text-text-primary">
                          {resolveEventSourceLabel(
                            latestEvent.source,
                            latestEvent.event_type,
                            t,
                          )}
                        </div>
                      </div>
                    </>
                  )}
                </div>
              )}

              <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                <InfoTile
                  icon={MapPin}
                  label={t("track.origin")}
                  value={shipment.origin.city || shipment.origin.address || "—"}
                />
                <InfoTile
                  icon={Navigation}
                  label={t("track.destination")}
                  value={
                    shipment.destination.city ||
                    shipment.destination.address ||
                    "—"
                  }
                />
                <InfoTile
                  icon={Clock}
                  label={t("track.eta")}
                  value={formatDateTime(shipment.estimated_delivery)}
                />
              </div>
            </div>

            <div className="space-y-4">
              <div className="glass rounded-xl border border-border-light p-5">
                <h3 className="font-semibold mb-3 flex items-center gap-2">
                  <Package size={16} className="text-accent" />
                  {t("track.details")}
                </h3>
                <dl className="space-y-2 text-sm">
                  {!isPublicView && (
                    <>
                      <DlRow
                        label={t("track.weight")}
                        value={`${shipment.weight_kg} ${weightUnit}`}
                        valueAlign={valueAlign}
                      />
                      <DlRow
                        label={t("track.packageType")}
                        value={shipment.package_type || "—"}
                        valueAlign={valueAlign}
                      />
                      <DlRow
                        label={t("track.totalPrice")}
                        value={formatShipmentMoney(
                          shipment.total_price,
                          shipment.currency,
                          language,
                        )}
                        valueAlign={valueAlign}
                      />
                      <DlRow
                        label={t("track.aiRisk")}
                        value={`${((shipment.ai_risk_score ?? 0) * 100).toFixed(0)}%`}
                        valueAlign={valueAlign}
                      />
                      <DlRow
                        label={t("track.delayProb")}
                        value={`${((shipment.ai_delay_probability ?? 0) * 100).toFixed(0)}%`}
                        valueAlign={valueAlign}
                      />
                      <div className="pt-3 mt-1 border-t border-border-light">
                        <AiRiskFactorsList
                          factors={shipment.ai_risk_factors}
                          compact
                        />
                      </div>
                    </>
                  )}
                </dl>
              </div>

              <div className="glass rounded-xl border border-border-light p-5">
                <h3 className="font-semibold mb-3 flex items-center gap-2">
                  <Truck size={16} className="text-accent" />
                  {t("track.timeline")}
                </h3>
                {displayEvents.length === 0 ? (
                  <p className="text-text-muted text-sm">
                    {t("track.noEvents")}
                  </p>
                ) : (
                  <ol className="space-y-4">
                    {displayEvents.map((event, idx) => {
                      const coordLat = pickFinite(
                        event.latitude,
                        event.location?.lat,
                      );
                      const coordLng = pickFinite(
                        event.longitude,
                        event.location?.lng,
                      );
                      const coordStr = formatCoordinatePair(
                        coordLat,
                        coordLng,
                        4,
                      );
                      const city = event.location?.city?.trim();
                      const addr = event.location?.address?.trim();
                      const showAddr =
                        Boolean(addr) &&
                        addr !== coordStr &&
                        (!city || addr !== city);

                      return (
                        <li
                          key={`${event.id}-${idx}`}
                          className={`relative ${padSide}`}
                        >
                          <div
                            className={`absolute ${markerSide} top-1.5 w-2.5 h-2.5 rounded-full bg-accent`}
                          />
                          <div
                            className={`absolute ${lineSide} top-4 bottom-[-18px] w-px bg-border-light`}
                          />
                          <div className="flex items-center gap-2 flex-wrap">
                            <Badge status={event.status}>
                              {getStatusLabel(event.status, language)}
                            </Badge>
                            <span className="text-xs text-text-muted">
                              {formatDateTime(
                                event.event_time || event.created_at,
                              )}
                            </span>
                            <span className="text-[10px] text-text-muted tracking-wide">
                              {resolveEventSourceLabel(
                                event.source,
                                event.event_type,
                                t,
                              )}
                            </span>
                          </div>
                          <p className="text-sm text-text-secondary mt-1">
                            {isPublicView ? (
                              <>
                                {city ? (
                                  <span className="block">{city}</span>
                                ) : null}
                                {showAddr ? (
                                  <span className="block">{addr}</span>
                                ) : null}
                                <span className="block font-mono text-xs">
                                  {coordStr ?? "—"}
                                </span>
                              </>
                            ) : (
                              event.location?.address?.trim() || coordStr || "—"
                            )}
                          </p>
                          {event.speed != null && (
                            <p className="text-xs text-text-muted">
                              {event.speed.toFixed(0)} {speedUnit}
                            </p>
                          )}
                        </li>
                      );
                    })}
                  </ol>
                )}
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

function InfoTile({
  icon: Icon,
  label,
  value,
}: {
  icon: LucideIcon;
  label: string;
  value: string;
}) {
  return (
    <div className="glass rounded-xl border border-border-light p-4">
      <div className="flex items-center gap-2 text-xs text-text-muted mb-1">
        <Icon size={14} />
        {label}
      </div>
      <div className="text-sm font-medium truncate">{value}</div>
    </div>
  );
}

function DlRow({
  label,
  value,
  valueAlign = "text-left",
}: {
  label: string;
  value: string;
  valueAlign?: string;
}) {
  return (
    <div className="flex justify-between items-center gap-4">
      <dt className="text-text-muted">{label}</dt>
      <dd className={`font-medium ${valueAlign} truncate`}>{value}</dd>
    </div>
  );
}
