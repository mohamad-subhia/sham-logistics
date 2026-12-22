"use client";

import {
  FormEvent,
  ReactNode,
  isValidElement,
  useEffect,
  useMemo,
  useState,
} from "react";
import { AnimatePresence, motion } from "framer-motion";
import { Package, X } from "lucide-react";

import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";
import { apiClient } from "@/lib/api";
import {
  WAREHOUSE_API_AVAILABLE,
  warehouseApi,
  type Warehouse,
} from "@/lib/api/warehouseApi";
import type { GeocodeCandidate } from "@/lib/api/geocodingApi";
import { useLanguage } from "@/context/LanguageContext";
import { apiErrorFromUnknown, generateTrackingNumber } from "@/lib/utils";
import {
  formatCoord,
  isPositiveNumber,
  isValidDateTimeLocal,
  isValidEmail,
  isValidPhoneE164,
  parseCoordValue,
  trimValue,
  validatePricePair,
} from "@/lib/formValidation";
import { FormAlert } from "@/components/ui/FormAlert";

interface CreateShipmentDialogProps {
  open: boolean;
  onClose: () => void;
  onCreated: (shipment: any) => void;
}

interface Member {
  id: string;
  full_name: string;
  email: string;
  role: string;
}

type FormState = {
  description: string;
  package_type: string;
  weight_kg: number;
  base_price: number;
  total_price: number;
  is_urgent: boolean;
  estimated_delivery: string;
  customer_id: string;
  driver_id: string;
  warehouse_id: string;
  origin_address: string;
  origin_city: string;
  origin_country: string;
  origin_lat: string;
  origin_lng: string;
  destination_address: string;
  destination_city: string;
  destination_country: string;
  destination_lat: string;
  destination_lng: string;
  notification_email: string;
  notification_phone_e164: string;
  mobile_notify_preference: "auto" | "whatsapp" | "sms";
};

/**
 * Known demo strings (any locale). Only exact trimmed matches — avoids blocking
 * real addresses that merely contain a substring like "main street".
 */
const DEMO_LOCATION_EXACT = new Set([
  "main street",
  "origin city",
  "destination city",
]);

function defaultEta(): string {
  const d = new Date();
  d.setDate(d.getDate() + 3);
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

type GeoBlockState = {
  status: "idle" | "loading" | "success" | "error";
  message: string | null;
  candidates: GeocodeCandidate[];
};

function emptyGeoState(): GeoBlockState {
  return { status: "idle", message: null, candidates: [] };
}

function Field({
  label,
  error,
  children,
}: {
  label: string;
  error?: string;
  children: ReactNode;
}) {
  const showExternalLabel =
    isValidElement(children) && children.type === "select";

  return (
    <label className="block space-y-1.5">
      {showExternalLabel ? (
        <span className="text-sm font-medium text-text-secondary">{label}</span>
      ) : null}
      {children}
      {error ? (
        <span className="text-xs text-status-danger">{error}</span>
      ) : null}
    </label>
  );
}

const inputClass =
  "w-full px-4 py-2 rounded-lg bg-bg-secondary border border-border-light text-text-primary focus:outline-none focus:border-brand-primary focus:ring-2 focus:ring-brand-primary focus:ring-opacity-20";

export function CreateShipmentDialog({
  open,
  onClose,
  onCreated,
}: CreateShipmentDialogProps) {
  const { t } = useLanguage();

  const defaults: FormState = useMemo(
    () => ({
      description: "",
      package_type: "box",
      weight_kg: 5,
      base_price: 50,
      total_price: 60,
      is_urgent: false,
      estimated_delivery: "",
      customer_id: "",
      driver_id: "",
      warehouse_id: "",
      origin_address: "",
      origin_city: "",
      origin_country: "",
      origin_lat: "",
      origin_lng: "",
      destination_address: "",
      destination_city: "",
      destination_country: "",
      destination_lat: "",
      destination_lng: "",
      notification_email: "",
      notification_phone_e164: "",
      mobile_notify_preference: "auto",
    }),
    [],
  );

  const packageLabels: Record<string, string> = {
    box: t("create.pkg.box"),
    envelope: t("create.pkg.envelope"),
    pallet: t("create.pkg.pallet"),
    container: t("create.pkg.container"),
  };

  const [form, setForm] = useState<FormState>({
    ...defaults,
    estimated_delivery: defaultEta(),
  });
  const [customers, setCustomers] = useState<Member[]>([]);
  const [drivers, setDrivers] = useState<Member[]>([]);
  const [warehouses, setWarehouses] = useState<Warehouse[]>([]);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});
  const [originGeo, setOriginGeo] = useState<GeoBlockState>(emptyGeoState);
  const [destGeo, setDestGeo] = useState<GeoBlockState>(emptyGeoState);

  useEffect(() => {
    if (!open) return;
    setError(null);
    setFieldErrors({});
    setOriginGeo(emptyGeoState());
    setDestGeo(emptyGeoState());
    setForm(() => ({ ...defaults, estimated_delivery: defaultEta() }));
    Promise.all([
      apiClient.listTenantMembers("customer"),
      apiClient.listTenantMembers("driver"),
      WAREHOUSE_API_AVAILABLE
        ? warehouseApi
            .listWarehouses({ active_only: true, limit: 100 })
            .catch(() => ({
              items: [],
              total: 0,
              skip: 0,
              limit: 100,
            }))
        : Promise.resolve({ items: [], total: 0, skip: 0, limit: 100 }),
    ])
      .then(([c, d, wh]) => {
        setCustomers(c);
        setDrivers(d);
        setWarehouses(wh.items ?? []);
        setForm((f) => ({
          ...f,
          customer_id: c[0]?.id || "",
          driver_id: "",
          warehouse_id: "",
        }));
      })
      .catch(() => {
        setError(t("create.loadMembersFail"));
      });
  }, [open, defaults, t]);

  const handleChange = <K extends keyof FormState>(
    key: K,
    value: FormState[K],
  ) => {
    setForm((prev) => ({ ...prev, [key]: value }));
  };

  async function runGeocode(which: "origin" | "destination") {
    const setGeo = which === "origin" ? setOriginGeo : setDestGeo;
    const addr =
      which === "origin" ? form.origin_address : form.destination_address;
    const city = which === "origin" ? form.origin_city : form.destination_city;
    const country =
      which === "origin" ? form.origin_country : form.destination_country;
    if (!addr.trim() && !city.trim()) {
      setGeo({
        status: "error",
        message: t("create.geocoding.needAddressOrCity"),
        candidates: [],
      });
      return;
    }
    setGeo({
      status: "loading",
      message: t("create.geocoding.finding"),
      candidates: [],
    });
    try {
      const res = await apiClient.resolveLocation({
        address: addr.trim() || undefined,
        city: city.trim() || undefined,
        country: country.trim() || undefined,
      });
      const primary: GeocodeCandidate = {
        latitude: res.latitude,
        longitude: res.longitude,
        display_name: res.display_name,
      };
      const candidates = [primary, ...res.alternatives];
      if (which === "origin") {
        handleChange("origin_lat", formatCoord(res.latitude));
        handleChange("origin_lng", formatCoord(res.longitude));
      } else {
        handleChange("destination_lat", formatCoord(res.latitude));
        handleChange("destination_lng", formatCoord(res.longitude));
      }
      setGeo({
        status: "success",
        message: t("create.geocoding.success"),
        candidates,
      });
    } catch (err) {
      setGeo({
        status: "error",
        message: apiErrorFromUnknown(err, t("create.geocoding.fail")),
        candidates: [],
      });
    }
  }

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    const nextErrors: Record<string, string> = {};

    if (!form.customer_id) {
      setError(t("create.selectCustomer"));
      return;
    }

    const priceCheck = validatePricePair(form.base_price, form.total_price);
    if (priceCheck === "negative") {
      nextErrors.base_price = t("validation.priceNegative");
    } else if (priceCheck === "totalLtBase") {
      nextErrors.total_price = t("validation.priceTotal");
    }

    if (!isPositiveNumber(form.weight_kg)) {
      nextErrors.weight_kg = t("validation.weight");
    }

    if (!trimValue(form.description)) {
      nextErrors.description = t("create.validation.description");
    }

    const locKeys = [
      "create.defaultOriginAddress",
      "create.defaultOriginCity",
      "create.defaultDestAddress",
      "create.defaultDestCity",
    ] as const;
    const i18nDemoLower = new Set(
      locKeys.map((k) => t(k).trim().toLowerCase()).filter(Boolean),
    );
    const isDemoText = (raw: string) => {
      const v = raw.trim().toLowerCase();
      if (!v) return false;
      if (i18nDemoLower.has(v)) return true;
      return DEMO_LOCATION_EXACT.has(v);
    };

    if (
      isDemoText(form.origin_address) ||
      isDemoText(form.origin_city) ||
      isDemoText(form.destination_address) ||
      isDemoText(form.destination_city)
    ) {
      setError(t("create.validation.demoPlaceholders"));
      setFieldErrors(nextErrors);
      return;
    }

    if (!trimValue(form.origin_address) || !trimValue(form.origin_city)) {
      nextErrors.origin = t("create.validation.origin");
    }
    if (
      !trimValue(form.destination_address) ||
      !trimValue(form.destination_city)
    ) {
      nextErrors.destination = t("create.validation.destination");
    }

    const oLat = parseCoordValue(form.origin_lat, -90, 90, true);
    const oLng = parseCoordValue(form.origin_lng, -180, 180, true);
    const dLat = parseCoordValue(form.destination_lat, -90, 90, true);
    const dLng = parseCoordValue(form.destination_lng, -180, 180, true);
    if (
      oLat === "invalid" ||
      oLng === "invalid" ||
      dLat === "invalid" ||
      dLng === "invalid"
    ) {
      nextErrors.coords = t("create.validation.coords");
    }

    if (!isValidDateTimeLocal(form.estimated_delivery)) {
      nextErrors.estimated_delivery = t("create.validation.eta");
    }

    const ne = trimValue(form.notification_email);
    if (ne && !isValidEmail(ne)) {
      nextErrors.notification_email = t("validation.email");
    }
    const ph = trimValue(form.notification_phone_e164);
    if (ph && !isValidPhoneE164(ph)) {
      nextErrors.notification_phone_e164 = t("validation.phoneE164");
    }

    if (Object.keys(nextErrors).length > 0) {
      setFieldErrors(nextErrors);
      setError(null);
      return;
    }

    if (
      oLat === "empty" ||
      oLng === "empty" ||
      dLat === "empty" ||
      dLng === "empty"
    ) {
      setError(t("create.validation.coords"));
      return;
    }

    const eta = new Date(form.estimated_delivery);

    setError(null);
    setFieldErrors({});
    setSubmitting(true);
    try {
      const payload: Record<string, unknown> = {
        tracking_number: generateTrackingNumber(),
        customer_id: form.customer_id,
        description: trimValue(form.description),
        package_type: form.package_type,
        weight_kg: form.weight_kg,
        base_price: form.base_price,
        total_price: form.total_price,
        is_urgent: form.is_urgent,
        estimated_delivery: eta.toISOString(),
        origin: {
          lat: oLat,
          lng: oLng,
          address: trimValue(form.origin_address),
          city: trimValue(form.origin_city),
          ...(trimValue(form.origin_country)
            ? { country: trimValue(form.origin_country) }
            : {}),
        },
        destination: {
          lat: dLat,
          lng: dLng,
          address: trimValue(form.destination_address),
          city: trimValue(form.destination_city),
          ...(trimValue(form.destination_country)
            ? { country: trimValue(form.destination_country) }
            : {}),
        },
        mobile_notify_preference: form.mobile_notify_preference,
        notify_on_location_updates: true,
      };

      if (form.driver_id) payload.driver_id = form.driver_id;
      if (form.warehouse_id) payload.warehouse_id = form.warehouse_id;
      if (ne) payload.notification_email = ne;
      if (ph) payload.notification_phone_e164 = ph;

      const created = await apiClient.createShipment(payload);
      onCreated(created);
      onClose();
    } catch (err) {
      setError(apiErrorFromUnknown(err, t("create.createFail")));
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <AnimatePresence>
      {open && (
        <motion.div
          className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50 backdrop-blur-sm"
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          onClick={onClose}
        >
          <motion.div
            role="dialog"
            aria-modal="true"
            aria-labelledby="create-shipment-title"
            className="w-full max-w-2xl max-h-[min(90vh,100dvh)] overflow-y-auto rounded-2xl border border-border-light bg-bg-primary shadow-xl"
            initial={{ opacity: 0, y: 16, scale: 0.98 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: 16, scale: 0.98 }}
            transition={{ type: "spring", stiffness: 320, damping: 28 }}
            onClick={(ev) => ev.stopPropagation()}
          >
            <div className="sticky top-0 z-10 flex items-start justify-between gap-4 border-b border-border-light bg-bg-primary/95 px-4 py-4 backdrop-blur sm:px-6">
              <div className="flex gap-3">
                <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-brand-primary/10 text-brand-primary">
                  <Package className="h-5 w-5" aria-hidden />
                </div>
                <div>
                  <h2
                    id="create-shipment-title"
                    className="text-lg font-semibold text-text-primary"
                  >
                    {t("create.title")}
                  </h2>
                  <p className="text-sm text-text-secondary">
                    {t("create.subtitle")}
                  </p>
                </div>
              </div>
              <button
                type="button"
                className="rounded-lg p-2 text-text-secondary hover:bg-bg-secondary hover:text-text-primary"
                onClick={onClose}
                aria-label={t("common.close")}
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            <form
              onSubmit={handleSubmit}
              className="space-y-6 px-4 py-5 sm:px-6"
            >
              {error ? <FormAlert tone="error">{error}</FormAlert> : null}
              {fieldErrors.coords ? (
                <FormAlert tone="error">{fieldErrors.coords}</FormAlert>
              ) : null}
              {fieldErrors.origin ? (
                <FormAlert tone="error">{fieldErrors.origin}</FormAlert>
              ) : null}
              {fieldErrors.destination ? (
                <FormAlert tone="error">{fieldErrors.destination}</FormAlert>
              ) : null}

              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                <Field
                  label={t("create.field.description")}
                  error={fieldErrors.description}
                >
                  <Input
                    value={form.description}
                    onChange={(e) =>
                      handleChange("description", e.target.value)
                    }
                    disabled={submitting}
                    placeholder={t("create.field.descriptionPlaceholder")}
                  />
                </Field>
                <Field label={t("create.field.packageType")}>
                  <select
                    className={inputClass}
                    value={form.package_type}
                    onChange={(e) =>
                      handleChange("package_type", e.target.value)
                    }
                  >
                    {Object.entries(packageLabels).map(([value, label]) => (
                      <option key={value} value={value}>
                        {label}
                      </option>
                    ))}
                  </select>
                </Field>
                <Field
                  label={t("create.field.weight")}
                  error={fieldErrors.weight_kg}
                >
                  <Input
                    type="number"
                    min={0.01}
                    step="any"
                    placeholder={t("create.field.weight")}
                    value={form.weight_kg}
                    disabled={submitting}
                    onChange={(e) =>
                      handleChange("weight_kg", Number(e.target.value) || 0)
                    }
                  />
                </Field>
                <Field
                  label={t("create.field.eta")}
                  error={fieldErrors.estimated_delivery}
                >
                  <Input
                    type="datetime-local"
                    placeholder={t("create.field.eta")}
                    value={form.estimated_delivery}
                    disabled={submitting}
                    onChange={(e) =>
                      handleChange("estimated_delivery", e.target.value)
                    }
                  />
                </Field>
                <Field
                  label={t("create.field.basePrice")}
                  error={fieldErrors.base_price}
                >
                  <Input
                    type="number"
                    min={0}
                    step="0.01"
                    placeholder={t("create.field.basePrice")}
                    value={form.base_price}
                    disabled={submitting}
                    onChange={(e) =>
                      handleChange("base_price", Number(e.target.value) || 0)
                    }
                  />
                </Field>
                <Field
                  label={t("create.field.totalPrice")}
                  error={fieldErrors.total_price}
                >
                  <Input
                    type="number"
                    min={0}
                    step="0.01"
                    placeholder={t("create.field.totalPrice")}
                    value={form.total_price}
                    disabled={submitting}
                    onChange={(e) =>
                      handleChange("total_price", Number(e.target.value) || 0)
                    }
                  />
                </Field>
              </div>

              <label className="flex cursor-pointer items-center gap-2">
                <input
                  type="checkbox"
                  checked={form.is_urgent}
                  onChange={(e) => handleChange("is_urgent", e.target.checked)}
                  className="h-4 w-4 rounded border-border-light"
                />
                <span className="text-sm text-text-primary">
                  {t("create.markUrgent")}
                </span>
              </label>

              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                <Field label={t("create.field.customer")}>
                  <select
                    className={inputClass}
                    value={form.customer_id}
                    onChange={(e) =>
                      handleChange("customer_id", e.target.value)
                    }
                    required
                  >
                    <option value="">
                      {t("create.field.customerPlaceholder")}
                    </option>
                    {customers.map((c) => (
                      <option key={c.id} value={c.id}>
                        {c.full_name || c.email}
                      </option>
                    ))}
                  </select>
                </Field>
                <Field label={t("create.field.driver")}>
                  <select
                    className={inputClass}
                    value={form.driver_id}
                    onChange={(e) => handleChange("driver_id", e.target.value)}
                  >
                    <option value="">
                      {t("create.field.driverPlaceholder")}
                    </option>
                    {drivers.map((d) => (
                      <option key={d.id} value={d.id}>
                        {d.full_name || d.email}
                      </option>
                    ))}
                  </select>
                </Field>
              </div>

              {WAREHOUSE_API_AVAILABLE ? (
                <Field label={t("create.field.warehouse")}>
                  <select
                    className={inputClass}
                    value={form.warehouse_id}
                    onChange={(e) =>
                      handleChange("warehouse_id", e.target.value)
                    }
                  >
                    <option value="">{t("create.warehouseNone")}</option>
                    {warehouses.map((w) => (
                      <option key={w.id} value={w.id}>
                        {w.name}
                        {w.city ? ` — ${w.city}` : ""}
                      </option>
                    ))}
                  </select>
                </Field>
              ) : null}

              <div className="space-y-3 rounded-xl border border-border-light bg-bg-secondary/40 p-4">
                <h3 className="text-sm font-semibold text-text-primary">
                  {t("create.origin")}
                </h3>
                <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                  <Field label={t("create.field.address")}>
                    <Input
                      value={form.origin_address}
                      onChange={(e) =>
                        handleChange("origin_address", e.target.value)
                      }
                      placeholder={t("create.field.address")}
                    />
                  </Field>
                  <Field label={t("create.field.city")}>
                    <Input
                      value={form.origin_city}
                      onChange={(e) =>
                        handleChange("origin_city", e.target.value)
                      }
                      placeholder={t("create.field.city")}
                    />
                  </Field>
                  <Field label={t("create.field.countryOptional")}>
                    <Input
                      value={form.origin_country}
                      onChange={(e) =>
                        handleChange("origin_country", e.target.value)
                      }
                      placeholder={t("create.field.countryOptional")}
                    />
                  </Field>
                </div>
                <div className="flex flex-wrap items-center gap-2">
                  <Button
                    type="button"
                    variant="secondary"
                    size="sm"
                    disabled={originGeo.status === "loading"}
                    onClick={() => void runGeocode("origin")}
                  >
                    {t("create.geocoding.generate")}
                  </Button>
                  {originGeo.message ? (
                    <span
                      className={
                        originGeo.status === "error"
                          ? "text-sm text-status-danger"
                          : originGeo.status === "success"
                            ? "text-sm text-green-600"
                            : "text-sm text-text-secondary"
                      }
                    >
                      {originGeo.message}
                    </span>
                  ) : null}
                </div>
                {originGeo.candidates.length > 1 ? (
                  <Field label={t("create.geocoding.pickMatch")}>
                    <select
                      className={inputClass}
                      defaultValue={0}
                      key={originGeo.candidates
                        .map((c) => c.display_name)
                        .join("|")}
                      onChange={(e) => {
                        const i = Number(e.target.value);
                        const c = originGeo.candidates[i];
                        if (!c) return;
                        handleChange("origin_lat", formatCoord(c.latitude));
                        handleChange("origin_lng", formatCoord(c.longitude));
                      }}
                    >
                      {originGeo.candidates.map((c, i) => (
                        <option key={`${i}-${c.display_name}`} value={i}>
                          {c.display_name}
                        </option>
                      ))}
                    </select>
                  </Field>
                ) : null}
                <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                  <Field label={t("create.field.lat")}>
                    <Input
                      inputMode="decimal"
                      value={form.origin_lat}
                      onChange={(e) =>
                        handleChange("origin_lat", e.target.value)
                      }
                      placeholder={t("create.field.lat")}
                    />
                  </Field>
                  <Field label={t("create.field.lng")}>
                    <Input
                      inputMode="decimal"
                      value={form.origin_lng}
                      onChange={(e) =>
                        handleChange("origin_lng", e.target.value)
                      }
                      placeholder={t("create.field.lng")}
                    />
                  </Field>
                </div>
              </div>

              <div className="space-y-3 rounded-xl border border-border-light bg-bg-secondary/40 p-4">
                <h3 className="text-sm font-semibold text-text-primary">
                  {t("create.destination")}
                </h3>
                <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                  <Field label={t("create.field.address")}>
                    <Input
                      value={form.destination_address}
                      onChange={(e) =>
                        handleChange("destination_address", e.target.value)
                      }
                      placeholder={t("create.field.address")}
                    />
                  </Field>
                  <Field label={t("create.field.city")}>
                    <Input
                      value={form.destination_city}
                      onChange={(e) =>
                        handleChange("destination_city", e.target.value)
                      }
                      placeholder={t("create.field.city")}
                    />
                  </Field>
                  <Field label={t("create.field.countryOptional")}>
                    <Input
                      value={form.destination_country}
                      onChange={(e) =>
                        handleChange("destination_country", e.target.value)
                      }
                      placeholder={t("create.field.countryOptional")}
                    />
                  </Field>
                </div>
                <div className="flex flex-wrap items-center gap-2">
                  <Button
                    type="button"
                    variant="secondary"
                    size="sm"
                    disabled={destGeo.status === "loading"}
                    onClick={() => void runGeocode("destination")}
                  >
                    {t("create.geocoding.generate")}
                  </Button>
                  {destGeo.message ? (
                    <span
                      className={
                        destGeo.status === "error"
                          ? "text-sm text-status-danger"
                          : destGeo.status === "success"
                            ? "text-sm text-green-600"
                            : "text-sm text-text-secondary"
                      }
                    >
                      {destGeo.message}
                    </span>
                  ) : null}
                </div>
                {destGeo.candidates.length > 1 ? (
                  <Field label={t("create.geocoding.pickMatch")}>
                    <select
                      className={inputClass}
                      defaultValue={0}
                      key={destGeo.candidates
                        .map((c) => c.display_name)
                        .join("|")}
                      onChange={(e) => {
                        const i = Number(e.target.value);
                        const c = destGeo.candidates[i];
                        if (!c) return;
                        handleChange(
                          "destination_lat",
                          formatCoord(c.latitude),
                        );
                        handleChange(
                          "destination_lng",
                          formatCoord(c.longitude),
                        );
                      }}
                    >
                      {destGeo.candidates.map((c, i) => (
                        <option key={`${i}-${c.display_name}`} value={i}>
                          {c.display_name}
                        </option>
                      ))}
                    </select>
                  </Field>
                ) : null}
                <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                  <Field label={t("create.field.lat")}>
                    <Input
                      inputMode="decimal"
                      value={form.destination_lat}
                      onChange={(e) =>
                        handleChange("destination_lat", e.target.value)
                      }
                      placeholder={t("create.field.lat")}
                    />
                  </Field>
                  <Field label={t("create.field.lng")}>
                    <Input
                      inputMode="decimal"
                      value={form.destination_lng}
                      onChange={(e) =>
                        handleChange("destination_lng", e.target.value)
                      }
                      placeholder={t("create.field.lng")}
                    />
                  </Field>
                </div>
              </div>

              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                <Field
                  label={t("create.field.notificationEmail")}
                  error={fieldErrors.notification_email}
                >
                  <Input
                    type="email"
                    value={form.notification_email}
                    disabled={submitting}
                    onChange={(e) =>
                      handleChange("notification_email", e.target.value)
                    }
                    placeholder={t("create.field.notificationEmail")}
                  />
                </Field>
                <Field
                  label={t("create.field.notificationPhone")}
                  error={fieldErrors.notification_phone_e164}
                >
                  <Input
                    value={form.notification_phone_e164}
                    disabled={submitting}
                    onChange={(e) =>
                      handleChange("notification_phone_e164", e.target.value)
                    }
                    placeholder={t("create.field.notificationPhone")}
                  />
                  {!fieldErrors.notification_phone_e164 ? (
                    <span className="text-xs text-text-muted">
                      {t("validation.phoneE164")}
                    </span>
                  ) : null}
                </Field>
                <Field label={t("create.field.mobilePref")}>
                  <select
                    className={inputClass}
                    value={form.mobile_notify_preference}
                    onChange={(e) =>
                      handleChange(
                        "mobile_notify_preference",
                        e.target.value as FormState["mobile_notify_preference"],
                      )
                    }
                  >
                    <option value="auto">auto</option>
                    <option value="whatsapp">whatsapp</option>
                    <option value="sms">sms</option>
                  </select>
                </Field>
              </div>

              <div className="flex flex-col-reverse gap-3 border-t border-border-light pt-4 sm:flex-row sm:flex-wrap sm:justify-end">
                <Button
                  type="button"
                  variant="secondary"
                  onClick={onClose}
                  disabled={submitting}
                  className="w-full sm:w-auto"
                >
                  {t("common.cancel")}
                </Button>
                <Button
                  type="submit"
                  disabled={submitting}
                  isLoading={submitting}
                  className="w-full sm:w-auto"
                >
                  {submitting ? t("form.creating") : t("create.submit")}
                </Button>
              </div>
            </form>
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>
  );
}
