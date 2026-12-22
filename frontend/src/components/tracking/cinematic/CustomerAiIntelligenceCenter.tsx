"use client";

/**
 * Customer-facing AI tracking panel — journey timeline, map, simulated GPS, delivery outlook.
 */

import dynamic from "next/dynamic";
import { motion } from "framer-motion";
import { Clock, MapPin, Navigation, Sparkles } from "lucide-react";
import { useMemo } from "react";
import { Badge } from "@/components/ui/Badge";
import { useLanguage } from "@/context/LanguageContext";
import {
  buildCustomerInsightBullets,
  computeAiConfidence,
  computeArrivalPrediction,
  computeDeliveryOutlook,
  confidenceTier,
  journeyProgressIndex,
  JOURNEY_STEPS,
  tierGlowColor,
} from "@/lib/customerTrackingPresentation";
import { formatDate, getStatusLabel } from "@/lib/utils";
import { useSimulatedShipmentLocation } from "@/hooks/useSimulatedShipmentLocation";
import type { Location, Shipment, TrackingEvent } from "@/types/index";
import type { PublicDeliveryInsight } from "@/types/publicTracking";

const ShipmentRouteMap = dynamic(
  () =>
    import("@/components/maps/ShipmentRouteMap").then(
      (m) => m.ShipmentRouteMap,
    ),
  {
    ssr: false,
    loading: () => (
      <div className="absolute inset-0 flex items-center justify-center bg-bg-secondary/30">
        <div className="h-12 w-12 rounded-full border-2 border-accent/40 border-t-accent animate-spin" />
      </div>
    ),
  },
);

function GlassCard({
  children,
  className = "",
  delay = 0,
}: {
  children: React.ReactNode;
  className?: string;
  delay?: number;
}) {
  return (
    <motion.div
      initial={{ opacity: 0, y: 18, scale: 0.97 }}
      animate={{ opacity: 1, y: 0, scale: 1 }}
      transition={{ type: "spring", stiffness: 260, damping: 24, delay }}
      className={`rounded-2xl border border-white/10 bg-bg-card/55 backdrop-blur-xl shadow-[0_20px_60px_-24px_rgba(0,0,0,0.55)] ${className}`}
    >
      {children}
    </motion.div>
  );
}

function ConfidenceRing({
  value,
  tier,
}: {
  value: number;
  tier: "high" | "medium" | "low";
}) {
  const color = tierGlowColor(tier);
  const r = 44;
  const c = 2 * Math.PI * r;
  const offset = c - (value / 100) * c;

  return (
    <div className="relative h-28 w-28">
      <svg
        className="h-full w-full -rotate-90"
        viewBox="0 0 100 100"
        aria-hidden
      >
        <circle
          cx="50"
          cy="50"
          r={r}
          fill="none"
          stroke="currentColor"
          className="text-border-light/40"
          strokeWidth="6"
        />
        <circle
          cx="50"
          cy="50"
          r={r}
          fill="none"
          stroke={color}
          strokeWidth="6"
          strokeLinecap="round"
          strokeDasharray={c}
          strokeDashoffset={offset}
          style={{
            filter: `drop-shadow(0 0 8px ${color})`,
            transition: "stroke-dashoffset 1s ease",
          }}
        />
      </svg>
      <div className="absolute inset-0 flex flex-col items-center justify-center">
        <span className="text-2xl font-bold text-text-primary">{value}%</span>
      </div>
    </div>
  );
}

interface CustomerAiIntelligenceCenterProps {
  shipment: Shipment;
  insight: PublicDeliveryInsight | null;
  currentLocation: Location | null;
  events: TrackingEvent[];
  carrierLabel?: string | null;
}

export function CustomerAiIntelligenceCenter({
  shipment,
  insight,
  currentLocation,
  events,
  carrierLabel,
}: CustomerAiIntelligenceCenterProps) {
  const { t, language } = useLanguage();
  const locale = language === "en" ? "en-US" : "ar-SY";

  const confidence = computeAiConfidence(insight);
  const tier = confidenceTier(confidence);
  const outlook = computeDeliveryOutlook(insight);
  const prediction = computeArrivalPrediction(insight);
  const bullets = buildCustomerInsightBullets(insight, t);
  const progressIdx = journeyProgressIndex(shipment.status);

  const outlookLabel =
    outlook === "on_schedule"
      ? t("track.cinematic.outlook.onSchedule")
      : outlook === "minor_delay"
        ? t("track.cinematic.outlook.minor")
        : outlook === "moderate_delay"
          ? t("track.cinematic.outlook.moderate")
          : t("track.cinematic.outlook.high");

  const predictionLabel =
    prediction.kind === "early"
      ? t("track.cinematic.prediction.early")
      : prediction.kind === "on_time"
        ? t("track.cinematic.prediction.onTime")
        : t("track.cinematic.prediction.late");

  const etaFormatted = useMemo(() => {
    if (!shipment.estimated_delivery) return "—";
    const d = new Date(shipment.estimated_delivery);
    if (Number.isNaN(d.getTime())) return "—";
    const now = new Date();
    const dayDiff = Math.floor(
      (d.setHours(0, 0, 0, 0) - now.setHours(0, 0, 0, 0)) / 86400000,
    );
    const dayPart =
      dayDiff === 0
        ? t("track.cinematic.eta.today")
        : dayDiff === 1
          ? t("track.cinematic.eta.tomorrow")
          : formatDate(shipment.estimated_delivery, "short", language);
    const timePart = new Intl.DateTimeFormat(locale, {
      hour: "2-digit",
      minute: "2-digit",
    }).format(new Date(shipment.estimated_delivery));
    return `${dayPart}\n${timePart}`;
  }, [shipment.estimated_delivery, language, locale, t]);

  const mapEvents = useMemo(
    () =>
      [...events].sort(
        (a, b) =>
          new Date(a.event_time || a.created_at).getTime() -
          new Date(b.event_time || b.created_at).getTime(),
      ),
    [events],
  );

  const { displayLocation, isSimulated, routeProgress } =
    useSimulatedShipmentLocation({
      enabled: true,
      resetKey: shipment.tracking_number,
      status: shipment.status,
      origin: shipment.origin,
      destination: shipment.destination,
      estimatedDelivery: shipment.estimated_delivery,
      apiLocation: currentLocation,
    });

  return (
    <div className="space-y-5">
      <div className="relative overflow-hidden rounded-3xl border border-border-light/80 bg-gradient-to-b from-bg-secondary/90 via-bg-primary to-bg-primary min-h-[520px] lg:min-h-[560px]">
        <div
          aria-hidden
          className="pointer-events-none absolute inset-0 bg-[radial-gradient(ellipse_at_30%_20%,rgba(52,211,153,0.14),transparent_50%)]"
        />
        <div className="relative z-10 p-4 sm:p-6 lg:p-8">
          <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
            <div>
              <p className="text-[11px] uppercase tracking-[0.2em] text-accent font-semibold flex items-center gap-1.5">
                <Sparkles size={14} aria-hidden />
                {t("track.cinematic.centerTitle")}
              </p>
              {carrierLabel ? (
                <p className="text-xs text-text-muted mt-1">
                  {t("track.carrier")}: {carrierLabel}
                </p>
              ) : null}
            </div>
            <Badge status={shipment.status}>
              {getStatusLabel(shipment.status, language)}
            </Badge>
          </div>

          <div className="grid grid-cols-1 xl:grid-cols-[minmax(0,1fr)_min(100%,20rem)] 2xl:grid-cols-[minmax(0,1fr)_22rem] gap-4 xl:gap-5 items-stretch">
            <div className="relative min-h-[min(52vh,400px)] xl:min-h-[400px] rounded-2xl border border-white/5 overflow-hidden">
              <ShipmentRouteMap
                origin={shipment.origin}
                destination={shipment.destination}
                currentLocation={displayLocation}
                events={isSimulated ? [] : mapEvents}
                routeProgress={routeProgress}
                className="absolute inset-0 h-full min-h-[min(52vh,400px)] xl:min-h-[400px]"
              />
            </div>

            <div className="flex flex-col gap-3">
              <GlassCard delay={0.05} className="p-4 sm:p-5">
                <p className="text-[10px] uppercase tracking-wider text-text-muted mb-1">
                  {t("track.cinematic.eta.label")}
                </p>
                <p className="text-sm text-text-secondary whitespace-pre-line leading-snug font-medium">
                  {etaFormatted}
                </p>
                <p className="mt-3 text-xs font-semibold text-accent">
                  {outlookLabel}
                </p>
              </GlassCard>

              <GlassCard
                delay={0.12}
                className="p-4 sm:p-5 flex items-center gap-4"
              >
                <ConfidenceRing value={confidence} tier={tier} />
                <div className="min-w-0 flex-1">
                  <p className="text-[10px] uppercase tracking-wider text-text-muted">
                    {t("track.cinematic.confidence")}
                  </p>
                  <p className="text-sm text-text-secondary mt-1 leading-relaxed">
                    {t("track.cinematic.confidenceHint")}
                  </p>
                </div>
              </GlassCard>

              <GlassCard delay={0.18} className="p-4 sm:p-5">
                <p className="text-[10px] uppercase tracking-wider text-text-muted mb-2">
                  {t("track.cinematic.prediction.title")}
                </p>
                <div className="flex items-end justify-between gap-3">
                  <p className="text-sm font-medium text-text-primary leading-snug">
                    {predictionLabel}
                  </p>
                  <span
                    className="text-3xl font-bold tabular-nums"
                    style={{ color: tierGlowColor(tier) }}
                  >
                    {prediction.score}%
                  </span>
                </div>
              </GlassCard>
            </div>
          </div>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <GlassCard className="lg:col-span-2 p-5 sm:p-6" delay={0.08}>
          <h3 className="text-sm font-semibold mb-3">
            {t("track.cinematic.aiSummary")}
          </h3>
          <ul className="space-y-2.5">
            {bullets.map((line, i) => (
              <motion.li
                key={i}
                initial={{ opacity: 0, x: language === "ar" ? 8 : -8 }}
                animate={{ opacity: 1, x: 0 }}
                transition={{ delay: 0.15 + i * 0.06 }}
                className="flex gap-2 text-sm text-text-secondary leading-relaxed"
              >
                <span
                  className="mt-2 h-1.5 w-1.5 shrink-0 rounded-full bg-accent"
                  aria-hidden
                />
                <span>{line}</span>
              </motion.li>
            ))}
          </ul>
        </GlassCard>

        <GlassCard className="p-5 space-y-3" delay={0.14}>
          <InfoRow
            icon={MapPin}
            label={t("track.origin")}
            value={shipment.origin.city || shipment.origin.address || "—"}
          />
          <InfoRow
            icon={Navigation}
            label={t("track.destination")}
            value={
              shipment.destination.city || shipment.destination.address || "—"
            }
          />
          <InfoRow
            icon={Clock}
            label={t("track.eta")}
            value={etaFormatted.replace("\n", " · ")}
          />
        </GlassCard>
      </div>

      <GlassCard className="p-5 sm:p-6 overflow-x-auto" delay={0.2}>
        <h3 className="text-sm font-semibold mb-5">
          {t("track.cinematic.journey")}
        </h3>
        <div className="flex min-w-[640px] items-center justify-between gap-2 relative">
          <div
            aria-hidden
            className="absolute left-4 right-4 top-[18px] h-0.5 bg-border-light/60 rounded-full"
          />
          <motion.div
            aria-hidden
            className="absolute left-4 top-[18px] h-0.5 rounded-full bg-accent"
            initial={{ width: 0 }}
            animate={{
              width: `${Math.min(100, (progressIdx / Math.max(1, JOURNEY_STEPS.length - 1)) * 100)}%`,
            }}
            transition={{ duration: 1.1, ease: [0.22, 1, 0.36, 1] }}
            style={{ maxWidth: "calc(100% - 2rem)" }}
          />
          {JOURNEY_STEPS.map((step, idx) => {
            const done = idx <= progressIdx;
            const active = idx === progressIdx;
            return (
              <div
                key={step.status}
                className="relative z-10 flex flex-col items-center flex-1"
              >
                <motion.div
                  animate={{
                    scale: active ? 1.15 : 1,
                    boxShadow: active
                      ? `0 0 20px ${tierGlowColor(tier)}55`
                      : "0 0 0 transparent",
                  }}
                  className={`h-9 w-9 rounded-full border-2 flex items-center justify-center text-[10px] font-bold ${
                    done
                      ? "border-accent bg-accent/20 text-accent"
                      : "border-border-light bg-bg-secondary text-text-muted"
                  }`}
                >
                  {idx + 1}
                </motion.div>
                <span
                  className={`mt-2 text-[10px] text-center max-w-[88px] leading-tight ${
                    done ? "text-text-primary font-medium" : "text-text-muted"
                  }`}
                >
                  {t(step.key)}
                </span>
              </div>
            );
          })}
        </div>
      </GlassCard>

      {events.length > 0 ? (
        <GlassCard className="p-5" delay={0.24}>
          <h3 className="text-sm font-semibold mb-4">{t("track.timeline")}</h3>
          <ol className="space-y-3 max-h-[280px] overflow-y-auto pe-1">
            {[...events]
              .sort(
                (a, b) =>
                  new Date(b.event_time || b.created_at).getTime() -
                  new Date(a.event_time || a.created_at).getTime(),
              )
              .slice(0, 8)
              .map((ev, idx) => (
                <li
                  key={`${ev.id}-${idx}`}
                  className="flex flex-wrap items-center gap-2 text-sm border-b border-border-light/50 pb-3 last:border-0"
                >
                  <Badge status={ev.status}>
                    {getStatusLabel(ev.status, language)}
                  </Badge>
                  <span className="text-xs text-text-muted">
                    {formatDate(
                      ev.event_time || ev.created_at,
                      "long",
                      language,
                    )}
                  </span>
                  <span className="text-xs text-text-secondary truncate max-w-full">
                    {ev.location?.city ||
                      ev.location?.address ||
                      t("track.locationUpdate")}
                  </span>
                </li>
              ))}
          </ol>
        </GlassCard>
      ) : null}
    </div>
  );
}

function InfoRow({
  icon: Icon,
  label,
  value,
}: {
  icon: typeof MapPin;
  label: string;
  value: string;
}) {
  return (
    <div className="flex gap-2 text-sm">
      <Icon size={15} className="text-accent shrink-0 mt-0.5" aria-hidden />
      <div className="min-w-0">
        <p className="text-[10px] text-text-muted uppercase tracking-wide">
          {label}
        </p>
        <p className="text-text-primary font-medium truncate">{value}</p>
      </div>
    </div>
  );
}
