"use client";

import Link from "next/link";
import dynamic from "next/dynamic";
import { useParams, useRouter } from "next/navigation";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  ArrowLeft,
  ArrowRight,
  CheckCircle2,
  ClipboardCheck,
  ExternalLink,
  History,
  Mail,
  MapPin,
  MessageCircle,
  Package,
  QrCode,
  Truck,
  UserCircle2,
} from "lucide-react";

const ShipmentRouteMap = dynamic(
  () =>
    import("@/components/maps/ShipmentRouteMap").then(
      (mod) => mod.ShipmentRouteMap,
    ),
  {
    ssr: false,
    loading: () => (
      <div className="h-full w-full bg-bg-secondary animate-pulse" />
    ),
  },
);
import { Badge } from "@/components/ui/Badge";
import { AiRiskFactorsList } from "@/components/ai/AiRiskFactorsList";
import { ShipmentAiTrackingTimeline } from "@/components/ai/ShipmentAiTrackingTimeline";
import { Button } from "@/components/ui/Button";
import { ConfirmDialog } from "@/components/ui/ConfirmDialog";
import { Card } from "@/components/ui/Card";
import { Input } from "@/components/ui/Input";
import { Textarea } from "@/components/ui/Textarea";
import { PageHeader } from "@/components/ui/PageHeader";
import { StatPill } from "@/components/ui/StatPill";
import { useAuth } from "@/context/AuthContext";
import { useLanguage } from "@/context/LanguageContext";
import { apiClient } from "@/lib/api";
import { formatShipmentMoney } from "@/lib/pricingDisplay";
import {
  apiErrorFromUnknown,
  formatDate,
  getRelativeTime,
  getStatusLabel,
} from "@/lib/utils";
import { sanitizeErrorTextForUser } from "@/lib/api/errors";
import {
  isValidEmail,
  isValidPhoneE164,
  trimValue,
} from "@/lib/formValidation";
import type { AIAnalysisRecord } from "@/types/ai";
import type { Shipment, ShipmentStatus, TrackingEvent } from "@/types/index";
import { BACKEND_SHIPMENT_STATUS_TRANSITIONS } from "@/lib/shipmentStatusMachine";
import {
  canAssignDriverInUi,
  canManageShipmentCommsInUi,
  canUpdateShipmentStatusInUi,
  canViewShipmentInternalIds,
  canViewShipmentPricingOnDetail,
} from "@/lib/shipmentPermissions";
import { getShipmentWarehouseLabel } from "@/lib/shipmentWarehouse";
import { canViewShipmentHistory } from "@/lib/auditPermissions";

interface Member {
  id: string;
  full_name: string;
  email: string;
  role: string;
}

export default function ShipmentDetailPage() {
  const params = useParams<{ id: string }>();
  const router = useRouter();
  const { user } = useAuth();
  const { t, language } = useLanguage();

  const [shipment, setShipment] = useState<Shipment | null>(null);
  const [events, setEvents] = useState<TrackingEvent[]>([]);
  const [aiAnalyses, setAiAnalyses] = useState<AIAnalysisRecord[]>([]);
  const [aiAnalysesLoading, setAiAnalysesLoading] = useState(true);
  const [drivers, setDrivers] = useState<Member[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [updating, setUpdating] = useState<string | null>(null);
  const [statusNote, setStatusNote] = useState("");
  const [qrObjectUrl, setQrObjectUrl] = useState<string | null>(null);
  const [notifyMsg, setNotifyMsg] = useState<string | null>(null);
  const [sendingNotify, setSendingNotify] = useState<string | null>(null);
  const [notifEmail, setNotifEmail] = useState("");
  const [notifPhone, setNotifPhone] = useState("");
  const [mobilePref, setMobilePref] = useState<"auto" | "whatsapp" | "sms">(
    "auto",
  );
  const [notifyOnLoc, setNotifyOnLoc] = useState(true);
  const [savingContact, setSavingContact] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);
  const [publicToast, setPublicToast] = useState<string | null>(null);
  const [contactErrors, setContactErrors] = useState<Record<string, string>>(
    {},
  );
  const [confirmCancelOpen, setConfirmCancelOpen] = useState(false);

  const weightUnit = language === "en" ? "kg" : "كغ";
  const routeArrow = language === "ar" ? "←" : "→";
  const BackArrow = language === "ar" ? ArrowRight : ArrowLeft;
  const canManageComms = canManageShipmentCommsInUi(user);
  const canAssign = canAssignDriverInUi(user);
  const canChangeStatus = canUpdateShipmentStatusInUi(user);
  const showInternalIds = canViewShipmentInternalIds(user);
  const showPricing = canViewShipmentPricingOnDetail(user);

  const load = useCallback(async () => {
    if (!params?.id) return;
    setLoading(true);
    setError(null);
    try {
      const needDriverDirectory = canAssign;
      setAiAnalysesLoading(true);
      const [ship, hist, driverList, aiResult] = await Promise.all([
        apiClient.getShipment(params.id),
        apiClient.getShipmentTracking(params.id).catch(() => []),
        needDriverDirectory
          ? apiClient.listTenantMembers("driver").catch(() => [])
          : Promise.resolve([]),
        apiClient.listShipmentAiAnalyses(params.id).catch(() => ({
          items: [],
          total: 0,
        })),
      ]);
      setShipment(ship);
      setEvents(hist || []);
      setDrivers(driverList || []);
      setAiAnalyses(aiResult.items || []);
    } catch (err: unknown) {
      setError(apiErrorFromUnknown(err, t("detail.loadFailed")));
    } finally {
      setLoading(false);
      setAiAnalysesLoading(false);
    }
  }, [params?.id, canAssign, t]);

  useEffect(() => {
    load();
  }, [load]);

  useEffect(() => {
    if (!shipment) return;
    setNotifEmail(shipment.notification_email || "");
    setNotifPhone(shipment.notification_phone_e164 || "");
    const p = shipment.mobile_notify_preference as
      | "auto"
      | "whatsapp"
      | "sms"
      | null
      | undefined;
    setMobilePref(p === "whatsapp" || p === "sms" || p === "auto" ? p : "auto");
    setNotifyOnLoc(shipment.notify_on_location_updates !== false);
  }, [shipment]);

  const qrRevokeRef = useRef<(() => void) | null>(null);
  useEffect(() => {
    qrRevokeRef.current?.();
    qrRevokeRef.current = null;
    if (!canManageComms || !shipment?.id) {
      setQrObjectUrl(null);
      return;
    }
    const sid = shipment.id;
    let cancelled = false;
    apiClient
      .getShipmentTrackingQrBlob(sid)
      .then((blob) => {
        if (cancelled) return;
        const u = URL.createObjectURL(blob);
        setQrObjectUrl(u);
        qrRevokeRef.current = () => URL.revokeObjectURL(u);
      })
      .catch(() => setQrObjectUrl(null));
    return () => {
      cancelled = true;
      qrRevokeRef.current?.();
      qrRevokeRef.current = null;
    };
  }, [canManageComms, shipment?.id]);

  const publicTrackingUrl = useMemo(() => {
    if (typeof window === "undefined" || !shipment) return "";
    return `${window.location.origin}/tracking/${encodeURIComponent(shipment.tracking_number)}`;
  }, [shipment]);

  async function handleNotify(mode: "email" | "mobile" | "both") {
    if (!shipment) return;
    setSendingNotify(mode);
    setNotifyMsg(null);
    try {
      const r = await apiClient.notifyShipmentTracking(shipment.id, {
        send_email: mode === "email" || mode === "both",
        send_mobile: mode === "mobile" || mode === "both",
      });
      const warns = (r.warnings as string[]) || [];
      const safeWarns = warns
        .map((w) => sanitizeErrorTextForUser(String(w)))
        .filter(Boolean);
      setNotifyMsg(
        safeWarns.length > 0
          ? `${t("detail.notifyPartial")}: ${safeWarns.join(" · ")}`
          : t("detail.notifyOk"),
      );
    } catch (err: unknown) {
      setNotifyMsg(apiErrorFromUnknown(err, t("detail.notifyFailed")));
    } finally {
      setSendingNotify(null);
    }
  }

  function copyPublicLink() {
    if (!publicTrackingUrl) return;
    void navigator.clipboard.writeText(publicTrackingUrl);
    setPublicToast(t("detail.linkCopied"));
    setTimeout(() => setPublicToast(null), 4000);
  }

  function downloadQrPng() {
    if (!qrObjectUrl || !shipment) return;
    const a = document.createElement("a");
    a.href = qrObjectUrl;
    a.download = `qr-${shipment.tracking_number}.png`;
    a.click();
  }

  async function saveCustomerContact() {
    if (!shipment) return;
    const next: Record<string, string> = {};
    const email = trimValue(notifEmail);
    const phone = trimValue(notifPhone);
    if (email && !isValidEmail(email)) {
      next.email = t("validation.email");
    }
    if (phone && !isValidPhoneE164(phone)) {
      next.phone = t("validation.phoneE164");
    }
    if (Object.keys(next).length > 0) {
      setContactErrors(next);
      return;
    }
    setContactErrors({});
    setSavingContact(true);
    setNotifyMsg(null);
    try {
      const updated = await apiClient.updateShipment(shipment.id, {
        notification_email: email || null,
        notification_phone_e164: phone || null,
        mobile_notify_preference: mobilePref,
        notify_on_location_updates: notifyOnLoc,
      });
      setShipment(updated);
      setNotifyMsg(t("detail.contactSaved"));
    } catch (err: unknown) {
      setNotifyMsg(apiErrorFromUnknown(err, t("detail.updateFailed")));
    } finally {
      setSavingContact(false);
    }
  }

  const nextStatuses = useMemo(
    () =>
      shipment ? BACKEND_SHIPMENT_STATUS_TRANSITIONS[shipment.status] : [],
    [shipment],
  );

  async function applyStatus(newStatus: ShipmentStatus) {
    if (!shipment) return;
    setActionError(null);
    setUpdating(newStatus);
    try {
      const updated = await apiClient.updateShipmentStatus(
        shipment.id,
        newStatus,
        statusNote || undefined,
      );
      setShipment(updated);
      setStatusNote("");
      setConfirmCancelOpen(false);
      await load();
    } catch (err: unknown) {
      setActionError(apiErrorFromUnknown(err, t("detail.updateFailed")));
    } finally {
      setUpdating(null);
    }
  }

  function handleStatus(newStatus: ShipmentStatus) {
    if (!shipment) return;
    if (newStatus === "cancelled") {
      setConfirmCancelOpen(true);
      return;
    }
    void applyStatus(newStatus);
  }

  async function handleAssignDriver(driverId: string) {
    if (!shipment || !driverId) return;
    if (driverId === shipment.driver_id) return;
    setActionError(null);
    setUpdating("driver");
    try {
      const updated = await apiClient.assignDriver(shipment.id, driverId);
      setShipment(updated);
    } catch (err: unknown) {
      setActionError(apiErrorFromUnknown(err, t("detail.assignFailed")));
    } finally {
      setUpdating(null);
    }
  }

  if (loading) {
    return (
      <div className="flex items-center justify-center min-h-[60vh] text-text-muted">
        {t("common.loadingShipment")}
      </div>
    );
  }

  if (error || !shipment) {
    return (
      <div className="space-y-4">
        <Button variant="ghost" size="sm" onClick={() => router.back()}>
          <BackArrow size={16} />
          {t("common.back")}
        </Button>
        <Card className="text-center py-10 space-y-4">
          <p className="text-status-danger">{error || t("detail.notFound")}</p>
          {error && (
            <Button variant="secondary" size="sm" onClick={() => void load()}>
              {t("shipments.retry")}
            </Button>
          )}
        </Card>
      </div>
    );
  }

  const riskPct = Math.round((shipment.ai_risk_score || 0) * 100);
  const delayPct = Math.round((shipment.ai_delay_probability || 0) * 100);

  return (
    <div className="mx-auto max-w-[1400px] space-y-6">
      <Link
        href="/dashboard/shipments"
        className="inline-flex items-center gap-2 text-sm text-text-muted hover:text-accent transition-colors"
      >
        <BackArrow size={14} />
        {t("common.backToAllShipments")}
      </Link>

      <PageHeader
        eyebrow={shipment.tracking_number}
        eyebrowIcon={Package}
        title={shipment.description || t("track.details")}
        description={`${t("detail.lastUpdated")} ${getRelativeTime(shipment.updated_at)} · ${shipment.origin?.city || t("track.origin")} ${routeArrow} ${shipment.destination?.city || t("track.destination")}`}
        meta={
          <>
            <StatPill
              label={t("common.status")}
              value={getStatusLabel(shipment.status, language)}
              tone={
                shipment.status === "delivered"
                  ? "success"
                  : shipment.status === "delayed"
                    ? "warning"
                    : shipment.status === "cancelled"
                      ? "danger"
                      : "info"
              }
            />
            {shipment.is_urgent && (
              <StatPill
                label={t("common.urgent")}
                value={t("common.yes")}
                tone="warning"
              />
            )}
            <StatPill
              label={t("track.aiRisk")}
              value={`${riskPct}%`}
              tone={
                riskPct > 60 ? "warning" : riskPct > 30 ? "info" : "success"
              }
            />
          </>
        }
      />

      {canViewShipmentHistory(user) ? (
        <div className="flex justify-end">
          <Link href={`/dashboard/shipments/${shipment.id}/history`}>
            <Button variant="outline" size="sm">
              <History className="h-4 w-4 me-1" />
              {t("audit.timeline.open")}
            </Button>
          </Link>
        </div>
      ) : null}

      {actionError && (
        <div className="rounded-xl border border-status-danger/30 bg-status-danger/10 px-4 py-3 text-sm text-status-danger flex flex-wrap items-center justify-between gap-3">
          <span>{actionError}</span>
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={() => setActionError(null)}
          >
            {t("common.close")}
          </Button>
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 space-y-6">
          <Card className="p-0 overflow-hidden">
            <ShipmentRouteMap
              origin={shipment.origin}
              destination={shipment.destination}
              currentLocation={shipment.current_location || null}
              events={events}
              className="h-[360px] w-full"
            />
          </Card>

          <ShipmentAiTrackingTimeline
            events={events}
            analyses={aiAnalyses}
            analysesLoading={aiAnalysesLoading}
          />
        </div>

        <div className="space-y-6">
          <Card>
            <h3 className="font-semibold mb-3">{t("detail.riskAssess")}</h3>
            <div className="space-y-3">
              <Meter
                label={t("detail.overallRisk")}
                value={riskPct}
                tone={
                  riskPct < 35 ? "success" : riskPct < 70 ? "warning" : "danger"
                }
              />
              <Meter
                label={t("track.delayProb")}
                value={delayPct}
                tone={
                  delayPct < 30
                    ? "success"
                    : delayPct < 60
                      ? "warning"
                      : "danger"
                }
              />
            </div>
            <div className="mt-4 pt-3 border-t border-border-light">
              <AiRiskFactorsList
                factors={shipment.ai_risk_factors}
                title={t("detail.riskFactors")}
              />
            </div>
          </Card>

          {canManageComms && (
            <Card className="space-y-3">
              <h3 className="font-semibold flex items-center gap-2">
                <Mail size={16} className="text-accent" />
                {t("detail.customerContact")}
              </h3>
              <p className="text-xs text-text-muted">
                {t("landing.track.hint")}
              </p>
              <div className="space-y-2">
                <div className="block text-xs text-text-muted">
                  <Input
                    type="email"
                    className="mt-1"
                    value={notifEmail}
                    disabled={savingContact}
                    placeholder={t("detail.notificationEmail")}
                    onChange={(e) => {
                      setNotifEmail(e.target.value);
                      if (contactErrors.email) {
                        setContactErrors((prev) => {
                          const next = { ...prev };
                          delete next.email;
                          return next;
                        });
                      }
                    }}
                  />
                  {contactErrors.email ? (
                    <span className="mt-1 block text-xs text-status-danger">
                      {contactErrors.email}
                    </span>
                  ) : null}
                </div>
                <div className="block text-xs text-text-muted">
                  <Input
                    className="mt-1 font-mono"
                    value={notifPhone}
                    disabled={savingContact}
                    placeholder={t("detail.notificationPhone")}
                    onChange={(e) => {
                      setNotifPhone(e.target.value);
                      if (contactErrors.phone) {
                        setContactErrors((prev) => {
                          const next = { ...prev };
                          delete next.phone;
                          return next;
                        });
                      }
                    }}
                  />
                  {contactErrors.phone ? (
                    <span className="mt-1 block text-xs text-status-danger">
                      {contactErrors.phone}
                    </span>
                  ) : (
                    <span className="mt-1 block text-xs text-text-muted">
                      {t("validation.phoneE164")}
                    </span>
                  )}
                </div>
                <label className="block text-xs text-text-muted">
                  {t("detail.mobilePref")}
                  <select
                    value={mobilePref}
                    onChange={(e) =>
                      setMobilePref(
                        e.target.value as "auto" | "whatsapp" | "sms",
                      )
                    }
                    className="mt-1 w-full px-3 py-2 rounded-lg bg-bg-secondary border border-border-light text-sm"
                  >
                    <option value="auto">{t("detail.mobilePref.auto")}</option>
                    <option value="whatsapp">
                      {t("detail.mobilePref.whatsapp")}
                    </option>
                    <option value="sms">{t("detail.mobilePref.sms")}</option>
                  </select>
                </label>
                <label className="flex items-center gap-2 text-xs text-text-secondary cursor-pointer">
                  <input
                    type="checkbox"
                    checked={notifyOnLoc}
                    onChange={(e) => setNotifyOnLoc(e.target.checked)}
                    className="rounded border-border-light"
                  />
                  {t("detail.notifyOnLocation")}
                </label>
                <Button
                  type="button"
                  size="sm"
                  variant="secondary"
                  onClick={() => void saveCustomerContact()}
                  disabled={savingContact}
                  isLoading={savingContact}
                >
                  {savingContact ? t("form.saving") : t("detail.saveContact")}
                </Button>
              </div>
            </Card>
          )}

          <Card className="space-y-3">
            <h3 className="font-semibold flex items-center gap-2">
              <Package size={16} className="text-accent" />
              {t("detail.publicTracking")}
            </h3>
            <p className="text-xs text-text-muted">
              {t("detail.publicTrackingHint")}
            </p>
            <p className="text-xs text-text-muted break-all">
              {publicTrackingUrl}
            </p>
            <div className="flex flex-wrap gap-2">
              <Button
                type="button"
                size="sm"
                variant="secondary"
                onClick={copyPublicLink}
              >
                {t("detail.copyLink")}
              </Button>
              <Link
                href={`/tracking/${encodeURIComponent(shipment.tracking_number)}`}
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-sm border border-accent/60 text-accent hover:bg-accent/10"
              >
                {t("detail.openPublic")} <ExternalLink size={14} aria-hidden />
              </Link>
            </div>
            {publicToast && (
              <p className="text-xs text-status-success whitespace-pre-wrap">
                {publicToast}
              </p>
            )}
          </Card>

          {canManageComms && (
            <Card className="space-y-3">
              <h3 className="font-semibold flex items-center gap-2">
                <QrCode size={16} className="text-accent" />
                {t("detail.shareOps")}
              </h3>
              <div className="flex flex-wrap gap-2">
                <Button
                  type="button"
                  size="sm"
                  variant="secondary"
                  onClick={downloadQrPng}
                  disabled={!qrObjectUrl}
                >
                  {t("detail.downloadQr")}
                </Button>
              </div>
              {qrObjectUrl && (
                <div className="flex justify-center p-2 bg-bg-secondary rounded-lg border border-border-light">
                  {/* eslint-disable-next-line @next/next/no-img-element */}
                  <img src={qrObjectUrl} alt="" className="w-36 h-36" />
                </div>
              )}
              <div className="flex flex-wrap gap-2 pt-1">
                <Button
                  type="button"
                  size="sm"
                  onClick={() => void handleNotify("email")}
                  isLoading={sendingNotify === "email"}
                  disabled={!!sendingNotify}
                >
                  <Mail size={14} className="inline mr-1" />
                  {t("detail.sendEmail")}
                </Button>
                <Button
                  type="button"
                  size="sm"
                  variant="secondary"
                  onClick={() => void handleNotify("mobile")}
                  isLoading={sendingNotify === "mobile"}
                  disabled={!!sendingNotify}
                >
                  <MessageCircle size={14} className="inline mr-1" />
                  {t("detail.sendMobile")}
                </Button>
                <Button
                  type="button"
                  size="sm"
                  variant="outline"
                  onClick={() => void handleNotify("both")}
                  isLoading={sendingNotify === "both"}
                  disabled={!!sendingNotify}
                >
                  {t("detail.sendBoth")}
                </Button>
              </div>
              {notifyMsg && (
                <p className="text-xs text-text-secondary whitespace-pre-wrap">
                  {notifyMsg}
                </p>
              )}
            </Card>
          )}

          <Card className="space-y-3">
            <h3 className="font-semibold flex items-center gap-2">
              <MapPin size={16} className="text-accent" />
              {t("detail.route")}
            </h3>
            <DetailRow
              label={t("track.origin")}
              value={shipment.origin?.address}
            />
            <DetailRow
              label={t("detail.originCity")}
              value={shipment.origin?.city || "—"}
            />
            <DetailRow
              label={t("track.destination")}
              value={shipment.destination?.address}
            />
            <DetailRow
              label={t("detail.destCity")}
              value={shipment.destination?.city || "—"}
            />
            <DetailRow
              label={t("detail.warehouse")}
              value={getShipmentWarehouseLabel(shipment, t)}
            />
            <DetailRow
              label={t("track.eta")}
              value={formatDate(shipment.estimated_delivery, "long", language)}
            />
            {shipment.actual_delivery && (
              <DetailRow
                label={t("detail.deliveredAt")}
                value={formatDate(shipment.actual_delivery, "long", language)}
              />
            )}
            <DetailRow
              label={t("track.packageType")}
              value={shipment.package_type}
            />
            <DetailRow
              label={t("track.weight")}
              value={`${shipment.weight_kg} ${weightUnit}`}
            />
            {showPricing && (
              <DetailRow
                label={t("track.totalPrice")}
                value={formatShipmentMoney(
                  shipment.total_price,
                  shipment.currency,
                  language,
                )}
              />
            )}
          </Card>

          {canChangeStatus && (
            <Card className="space-y-3">
              <h3 className="font-semibold flex items-center gap-2">
                <ClipboardCheck size={16} className="text-accent" />
                {t("detail.updateStatus")}
              </h3>
              {nextStatuses.length === 0 ? (
                <p className="text-xs text-text-muted">
                  {shipment.status === "assigned"
                    ? t("detail.assignedStatusNote")
                    : t("detail.terminal")}
                </p>
              ) : (
                <>
                  <Textarea
                    value={statusNote}
                    onChange={(e) => setStatusNote(e.target.value)}
                    placeholder={t("detail.note")}
                    rows={2}
                    className="focus:border-accent"
                  />
                  <div className="grid grid-cols-2 gap-2">
                    {nextStatuses.map((s) => (
                      <Button
                        key={s}
                        size="sm"
                        variant="secondary"
                        isLoading={updating === s}
                        onClick={() => handleStatus(s)}
                      >
                        {s === "delivered" && <CheckCircle2 size={14} />}
                        {getStatusLabel(s, language)}
                      </Button>
                    ))}
                  </div>
                </>
              )}
            </Card>
          )}

          {canAssign && (
            <Card className="space-y-3">
              <h3 className="font-semibold flex items-center gap-2">
                <Truck size={16} className="text-accent" />
                {t("detail.driverAssign")}
              </h3>
              <p className="text-xs text-text-muted">
                {t("detail.currentDriver")}{" "}
                {shipment.driver_id ? (
                  <span className="text-text-primary">
                    {drivers.find((d) => d.id === shipment.driver_id)
                      ?.full_name || shipment.driver_id}
                  </span>
                ) : (
                  t("detail.unassigned")
                )}
              </p>
              <select
                value={shipment.driver_id || ""}
                onChange={(e) =>
                  e.target.value && handleAssignDriver(e.target.value)
                }
                disabled={updating === "driver"}
                className="w-full px-3 py-2 rounded-lg bg-bg-secondary border border-border-light text-sm focus:outline-none focus:border-accent"
              >
                <option value="">{t("detail.selectDriver")}</option>
                {drivers.map((d) => (
                  <option key={d.id} value={d.id}>
                    {d.full_name} · {d.email}
                  </option>
                ))}
              </select>
            </Card>
          )}

          {showInternalIds && (
            <Card className="space-y-2">
              <h3 className="font-semibold flex items-center gap-2">
                <UserCircle2 size={16} className="text-accent" />
                {t("detail.ids")}
              </h3>
              <DetailRow
                label={t("detail.shipmentId")}
                value={shipment.id}
                mono
              />
              <DetailRow
                label={t("detail.customerId")}
                value={shipment.customer_id}
                mono
              />
              {shipment.driver_id && (
                <DetailRow
                  label={t("detail.driverId")}
                  value={shipment.driver_id}
                  mono
                />
              )}
              {shipment.warehouse_id && !shipment.warehouse_name ? (
                <DetailRow
                  label={t("detail.warehouseId")}
                  value={shipment.warehouse_id}
                  mono
                />
              ) : null}
            </Card>
          )}
        </div>
      </div>

      <ConfirmDialog
        open={confirmCancelOpen}
        title={t("confirm.cancelShipment.title")}
        description={t("confirm.cancelShipment.body")}
        confirmLabel={t("common.confirm")}
        loading={updating === "cancelled"}
        onCancel={() => {
          if (updating === "cancelled") return;
          setConfirmCancelOpen(false);
        }}
        onConfirm={() => void applyStatus("cancelled")}
      />
    </div>
  );
}

function DetailRow({
  label,
  value,
  mono,
}: {
  label: string;
  value?: string | number | null;
  mono?: boolean;
}) {
  return (
    <div className="flex justify-between items-start gap-2 text-sm">
      <span className="text-text-muted">{label}</span>
      <span
        className={
          mono
            ? "font-mono text-xs text-text-primary truncate max-w-[55%]"
            : "text-text-primary"
        }
        title={typeof value === "string" ? value : undefined}
      >
        {value ?? "—"}
      </span>
    </div>
  );
}

function Meter({
  label,
  value,
  tone,
}: {
  label: string;
  value: number;
  tone: "success" | "warning" | "danger";
}) {
  const color =
    tone === "success"
      ? "bg-status-success"
      : tone === "warning"
        ? "bg-status-warning"
        : "bg-status-danger";
  return (
    <div>
      <div className="flex items-center justify-between text-xs text-text-muted mb-1">
        <span>{label}</span>
        <span className="text-text-primary font-medium">{value}%</span>
      </div>
      <div className="h-2 rounded-full bg-bg-secondary overflow-hidden">
        <div
          className={`${color} h-full transition-all duration-500`}
          style={{ width: `${Math.min(100, Math.max(0, value))}%` }}
        />
      </div>
    </div>
  );
}
