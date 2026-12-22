"use client";

import { useState } from "react";
import { Download, FileSpreadsheet, FileText, Table } from "lucide-react";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { Input } from "@/components/ui/Input";
import { useLanguage } from "@/context/LanguageContext";
import type { ExportFormat } from "@/lib/api/auditApi";
import { apiErrorFromUnknown } from "@/lib/utils";

interface ExportDialogProps {
  onExport: (format: ExportFormat, filters: ExportFilters) => Promise<void>;
  showShipmentFilter?: boolean;
  showWarehouseFilter?: boolean;
  loading?: boolean;
}

export interface ExportFilters {
  date_from?: string;
  date_to?: string;
  action?: string;
  shipment_id?: string;
  warehouse_id?: string;
}

const FORMATS: { id: ExportFormat; icon: typeof FileText; labelKey: string }[] =
  [
    { id: "csv", icon: Table, labelKey: "audit.export.csv" },
    { id: "excel", icon: FileSpreadsheet, labelKey: "audit.export.excel" },
    { id: "pdf", icon: FileText, labelKey: "audit.export.pdf" },
  ];

export function ExportDialog({
  onExport,
  showShipmentFilter = true,
  showWarehouseFilter = true,
  loading = false,
}: ExportDialogProps) {
  const { t } = useLanguage();
  const [filters, setFilters] = useState<ExportFilters>({});
  const [exporting, setExporting] = useState<ExportFormat | null>(null);
  const [exportError, setExportError] = useState<string | null>(null);

  async function handleExport(format: ExportFormat) {
    setExporting(format);
    setExportError(null);
    try {
      await onExport(format, filters);
    } catch (err) {
      setExportError(apiErrorFromUnknown(err, t("audit.export.failed")));
    } finally {
      setExporting(null);
    }
  }

  return (
    <Card className="p-4 space-y-4">
      <div className="flex items-center gap-2">
        <Download className="h-4 w-4 text-accent" />
        <h3 className="font-semibold text-text-primary">
          {t("audit.export.title")}
        </h3>
      </div>

      <div className="grid gap-3 sm:grid-cols-2">
        <div className="block space-y-1">
          <Input
            type="date"
            floatingLabel={t("audit.filters.dateFrom")}
            value={filters.date_from ?? ""}
            onChange={(e) =>
              setFilters((f) => ({
                ...f,
                date_from: e.target.value || undefined,
              }))
            }
          />
        </div>
        <div className="block space-y-1">
          <Input
            type="date"
            floatingLabel={t("audit.filters.dateTo")}
            value={filters.date_to ?? ""}
            onChange={(e) =>
              setFilters((f) => ({
                ...f,
                date_to: e.target.value || undefined,
              }))
            }
          />
        </div>
        <div className="block space-y-1">
          <Input
            value={filters.action ?? ""}
            placeholder={t("audit.filters.action")}
            onChange={(e) =>
              setFilters((f) => ({ ...f, action: e.target.value || undefined }))
            }
          />
        </div>
        {showShipmentFilter ? (
          <div className="block space-y-1">
            <Input
              value={filters.shipment_id ?? ""}
              placeholder={t("audit.filters.shipment")}
              onChange={(e) =>
                setFilters((f) => ({
                  ...f,
                  shipment_id: e.target.value || undefined,
                }))
              }
            />
          </div>
        ) : null}
        {showWarehouseFilter ? (
          <div className="block space-y-1">
            <Input
              value={filters.warehouse_id ?? ""}
              placeholder={t("audit.filters.warehouse")}
              onChange={(e) =>
                setFilters((f) => ({
                  ...f,
                  warehouse_id: e.target.value || undefined,
                }))
              }
            />
          </div>
        ) : null}
      </div>

      {exportError ? (
        <p className="text-sm text-danger" role="alert">
          {exportError}
        </p>
      ) : null}

      <div className="flex flex-wrap gap-2">
        {FORMATS.map(({ id, icon: Icon, labelKey }) => (
          <Button
            key={id}
            variant="secondary"
            size="sm"
            disabled={loading || exporting !== null}
            isLoading={exporting === id}
            onClick={() => handleExport(id)}
          >
            <Icon className="h-4 w-4 me-1" />
            {t(labelKey)}
          </Button>
        ))}
      </div>
    </Card>
  );
}

export function downloadBlob(blob: Blob, filename: string) {
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = filename;
  anchor.click();
  URL.revokeObjectURL(url);
}
