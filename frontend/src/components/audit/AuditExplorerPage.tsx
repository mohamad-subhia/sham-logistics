"use client";

import { useCallback, useEffect, useState } from "react";
import { FileSearch, RefreshCw, Shield } from "lucide-react";
import {
  ExportDialog,
  downloadBlob,
  type ExportFilters,
} from "@/components/audit/ExportDialog";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { Input } from "@/components/ui/Input";
import { PageHeader } from "@/components/ui/PageHeader";
import { SectionCard } from "@/components/ui/SectionCard";
import { useAuth } from "@/context/AuthContext";
import { useLanguage } from "@/context/LanguageContext";
import {
  auditApi,
  type AuditLogEntry,
  type ExportFormat,
} from "@/lib/api/auditApi";
import {
  canAccessAuditExplorer,
  canExportAuditData,
} from "@/lib/auditPermissions";
import { apiErrorFromUnknown, formatDate } from "@/lib/utils";

export function AuditExplorerPage() {
  const { user } = useAuth();
  const { t, language } = useLanguage();
  const [items, setItems] = useState<AuditLogEntry[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [actionFilter, setActionFilter] = useState("");
  const [entityFilter, setEntityFilter] = useState("");

  const allowed = canAccessAuditExplorer(user);
  const canExport = canExportAuditData(user);

  const load = useCallback(async () => {
    if (!allowed) return;
    setLoading(true);
    setError(null);
    try {
      const data = await auditApi.listAuditLogs({
        limit: 50,
        action: actionFilter || undefined,
        entity_type: entityFilter || undefined,
      });
      setItems(data.items ?? []);
      setTotal(data.total ?? 0);
    } catch (err) {
      setError(apiErrorFromUnknown(err, t("audit.explorer.loadFailed")));
    } finally {
      setLoading(false);
    }
  }, [allowed, actionFilter, entityFilter, t]);

  useEffect(() => {
    load();
  }, [load]);

  async function handleExport(format: ExportFormat, filters: ExportFilters) {
    const blob = await auditApi.exportAuditLogs({
      format,
      action: filters.action,
      shipment_id: filters.shipment_id,
      warehouse_id: filters.warehouse_id,
      date_from: filters.date_from,
      date_to: filters.date_to,
    });
    const ext = format === "excel" ? "xlsx" : format;
    downloadBlob(blob, `audit-export.${ext}`);
  }

  if (!allowed) {
    return (
      <Card className="p-8 text-center text-text-secondary">
        {t("forbidden.title.role")}
      </Card>
    );
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title={t("audit.explorer.title")}
        description={t("audit.explorer.description")}
        actions={
          <Button
            variant="secondary"
            size="sm"
            onClick={load}
            disabled={loading}
          >
            <RefreshCw
              className={`h-4 w-4 me-1 ${loading ? "animate-spin" : ""}`}
            />
            {t("common.refresh")}
          </Button>
        }
      />

      <div className="grid gap-3 sm:grid-cols-2 max-w-2xl">
        <div className="block space-y-1">
          <Input
            value={actionFilter}
            onChange={(e) => setActionFilter(e.target.value)}
            placeholder={t("audit.filters.action")}
          />
        </div>
        <div className="block space-y-1">
          <Input
            value={entityFilter}
            onChange={(e) => setEntityFilter(e.target.value)}
            placeholder={t("audit.filters.entityType")}
          />
        </div>
      </div>

      {canExport ? (
        <ExportDialog onExport={handleExport} loading={loading} />
      ) : null}

      <SectionCard
        title={`${t("audit.explorer.recentTitle")} (${total})`}
        icon={Shield}
      >
        {loading ? (
          <p className="text-text-secondary p-4">{t("common.loading")}</p>
        ) : error ? (
          <p className="text-danger p-4">{error}</p>
        ) : items.length === 0 ? (
          <div className="p-8 text-center text-text-secondary">
            <FileSearch className="mx-auto h-10 w-10 mb-3 opacity-50" />
            <p>{t("audit.explorer.empty")}</p>
          </div>
        ) : (
          <div className="divide-y divide-border">
            {items.map((row) => (
              <div
                key={row.id}
                className="p-4 flex flex-wrap justify-between gap-3"
              >
                <div>
                  <div className="flex flex-wrap gap-2 items-center">
                    <Badge>{row.action}</Badge>
                    <span className="text-xs text-text-secondary">
                      {row.entity_type}
                    </span>
                  </div>
                  <p className="text-sm mt-1">
                    {row.actor_name ?? t("audit.explorer.systemActor")}
                    {row.actor_role ? ` · ${row.actor_role}` : ""}
                  </p>
                </div>
                <span className="text-xs text-text-secondary">
                  {formatDate(row.created_at, "long", language)}
                </span>
              </div>
            ))}
          </div>
        )}
      </SectionCard>
    </div>
  );
}
