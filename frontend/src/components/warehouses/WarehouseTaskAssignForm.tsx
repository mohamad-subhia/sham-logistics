"use client";

import { FormEvent, useEffect, useState } from "react";
import { Plus, UserPlus } from "lucide-react";
import { Button } from "@/components/ui/Button";
import { FormAlert } from "@/components/ui/FormAlert";
import { Input } from "@/components/ui/Input";
import { Textarea } from "@/components/ui/Textarea";
import { useLanguage } from "@/context/LanguageContext";
import { tenantApi } from "@/lib/api/tenantApi";
import { warehouseApi, type Warehouse } from "@/lib/api/warehouseApi";
import { warehouseOpsApi } from "@/lib/api/warehouseOpsApi";
import { apiErrorFromUnknown } from "@/lib/utils";
import { isTenantDirectoryMember } from "@/lib/roleAccess";
import type { UserRole } from "@/types/index";

const TASK_TYPES = [
  "receive",
  "move_to_storage",
  "prepare_dispatch",
  "load_vehicle",
  "scan_verify",
  "transfer",
] as const;

const ASSIGNABLE_ROLES: UserRole[] = [
  "warehouse_staff",
  "warehouse_manager",
  "driver",
  "dispatcher",
];

const selectClass =
  "w-full rounded-lg border border-border-light bg-bg-secondary px-3 py-2 text-sm text-text-primary focus:border-brand-primary focus:outline-none focus:ring-2 focus:ring-brand-primary/20";

interface MemberOption {
  id: string;
  full_name: string;
  role: UserRole;
}

interface WarehouseTaskAssignFormProps {
  onCreated: () => void;
}

export function WarehouseTaskAssignForm({
  onCreated,
}: WarehouseTaskAssignFormProps) {
  const { t } = useLanguage();
  const [open, setOpen] = useState(false);
  const [warehouses, setWarehouses] = useState<Warehouse[]>([]);
  const [staff, setStaff] = useState<MemberOption[]>([]);
  const [warehouseId, setWarehouseId] = useState("");
  const [taskType, setTaskType] = useState<string>("receive");
  const [title, setTitle] = useState("");
  const [assigneeId, setAssigneeId] = useState("");
  const [notes, setNotes] = useState("");
  const [loadingMeta, setLoadingMeta] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);

  useEffect(() => {
    if (!open) return;
    let cancelled = false;
    (async () => {
      setLoadingMeta(true);
      try {
        const [wh, members] = await Promise.all([
          warehouseApi.listWarehouses({ limit: 100 }),
          tenantApi.listTenantMembers(),
        ]);
        if (cancelled) return;
        const items = wh.items ?? [];
        setWarehouses(items);
        setWarehouseId((prev) => prev || items[0]?.id || "");
        const rows = (Array.isArray(members) ? members : []).filter(
          (m: MemberOption) =>
            isTenantDirectoryMember(m.role) &&
            ASSIGNABLE_ROLES.includes(m.role),
        );
        setStaff(rows);
      } catch {
        if (!cancelled) setError(t("warehouseOps.createMetaFailed"));
      } finally {
        if (!cancelled) setLoadingMeta(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [open, t]);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setSuccess(null);
    if (!warehouseId || !title.trim()) {
      setError(t("warehouseOps.createValidation"));
      return;
    }
    setSubmitting(true);
    try {
      await warehouseOpsApi.createWarehouseTask({
        warehouse_id: warehouseId,
        task_type: taskType,
        title: title.trim(),
        assigned_to_user_id: assigneeId || undefined,
        notes: notes.trim() || undefined,
      });
      setTitle("");
      setNotes("");
      setAssigneeId("");
      setSuccess(t("warehouseOps.taskCreated"));
      onCreated();
    } catch (err) {
      setError(apiErrorFromUnknown(err, t("warehouseOps.createTaskFailed")));
    } finally {
      setSubmitting(false);
    }
  }

  if (!open) {
    return (
      <div className="flex justify-end">
        <Button type="button" size="sm" onClick={() => setOpen(true)}>
          <Plus size={14} />
          {t("warehouseOps.createTask")}
        </Button>
      </div>
    );
  }

  return (
    <form
      onSubmit={handleSubmit}
      className="space-y-4 rounded-xl border border-border-light bg-bg-secondary/30 p-4"
    >
      <div className="flex items-center gap-2 text-sm font-semibold text-text-primary">
        <UserPlus size={16} className="text-accent" />
        {t("warehouseOps.createTask")}
      </div>

      {error ? <FormAlert tone="error">{error}</FormAlert> : null}
      {success ? <FormAlert tone="success">{success}</FormAlert> : null}

      <div className="grid gap-3 sm:grid-cols-2">
        <label className="block space-y-1.5 text-sm">
          <span className="text-text-muted">
            {t("warehouseOps.selectWarehouse")}
          </span>
          <select
            className={selectClass}
            value={warehouseId}
            onChange={(e) => setWarehouseId(e.target.value)}
            disabled={loadingMeta || submitting}
            required
          >
            {warehouses.length === 0 ? (
              <option value="">{t("warehouseOps.noWarehouses")}</option>
            ) : (
              warehouses.map((w) => (
                <option key={w.id} value={w.id}>
                  {w.name}
                </option>
              ))
            )}
          </select>
        </label>

        <label className="block space-y-1.5 text-sm">
          <span className="text-text-muted">{t("warehouseOps.taskType")}</span>
          <select
            className={selectClass}
            value={taskType}
            onChange={(e) => setTaskType(e.target.value)}
            disabled={submitting}
          >
            {TASK_TYPES.map((type) => (
              <option key={type} value={type}>
                {t(`warehouseOps.taskType.${type}`)}
              </option>
            ))}
          </select>
        </label>

        <div className="block space-y-1.5 text-sm sm:col-span-2">
          <Input
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            placeholder={t("warehouseOps.taskTitlePlaceholder")}
            disabled={submitting}
            required
          />
        </div>

        <label className="block space-y-1.5 text-sm sm:col-span-2">
          <span className="text-text-muted">{t("warehouseOps.assignTo")}</span>
          <select
            className={selectClass}
            value={assigneeId}
            onChange={(e) => setAssigneeId(e.target.value)}
            disabled={loadingMeta || submitting}
          >
            <option value="">{t("warehouseOps.unassigned")}</option>
            {staff.map((m) => (
              <option key={m.id} value={m.id}>
                {m.full_name} ({m.role.replace(/_/g, " ")})
              </option>
            ))}
          </select>
        </label>

        <label className="block space-y-1.5 text-sm sm:col-span-2">
          <span className="text-text-muted">{t("warehouseOps.taskNotes")}</span>
          <Textarea
            className="min-h-[72px] resize-y"
            value={notes}
            onChange={(e) => setNotes(e.target.value)}
            placeholder={t("warehouseOps.taskNotesPlaceholder")}
            disabled={submitting}
          />
        </label>
      </div>

      <div className="flex flex-wrap justify-end gap-2">
        <Button
          type="button"
          variant="outline"
          size="sm"
          onClick={() => setOpen(false)}
          disabled={submitting}
        >
          {t("common.cancel")}
        </Button>
        <Button
          type="submit"
          size="sm"
          isLoading={submitting}
          disabled={submitting || !warehouseId}
        >
          {t("warehouseOps.assignTask")}
        </Button>
      </div>
    </form>
  );
}
