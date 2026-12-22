"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  CheckCircle2,
  Gauge,
  LogOut,
  MapPin,
  Navigation,
  Package,
  Play,
  Radio,
  Square,
  Truck,
  type LucideIcon,
} from "lucide-react";
import axios from "axios";
import { useRouter } from "next/navigation";
import { motion } from "framer-motion";
import { ProtectedRoute } from "@/components/ProtectedRoute";
import { Button } from "@/components/ui/Button";
import { Badge } from "@/components/ui/Badge";
import { GradientText } from "@/components/ui/GradientText";
import { PageBackground } from "@/components/ui/PageBackground";
import { ThemeToggle } from "@/components/ui/ThemeToggle";
import { apiClient } from "@/lib/api";
import { useAuth } from "@/context/AuthContext";
import { useLanguage } from "@/context/LanguageContext";
import { apiErrorFromUnknown, getStatusLabel } from "@/lib/utils";
import type { Shipment, ShipmentStatus } from "@/types/index";
import { LanguageSwitcher } from "@/components/ui/LanguageSwitcher";
import { BACKEND_SHIPMENT_STATUS_TRANSITIONS } from "@/lib/shipmentStatusMachine";

interface Coords {
  lat: number;
  lng: number;
  speed?: number;
  heading?: number;
  altitude?: number;
  accuracy?: number;
}

function statusFlow(current: ShipmentStatus): ShipmentStatus[] {
  return BACKEND_SHIPMENT_STATUS_TRANSITIONS[current] ?? [];
}

function normalizeSpeedKmh(ms: number | null | undefined): number | undefined {
  if (ms == null || !Number.isFinite(ms) || ms < 0) return undefined;
  const kmh = Math.round(ms * 3.6);
  if (kmh > 400) return undefined;
  return kmh;
}

/** Backend allows 0–360 only; browsers may send NaN or out-of-range values. */
function normalizeHeading(deg: number | null | undefined): number | undefined {
  if (deg == null || !Number.isFinite(deg)) return undefined;
  if (deg < 0 || deg > 360) return undefined;
  return deg;
}

function mapLocationPostError(
  err: unknown,
  t: (k: string, fallback?: string) => string,
): string {
  if (axios.isAxiosError(err) && err.response?.status === 403) {
    return t("driver.gps.err.forbidden403");
  }
  return apiErrorFromUnknown(err, t("driver.err.sendFail"));
}

function driverGpsGate(
  user: { id: string; role: string } | null,
  s: Shipment | null,
  t: (k: string) => string,
): { ok: true } | { ok: false; message: string } {
  if (!user) return { ok: false, message: t("driver.gps.denied.role") };
  if (user.role !== "driver")
    return { ok: false, message: t("driver.gps.denied.role") };
  if (!s) return { ok: false, message: t("driver.err.noShipment") };
  if (!s.driver_id)
    return { ok: false, message: t("driver.gps.denied.unassigned") };
  if (s.driver_id !== user.id) {
    return { ok: false, message: t("driver.gps.denied.permission") };
  }
  if (s.status === "delivered" || s.status === "cancelled") {
    return { ok: false, message: t("driver.gps.denied.terminal") };
  }
  return { ok: true };
}

function DriverContent() {
  const router = useRouter();
  const { user, logout } = useAuth();
  const { t, language } = useLanguage();
  const [shipments, setShipments] = useState<Shipment[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [coords, setCoords] = useState<Coords | null>(null);
  const [isBroadcasting, setIsBroadcasting] = useState(false);
  const [lastSentAt, setLastSentAt] = useState<Date | null>(null);
  const watchIdRef = useRef<number | null>(null);
  const [sendError, setSendError] = useState<string | null>(null);

  const selected = useMemo(
    () => shipments.find((s) => s.id === selectedId) || null,
    [shipments, selectedId],
  );

  const tRef = useRef(t);
  tRef.current = t;
  const userRef = useRef(user);
  useEffect(() => {
    userRef.current = user;
  }, [user]);
  const shipmentsRef = useRef<Shipment[]>(shipments);
  useEffect(() => {
    shipmentsRef.current = shipments;
  }, [shipments]);
  const selectedIdRef = useRef<string | null>(selectedId);
  useEffect(() => {
    selectedIdRef.current = selectedId;
  }, [selectedId]);

  const loadShipments = useCallback(async () => {
    if (!user?.id) return;
    setLoading(true);
    setError(null);
    try {
      const res = await apiClient.listShipments({ skip: 0, limit: 50 });
      const items: Shipment[] = res?.items ?? [];
      const mine = items.filter(
        (s) =>
          s.driver_id === user.id &&
          !["delivered", "cancelled"].includes(s.status),
      );
      setShipments(mine);
      setSelectedId((prev) => {
        if (prev && mine.some((s) => s.id === prev)) return prev;
        return mine.length > 0 ? mine[0].id : null;
      });
    } catch (err: unknown) {
      setError(apiErrorFromUnknown(err, tRef.current("driver.err.loadFail")));
    } finally {
      setLoading(false);
    }
  }, [user?.id]);

  useEffect(() => {
    void loadShipments();
  }, [loadShipments]);

  useEffect(() => {
    return () => {
      const wid = watchIdRef.current;
      if (wid != null && typeof navigator !== "undefined") {
        navigator.geolocation.clearWatch(wid);
      }
      watchIdRef.current = null;
    };
  }, []);

  function startBroadcast() {
    if (typeof navigator === "undefined" || !navigator.geolocation) {
      setSendError(t("driver.err.noGps"));
      return;
    }
    const gate = driverGpsGate(user ?? null, selected, t);
    if (!gate.ok) {
      setSendError(gate.message);
      return;
    }
    setSendError(null);
    const id = navigator.geolocation.watchPosition(
      async (pos) => {
        const u = userRef.current;
        const sel =
          shipmentsRef.current.find((s) => s.id === selectedIdRef.current) ??
          null;
        const g = driverGpsGate(u ?? null, sel, tRef.current);
        if (!g.ok) {
          stopBroadcast();
          setSendError(g.message);
          return;
        }
        const next: Coords = {
          lat: pos.coords.latitude,
          lng: pos.coords.longitude,
          speed: pos.coords.speed ?? undefined,
          heading: pos.coords.heading ?? undefined,
          altitude: pos.coords.altitude ?? undefined,
          accuracy: pos.coords.accuracy,
        };
        setCoords(next);
        const speedKmh = normalizeSpeedKmh(next.speed ?? null);
        const headingOk = normalizeHeading(next.heading ?? null);
        const payload = {
          shipment_id: sel!.id,
          status: sel!.status,
          latitude: next.lat,
          longitude: next.lng,
          location: {
            lat: next.lat,
            lng: next.lng,
            address: tRef.current("driver.live.address"),
          },
          source: "gps",
          event_type: "location_update",
          ...(speedKmh != null ? { speed: speedKmh } : {}),
          ...(headingOk != null ? { heading: headingOk } : {}),
          ...(next.altitude != null &&
          Number.isFinite(next.altitude) &&
          next.altitude >= -500 &&
          next.altitude <= 50000
            ? { altitude: next.altitude }
            : {}),
        };
        try {
          await apiClient.updateLocation(payload);
          setLastSentAt(new Date());
          setSendError(null);
        } catch (err: unknown) {
          if (
            axios.isAxiosError(err) &&
            (err.response?.status === 401 || err.response?.status === 403)
          ) {
            stopBroadcast();
          }
          setSendError(mapLocationPostError(err, tRef.current));
        }
      },
      (geoErr) => {
        setSendError(geoErr.message);
        stopBroadcast();
      },
      { enableHighAccuracy: true, maximumAge: 5_000, timeout: 15_000 },
    );
    watchIdRef.current = id;
    setIsBroadcasting(true);
  }

  function stopBroadcast() {
    const wid = watchIdRef.current;
    if (wid != null && typeof navigator !== "undefined") {
      navigator.geolocation.clearWatch(wid);
    }
    watchIdRef.current = null;
    setIsBroadcasting(false);
  }

  async function updateStatus(next: ShipmentStatus) {
    if (!selected) return;
    try {
      const updated = await apiClient.updateShipmentStatus(selected.id, next);
      setShipments((prev) =>
        prev.map((s) => (s.id === updated.id ? { ...s, ...updated } : s)),
      );
    } catch (err: unknown) {
      setSendError(apiErrorFromUnknown(err, t("driver.err.statusFail")));
    }
  }

  async function handleLogout() {
    stopBroadcast();
    await logout();
    router.push("/login");
  }

  return (
    <div className="relative min-h-screen bg-bg-primary">
      <PageBackground />

      <header className="sticky top-0 z-10 border-b border-border-light bg-bg-secondary/80 backdrop-blur-md">
        <div className="mx-auto flex max-w-3xl items-center justify-between px-4 py-3">
          <div className="flex items-center gap-3">
            <div className="relative flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-br from-accent to-accent-dark shadow-[0_6px_16px_-4px_rgba(200,169,81,0.5)]">
              <Truck size={18} className="text-bg-primary" />
              {isBroadcasting && (
                <span className="absolute -right-0.5 -top-0.5 h-3 w-3 rounded-full border-2 border-bg-secondary bg-status-success">
                  <span className="absolute inset-0 rounded-full bg-status-success animate-ping opacity-75" />
                </span>
              )}
            </div>
            <div className="leading-tight">
              <div className="text-sm font-bold">{t("sidebar.driver")}</div>
              <div className="text-xs text-text-muted">
                {user?.full_name || t("driver.defaultName")}
              </div>
            </div>
          </div>
          <div className="flex items-center gap-2">
            <LanguageSwitcher variant="compact" />
            <ThemeToggle />
            <button
              onClick={handleLogout}
              aria-label={t("common.signOut")}
              className="inline-flex h-9 w-9 items-center justify-center rounded-lg border border-border-light bg-bg-secondary text-text-secondary hover:border-status-danger hover:text-status-danger transition-colors"
            >
              <LogOut size={16} />
            </button>
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-3xl space-y-5 px-4 py-6">
        {/* Hero */}
        <motion.section
          initial={{ opacity: 0, y: 12 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.45 }}
          className="relative overflow-hidden rounded-2xl border border-border-light bg-bg-secondary/70 p-6 shadow-soft"
        >
          <div
            aria-hidden
            className="pointer-events-none absolute -right-20 -top-20 h-56 w-56 rounded-full bg-accent/15 blur-3xl"
          />
          <div
            aria-hidden
            className="pointer-events-none absolute -bottom-24 -left-10 h-40 w-40 rounded-full bg-brand-primary/20 blur-3xl"
          />
          <div className="relative">
            <div className="inline-flex items-center gap-2 rounded-full border border-accent/30 bg-accent/10 px-3 py-1 text-[11px] font-semibold tracking-wider text-accent">
              <Truck size={11} /> {t("driver.onDuty")}
            </div>
            <h1 className="mt-3 text-2xl font-bold leading-tight">
              {t("driver.ready")}{" "}
              <GradientText>
                {user?.full_name?.split(" ")[0] || t("driver.defaultName")}
              </GradientText>
            </h1>
            <p className="mt-1.5 text-sm text-text-secondary">
              {t("driver.subtitle")}
            </p>

            {selected && (
              <div className="mt-4 rounded-xl border border-accent/20 bg-accent/5 px-4 py-3">
                <div className="text-[10px] font-semibold uppercase tracking-wider text-accent">
                  {t("driver.nextStop")}
                </div>
                <div className="mt-1 text-sm font-medium text-text-primary leading-snug">
                  {selected.destination?.city ||
                    selected.destination?.address ||
                    "—"}
                </div>
                <div className="mt-0.5 text-xs text-text-muted font-mono">
                  {selected.tracking_number}
                </div>
              </div>
            )}

            <div className="mt-4 grid grid-cols-3 gap-2">
              <StatBlock
                icon={Package}
                label={t("driver.stat.active")}
                value={shipments.length.toString()}
              />
              <StatBlock
                icon={Radio}
                label={t("driver.stat.signal")}
                value={isBroadcasting ? t("driver.live") : t("driver.off")}
                tone={isBroadcasting ? "success" : "neutral"}
              />
              <StatBlock
                icon={Gauge}
                label={t("driver.stat.speed")}
                value={
                  coords?.speed != null
                    ? `${Math.round(coords.speed * 3.6)}`
                    : "—"
                }
                suffix={coords?.speed != null ? t("km_per_h") : undefined}
              />
            </div>
          </div>
        </motion.section>

        {error && (
          <div className="rounded-xl border border-status-danger/30 bg-status-danger/10 px-4 py-3 text-sm text-status-danger flex flex-wrap items-center justify-between gap-3">
            <span>{error}</span>
            <Button
              variant="outline"
              size="sm"
              onClick={() => void loadShipments()}
            >
              {t("dashboard.retry")}
            </Button>
          </div>
        )}

        {/* Assigned shipments */}
        <section className="rounded-2xl border border-border-light bg-bg-card/90 shadow-soft">
          <div className="flex items-center justify-between border-b border-border-light px-5 py-4">
            <div className="flex items-center gap-2.5">
              <div className="flex h-9 w-9 items-center justify-center rounded-lg border border-accent/30 bg-accent/10 text-accent">
                <Package size={16} />
              </div>
              <div>
                <h2 className="font-semibold leading-tight">
                  {t("driver.assigned")}
                </h2>
                <p className="text-xs text-text-muted">{t("driver.pickOne")}</p>
              </div>
            </div>
            <span className="text-xs font-medium text-text-muted">
              {shipments.length} {t("driver.activeCount")}
            </span>
          </div>

          <div className="p-4">
            {loading ? (
              <div className="h-20 animate-pulse rounded-lg bg-bg-secondary" />
            ) : shipments.length === 0 ? (
              <div className="flex flex-col items-center justify-center py-10 text-center">
                <div className="flex h-12 w-12 items-center justify-center rounded-full border border-border-light bg-bg-secondary/60 text-text-muted">
                  <Package size={20} />
                </div>
                <p className="mt-3 text-sm text-text-muted">
                  {t("driver.noActive")}
                </p>
              </div>
            ) : (
              <div className="space-y-2">
                {shipments.map((s) => {
                  const active = selectedId === s.id;
                  return (
                    <button
                      key={s.id}
                      type="button"
                      onClick={() => setSelectedId(s.id)}
                      className={[
                        "w-full text-left p-3 rounded-xl border transition-all",
                        active
                          ? "border-accent/50 bg-accent/5 shadow-[inset_0_0_0_1px_rgb(var(--accent)/0.35)]"
                          : "border-border-light hover:border-border-primary hover:bg-bg-secondary/50",
                      ].join(" ")}
                    >
                      <div className="flex items-center justify-between gap-2">
                        <div className="font-mono text-sm font-semibold">
                          {s.tracking_number}
                        </div>
                        <Badge status={s.status}>
                          {getStatusLabel(s.status, language)}
                        </Badge>
                      </div>
                      <div className="mt-1.5 flex items-center gap-1 text-xs text-text-secondary truncate">
                        <MapPin
                          size={12}
                          className="shrink-0 text-text-muted"
                        />
                        <span className="truncate">
                          {s.origin.city || s.origin.address}
                        </span>
                        <span className="text-text-muted">
                          {language === "ar" ? "←" : "→"}
                        </span>
                        <span className="truncate">
                          {s.destination.city || s.destination.address}
                        </span>
                      </div>
                    </button>
                  );
                })}
              </div>
            )}
          </div>
        </section>

        {selected && (
          <>
            {/* GPS Broadcast */}
            <section className="rounded-2xl border border-border-light bg-bg-card/90 shadow-soft">
              <div className="flex items-center justify-between border-b border-border-light px-5 py-4">
                <div className="flex items-center gap-2.5">
                  <div className="flex h-9 w-9 items-center justify-center rounded-lg border border-status-info/30 bg-status-info/10 text-status-info">
                    <Navigation size={16} />
                  </div>
                  <div>
                    <h2 className="font-semibold leading-tight">
                      {t("driver.gps.title")}
                    </h2>
                    <p className="text-xs text-text-muted">
                      {t("driver.gps.desc")}
                    </p>
                  </div>
                </div>
                <span
                  className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-xs font-medium ${
                    isBroadcasting
                      ? "bg-status-success/15 text-status-success"
                      : "bg-bg-secondary/60 text-text-muted"
                  }`}
                >
                  <span
                    className={`h-1.5 w-1.5 rounded-full ${
                      isBroadcasting
                        ? "bg-status-success animate-pulse"
                        : "bg-text-muted"
                    }`}
                  />
                  {isBroadcasting
                    ? t("driver.broadcasting")
                    : t("driver.offline")}
                </span>
              </div>

              <div className="p-5">
                {coords && (
                  <div className="mb-4 grid grid-cols-2 gap-2.5">
                    <InfoBox
                      label={t("driver.lat")}
                      value={coords.lat.toFixed(5)}
                    />
                    <InfoBox
                      label={t("driver.lng")}
                      value={coords.lng.toFixed(5)}
                    />
                    <InfoBox
                      label={t("driver.speed")}
                      value={
                        coords.speed != null
                          ? `${Math.round(coords.speed * 3.6)} ${t("km_per_h")}`
                          : "—"
                      }
                    />
                    <InfoBox
                      label={t("driver.accuracy")}
                      value={
                        coords.accuracy != null
                          ? `${Math.round(coords.accuracy)} ${t("meters")}`
                          : "—"
                      }
                    />
                  </div>
                )}

                {sendError && (
                  <div className="mb-3 rounded-lg border border-status-danger/30 bg-status-danger/10 px-3 py-2 text-xs text-status-danger">
                    {sendError}
                  </div>
                )}

                {lastSentAt && (
                  <div className="mb-3 text-xs text-text-muted">
                    {t("driver.lastUpdate")}{" "}
                    {lastSentAt.toLocaleTimeString(
                      language === "en" ? "en-US" : "ar-SY",
                    )}
                  </div>
                )}

                {!isBroadcasting ? (
                  <Button
                    onClick={startBroadcast}
                    className="w-full"
                    size="lg"
                    variant="accent"
                  >
                    <Play size={16} /> {t("driver.start")}
                  </Button>
                ) : (
                  <Button
                    onClick={stopBroadcast}
                    variant="secondary"
                    className="w-full"
                    size="lg"
                  >
                    <Square size={16} /> {t("driver.stop")}
                  </Button>
                )}
              </div>
            </section>

            {/* Status transitions */}
            <section className="rounded-2xl border border-border-light bg-bg-card/90 shadow-soft">
              <div className="flex items-center gap-2.5 border-b border-border-light px-5 py-4">
                <div className="flex h-9 w-9 items-center justify-center rounded-lg border border-status-success/30 bg-status-success/10 text-status-success">
                  <CheckCircle2 size={16} />
                </div>
                <div>
                  <h2 className="font-semibold leading-tight">
                    {t("driver.updateStatus")}
                  </h2>
                  <p className="text-xs text-text-muted">
                    {t("driver.transitions")}{" "}
                    <span className="font-mono text-accent">
                      {selected.tracking_number}
                    </span>
                  </p>
                </div>
              </div>

              <div className="p-5">
                <div className="flex flex-wrap gap-2">
                  {statusFlow(selected.status).length === 0 && (
                    <p className="text-sm text-text-muted">
                      {t("driver.noTransitions")}
                    </p>
                  )}
                  {statusFlow(selected.status).map((next) => (
                    <Button
                      key={next}
                      variant={
                        next === "cancelled"
                          ? "secondary"
                          : next === "delivered"
                            ? "accent"
                            : "primary"
                      }
                      onClick={() => updateStatus(next)}
                    >
                      {getStatusLabel(next, language)}
                    </Button>
                  ))}
                </div>
              </div>
            </section>
          </>
        )}
      </main>
    </div>
  );
}

function InfoBox({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-lg border border-border-light bg-bg-secondary/60 p-3">
      <div className="text-[10px] uppercase tracking-wider text-text-muted font-medium">
        {label}
      </div>
      <div className="mt-0.5 font-mono text-sm font-semibold text-text-primary">
        {value}
      </div>
    </div>
  );
}

function StatBlock({
  icon: Icon,
  label,
  value,
  suffix,
  tone = "neutral",
}: {
  icon: LucideIcon;
  label: string;
  value: string;
  suffix?: string;
  tone?: "neutral" | "success";
}) {
  const color =
    tone === "success" ? "text-status-success" : "text-text-primary";
  return (
    <div className="rounded-xl border border-border-light bg-bg-card/80 px-3 py-2.5">
      <div className="flex items-center gap-1.5 text-[10px] uppercase tracking-wider text-text-muted">
        <Icon size={11} />
        {label}
      </div>
      <div className={`mt-0.5 font-mono text-base font-bold ${color}`}>
        {value}
        {suffix && (
          <span className="ml-1 text-[10px] font-medium text-text-muted">
            {suffix}
          </span>
        )}
      </div>
    </div>
  );
}

export default function DriverPage() {
  return (
    <ProtectedRoute allowedRoles={["driver"]}>
      <DriverContent />
    </ProtectedRoute>
  );
}
