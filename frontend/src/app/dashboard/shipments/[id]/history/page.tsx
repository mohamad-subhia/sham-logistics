"use client";

import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { ArrowLeft, Clock, History, UserCircle2 } from "lucide-react";
import { ExportDialog, downloadBlob } from "@/components/audit/ExportDialog";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { PageHeader } from "@/components/ui/PageHeader";
import { useAuth } from "@/context/AuthContext";
import { useLanguage } from "@/context/LanguageContext";
import {
  auditApi,
  type ExportFormat,
  type ShipmentTimelineEvent,
} from "@/lib/api/auditApi";
import { canViewShipmentHistory } from "@/lib/auditPermissions";
import { apiErrorFromUnknown, formatDate } from "@/lib/utils";

export default function ShipmentHistoryPage() {
  const params = useParams<{ id: string }>();
  const router = useRouter();
  const { user } = useAuth();
  const { t, language } = useLanguage();
  const shipmentId = params.id;

  const [events, setEvents] = useState<ShipmentTimelineEvent[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const allowed = canViewShipmentHistory(user);

  const load = useCallback(async () => {
    if (!allowed || !shipmentId) return;
    setLoading(true);
    setError(null);
    try {
      const data = await auditApi.getShipmentTimeline(shipmentId);
      setEvents(data.events ?? []);
    } catch (err) {
      setError(apiErrorFromUnknown(err, t("audit.timeline.loadFailed")));
    } finally {
      setLoading(false);
    }
  }, [allowed, shipmentId, t]);

  useEffect(() => {
    if (!user) return;
    if (!allowed) {
      router.replace("/forbidden");
      return;
    }
    load();
  }, [user, allowed, load, router]);

  async function handleExport(format: ExportFormat) {
    if (!shipmentId) return;
    const blob = await auditApi.exportShipmentTimeline(shipmentId, format);
    const ext = format === "excel" ? "xlsx" : format;
    downloadBlob(blob, `shipment-${shipmentId}-timeline.${ext}`);
  }

  if (!allowed) return null;

  return (
    <div className="space-y-6">
      <PageHeader
        title={t("audit.timeline.title")}
        description={t("audit.timeline.description")}
        actions={
          <Link href={`/dashboard/shipments/${shipmentId}`}>
            <Button variant="ghost" size="sm">
              <ArrowLeft className="h-4 w-4 me-1" />
              {t("audit.timeline.backToShipment")}
            </Button>
          </Link>
        }
      />

      <ExportDialog
        onExport={async (format) => handleExport(format)}
        showShipmentFilter={false}
        showWarehouseFilter={false}
        loading={loading}
      />

      {loading ? (
        <Card className="p-8 animate-pulse text-text-secondary">
          {t("common.loading")}
        </Card>
      ) : error ? (
        <Card className="p-6 text-danger">{error}</Card>
      ) : events.length === 0 ? (
        <Card className="p-8 text-center text-text-secondary">
          <History className="mx-auto h-10 w-10 mb-3 opacity-50" />
          <p>{t("audit.timeline.empty")}</p>
        </Card>
      ) : (
        <div className="space-y-3">
          {events.map((event) => (
            <Card key={event.id} className="p-4">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div className="space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge variant="default">{event.action}</Badge>
                    <span className="text-xs text-text-secondary">
                      {event.source}
                    </span>
                  </div>
                  <p className="text-sm text-text-primary">
                    {event.event_type}
                  </p>
                  {event.actor_name ? (
                    <p className="text-xs text-text-secondary flex items-center gap-1">
                      <UserCircle2 className="h-3 w-3" />
                      {event.actor_name}
                      {event.actor_role ? ` · ${event.actor_role}` : ""}
                    </p>
                  ) : null}
                </div>
                <p className="text-xs text-text-secondary flex items-center gap-1">
                  <Clock className="h-3 w-3" />
                  {formatDate(event.occurred_at, "long", language)}
                </p>
              </div>
              {(event.old_values || event.new_values) && (
                <div className="mt-3 grid gap-2 sm:grid-cols-2 text-xs font-mono">
                  {event.old_values ? (
                    <pre className="rounded bg-bg-secondary p-2 overflow-x-auto">
                      {JSON.stringify(event.old_values, null, 2)}
                    </pre>
                  ) : null}
                  {event.new_values ? (
                    <pre className="rounded bg-bg-secondary p-2 overflow-x-auto">
                      {JSON.stringify(event.new_values, null, 2)}
                    </pre>
                  ) : null}
                </div>
              )}
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
