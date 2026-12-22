"use client";

import { FormEvent, useEffect, useState } from "react";
import { X } from "lucide-react";

import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";
import { Textarea } from "@/components/ui/Textarea";
import { useLanguage } from "@/context/LanguageContext";
import type { GeocodeCandidate } from "@/lib/api/geocodingApi";
import { geocodingApi } from "@/lib/api/geocodingApi";
import type { Warehouse, WarehouseCreatePayload } from "@/lib/api/warehouseApi";
import { apiErrorFromUnknown } from "@/lib/utils";
import {
  formatCoord,
  isNonNegativeNumber,
  parseCoordValue,
  trimValue,
} from "@/lib/formValidation";
import { FormAlert } from "@/components/ui/FormAlert";

export interface WarehouseFormValues {
  name: string;
  address: string;
  city: string;
  country: string;
  latitude: string;
  longitude: string;
  capacity: string;
  notes: string;
  is_active: boolean;
}

interface WarehouseFormModalProps {
  open: boolean;
  initial?: Warehouse | null;
  onClose: () => void;
  onSubmit: (payload: WarehouseCreatePayload) => Promise<void>;
}

type GeoBlockState = {
  status: "idle" | "loading" | "success" | "error";
  message: string | null;
  candidates: GeocodeCandidate[];
};

const inputClass =
  "w-full px-4 py-2 rounded-lg bg-bg-secondary border border-border-light text-text-primary focus:outline-none focus:border-brand-primary focus:ring-2 focus:ring-brand-primary focus:ring-opacity-20";

function emptyForm(): WarehouseFormValues {
  return {
    name: "",
    address: "",
    city: "",
    country: "",
    latitude: "",
    longitude: "",
    capacity: "",
    notes: "",
    is_active: true,
  };
}

function emptyGeoState(): GeoBlockState {
  return { status: "idle", message: null, candidates: [] };
}

function fromWarehouse(w: Warehouse): WarehouseFormValues {
  return {
    name: w.name,
    address: w.address ?? "",
    city: w.city ?? "",
    country: w.country ?? "",
    latitude: w.latitude != null ? String(w.latitude) : "",
    longitude: w.longitude != null ? String(w.longitude) : "",
    capacity: w.capacity != null ? String(w.capacity) : "",
    notes: w.notes ?? "",
    is_active: w.is_active,
  };
}

export function WarehouseFormModal({
  open,
  initial,
  onClose,
  onSubmit,
}: WarehouseFormModalProps) {
  const { t } = useLanguage();
  const [form, setForm] = useState<WarehouseFormValues>(emptyForm());
  const [error, setError] = useState<string | null>(null);
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});
  const [submitting, setSubmitting] = useState(false);
  const [geo, setGeo] = useState<GeoBlockState>(emptyGeoState());

  useEffect(() => {
    if (!open) return;
    setForm(initial ? fromWarehouse(initial) : emptyForm());
    setError(null);
    setFieldErrors({});
    setGeo(emptyGeoState());
  }, [open, initial]);

  if (!open) return null;

  function handleChange<K extends keyof WarehouseFormValues>(
    key: K,
    value: WarehouseFormValues[K],
  ) {
    setForm((prev) => ({ ...prev, [key]: value }));
  }

  async function runGeocode() {
    const addr = form.address.trim();
    const city = form.city.trim();
    const country = form.country.trim();
    if (!addr && !city) {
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
      const res = await geocodingApi.resolveLocation({
        address: addr || undefined,
        city: city || undefined,
        country: country || undefined,
      });
      const primary: GeocodeCandidate = {
        latitude: res.latitude,
        longitude: res.longitude,
        display_name: res.display_name,
      };
      const candidates = [primary, ...res.alternatives];
      handleChange("latitude", formatCoord(res.latitude));
      handleChange("longitude", formatCoord(res.longitude));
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
    const next: Record<string, string> = {};

    if (!trimValue(form.name)) {
      next.name = t("warehouse.validation.name");
    }

    const latRaw = form.latitude.trim();
    const lngRaw = form.longitude.trim();
    const latParsed = latRaw
      ? parseCoordValue(latRaw, -90, 90, false)
      : "empty";
    const lngParsed = lngRaw
      ? parseCoordValue(lngRaw, -180, 180, false)
      : "empty";

    if (latParsed === "invalid" || lngParsed === "invalid") {
      next.coords = t("warehouse.validation.coords");
    }

    let capacity: number | undefined;
    if (form.capacity.trim()) {
      const c = Number(form.capacity);
      if (!isNonNegativeNumber(c)) {
        next.capacity = t("warehouse.validation.capacity");
      } else {
        capacity = c;
      }
    }

    if (Object.keys(next).length > 0) {
      setFieldErrors(next);
      setError(null);
      return;
    }

    const lat = typeof latParsed === "number" ? latParsed : undefined;
    const lng = typeof lngParsed === "number" ? lngParsed : undefined;

    setSubmitting(true);
    setError(null);
    setFieldErrors({});
    try {
      const payload: WarehouseCreatePayload = {
        name: trimValue(form.name),
        is_active: form.is_active,
      };
      if (trimValue(form.address)) payload.address = trimValue(form.address);
      if (trimValue(form.city)) payload.city = trimValue(form.city);
      if (trimValue(form.country)) payload.country = trimValue(form.country);
      if (lat !== undefined) payload.latitude = lat;
      if (lng !== undefined) payload.longitude = lng;
      if (capacity !== undefined) payload.capacity = capacity;
      if (trimValue(form.notes)) payload.notes = trimValue(form.notes);
      await onSubmit(payload);
      onClose();
    } catch (err) {
      setError(apiErrorFromUnknown(err, t("warehouse.saveFailed")));
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-3 backdrop-blur-sm sm:p-4">
      <div
        className="flex max-h-[min(90vh,100dvh)] w-full max-w-lg flex-col overflow-hidden rounded-2xl border border-border-light bg-bg-card shadow-xl"
        role="dialog"
        aria-modal="true"
      >
        <div className="flex items-center justify-between border-b border-border-light px-4 py-4 sm:px-6">
          <h2 className="text-lg font-semibold text-text-primary">
            {initial ? t("warehouse.edit") : t("warehouse.create")}
          </h2>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-1 text-text-muted hover:bg-bg-secondary"
            aria-label={t("common.close")}
          >
            <X size={18} />
          </button>
        </div>

        <form
          onSubmit={(e) => void handleSubmit(e)}
          className="space-y-4 overflow-y-auto px-4 py-5 sm:px-6"
        >
          <div className="block space-y-1.5">
            <Input
              value={form.name}
              onChange={(e) => handleChange("name", e.target.value)}
              disabled={submitting}
              placeholder={`${t("warehouse.field.name")} *`}
            />
            {fieldErrors.name ? (
              <span className="text-xs text-status-danger">
                {fieldErrors.name}
              </span>
            ) : null}
          </div>

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div className="block space-y-1.5">
              <Input
                value={form.address}
                onChange={(e) => handleChange("address", e.target.value)}
                placeholder={t("warehouse.field.address")}
              />
            </div>
            <div className="block space-y-1.5">
              <Input
                value={form.city}
                onChange={(e) => handleChange("city", e.target.value)}
                placeholder={t("warehouse.field.city")}
              />
            </div>
          </div>

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div className="block space-y-1.5">
              <Input
                value={form.country}
                onChange={(e) => handleChange("country", e.target.value)}
                placeholder={t("warehouse.field.country")}
              />
            </div>
            <div className="block space-y-1.5">
              <Input
                inputMode="numeric"
                value={form.capacity}
                disabled={submitting}
                onChange={(e) => handleChange("capacity", e.target.value)}
                placeholder={t("warehouse.capacity")}
              />
              {fieldErrors.capacity ? (
                <span className="text-xs text-status-danger">
                  {fieldErrors.capacity}
                </span>
              ) : null}
            </div>
          </div>

          <div className="space-y-3 rounded-xl border border-border-light bg-bg-secondary/40 p-4">
            <div className="flex flex-col gap-2 sm:flex-row sm:flex-wrap sm:items-center">
              <Button
                type="button"
                variant="secondary"
                size="sm"
                className="w-full sm:w-auto"
                disabled={geo.status === "loading"}
                isLoading={geo.status === "loading"}
                onClick={() => void runGeocode()}
              >
                {geo.status === "loading"
                  ? t("create.geocoding.finding")
                  : t("create.geocoding.generate")}
              </Button>
              {geo.message ? (
                <span
                  className={
                    geo.status === "error"
                      ? "text-sm text-status-danger"
                      : geo.status === "success"
                        ? "text-sm text-green-600"
                        : "text-sm text-text-secondary"
                  }
                >
                  {geo.message}
                </span>
              ) : null}
            </div>

            {geo.candidates.length > 1 ? (
              <label className="block space-y-1.5">
                <span className="text-sm font-medium text-text-secondary">
                  {t("create.geocoding.pickMatch")}
                </span>
                <select
                  className={inputClass}
                  defaultValue={0}
                  key={geo.candidates.map((c) => c.display_name).join("|")}
                  onChange={(e) => {
                    const i = Number(e.target.value);
                    const c = geo.candidates[i];
                    if (!c) return;
                    handleChange("latitude", formatCoord(c.latitude));
                    handleChange("longitude", formatCoord(c.longitude));
                  }}
                >
                  {geo.candidates.map((c, i) => (
                    <option key={`${i}-${c.display_name}`} value={i}>
                      {c.display_name}
                    </option>
                  ))}
                </select>
              </label>
            ) : null}

            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              <div className="block space-y-1.5">
                <Input
                  inputMode="decimal"
                  value={form.latitude}
                  onChange={(e) => handleChange("latitude", e.target.value)}
                  placeholder={t("create.field.lat")}
                />
              </div>
              <div className="block space-y-1.5">
                <Input
                  inputMode="decimal"
                  value={form.longitude}
                  onChange={(e) => handleChange("longitude", e.target.value)}
                  placeholder={t("create.field.lng")}
                />
              </div>
            </div>
            {fieldErrors.coords ? (
              <p className="text-xs text-status-danger">{fieldErrors.coords}</p>
            ) : null}
          </div>

          <div className="block space-y-1.5">
            <Textarea
              className="min-h-[80px] resize-y"
              value={form.notes}
              onChange={(e) => handleChange("notes", e.target.value)}
              placeholder={t("warehouse.field.notes")}
            />
          </div>

          <label className="flex items-center gap-2 text-sm text-text-secondary">
            <input
              type="checkbox"
              checked={form.is_active}
              onChange={(e) => handleChange("is_active", e.target.checked)}
              className="rounded border-border-light"
            />
            {t("warehouse.active")}
          </label>

          {error ? <FormAlert tone="error">{error}</FormAlert> : null}

          <div className="flex flex-col-reverse gap-2 pt-2 sm:flex-row sm:justify-end">
            <Button
              type="button"
              variant="outline"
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
              {submitting
                ? t("form.saving")
                : initial
                  ? t("common.save")
                  : t("warehouse.create")}
            </Button>
          </div>
        </form>
      </div>
    </div>
  );
}
