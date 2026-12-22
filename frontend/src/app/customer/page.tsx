"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { ExternalLink, Loader2, Package, RefreshCw } from "lucide-react";
import { apiClient } from "@/lib/api";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { useLanguage } from "@/context/LanguageContext";
import { apiErrorFromUnknown, formatDate, getStatusLabel } from "@/lib/utils";
import type { ShipmentStatus } from "@/types/index";

interface Row {
  id: string;
  tenant_name: string;
  tracking_number: string;
  status: ShipmentStatus;
  estimated_delivery: string;
}

export default function CustomerPortalPage() {
  const { t, language } = useLanguage();
  const [rows, setRows] = useState<Row[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await apiClient.listRecipientShipments();
      setRows(data.items ?? []);
    } catch (e: unknown) {
      setError(apiErrorFromUnknown(e, t("customer.loadFailed")));
    } finally {
      setLoading(false);
    }
  }, [t]);

  useEffect(() => {
    void load();
  }, [load]);

  const headline = t("customer.portalTitle");
  const intro = t("customer.portalIntro");
  const empty = t("customer.empty");

  return (
    <div className="space-y-8">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
        <div>
          <h1 className="text-3xl font-bold text-text-primary flex items-center gap-2">
            <Package className="text-accent" size={28} aria-hidden />
            {headline}
          </h1>
          <p className="text-text-secondary mt-2 text-sm md:text-base max-w-xl">
            {intro}
          </p>
          <p className="text-xs text-text-muted mt-2">
            {t("customer.publicTrackHint")}
          </p>
        </div>
        <Button
          variant="outline"
          size="sm"
          onClick={() => void load()}
          disabled={loading}
          isLoading={loading}
          className="shrink-0 self-start"
        >
          <RefreshCw size={14} /> {t("customer.retry")}
        </Button>
      </div>

      {loading && (
        <div className="flex justify-center py-16 text-text-muted">
          <Loader2 className="w-10 h-10 animate-spin text-accent" />
        </div>
      )}

      {error && !loading && (
        <div className="rounded-xl border border-status-danger/30 bg-status-danger/10 px-4 py-3 text-sm text-status-danger flex flex-wrap items-center justify-between gap-3">
          <span>{error}</span>
          <Button variant="outline" size="sm" onClick={() => void load()}>
            {t("customer.retry")}
          </Button>
        </div>
      )}

      {!loading && !error && rows.length === 0 && (
        <div className="rounded-xl border border-border-light bg-bg-secondary/40 p-8 text-center text-text-secondary text-sm">
          {empty}
        </div>
      )}

      {!loading && !error && rows.length > 0 && (
        <ul className="space-y-3">
          {rows.map((row) => {
            const trackUrl = `/tracking/${encodeURIComponent(row.tracking_number)}`;
            return (
              <li
                key={row.id}
                className="rounded-xl border border-border-light bg-bg-card/60 backdrop-blur p-4 flex flex-col md:flex-row md:items-center md:justify-between gap-3"
              >
                <div className="min-w-0 flex-1">
                  <Badge status={row.status} className="mb-2 capitalize">
                    {getStatusLabel(row.status, language)}
                  </Badge>
                  <p className="font-semibold text-text-primary font-mono">
                    {row.tracking_number}
                  </p>
                  <p className="text-sm text-text-secondary mt-1">
                    <span className="text-accent font-medium">
                      {row.tenant_name}
                    </span>
                    <span className="text-text-muted"> · </span>
                    <span>
                      {t("customer.eta")}{" "}
                      {formatDate(row.estimated_delivery, "short", language)}
                    </span>
                  </p>
                </div>
                <Link
                  href={trackUrl}
                  className="inline-flex items-center gap-1.5 text-sm font-medium text-accent hover:underline self-start md:self-auto shrink-0"
                >
                  {t("customer.trackPublic")}{" "}
                  <ExternalLink size={14} aria-hidden />
                </Link>
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}
