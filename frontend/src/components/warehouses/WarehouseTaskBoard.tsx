"use client";

import { useCallback, useEffect, useState } from "react";
import { CheckCircle2, Loader2, RefreshCw } from "lucide-react";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { FormAlert } from "@/components/ui/FormAlert";
import { useLanguage } from "@/context/LanguageContext";
import { warehouseOpsApi, type WarehouseTask } from "@/lib/api/warehouseOpsApi";
import { WarehouseTaskAssignForm } from "@/components/warehouses/WarehouseTaskAssignForm";
import { apiErrorFromUnknown } from "@/lib/utils";
import { canManageWarehouseOps } from "@/lib/warehouseOpsPermissions";
import type { User } from "@/types/index";

interface WarehouseTaskBoardProps {
  user: User;
}

export function WarehouseTaskBoard({ user }: WarehouseTaskBoardProps) {
  const { t } = useLanguage();
  const [tasks, setTasks] = useState<WarehouseTask[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [actionId, setActionId] = useState<string | null>(null);
  const staffView = user.role === "warehouse_staff";
  const canManage = canManageWarehouseOps(user);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await warehouseOpsApi.listWarehouseTasks({
        assigned_to_me: staffView,
      });
      setTasks(data.items ?? []);
    } catch (err) {
      setError(apiErrorFromUnknown(err, t("warehouseOps.tasksLoadFailed")));
    } finally {
      setLoading(false);
    }
  }, [staffView, t]);

  useEffect(() => {
    void load();
  }, [load]);

  async function completeTask(taskId: string) {
    setActionId(taskId);
    try {
      await warehouseOpsApi.updateWarehouseTaskStatus(taskId, "completed");
      await load();
    } catch (err) {
      setError(apiErrorFromUnknown(err, t("warehouseOps.taskUpdateFailed")));
    } finally {
      setActionId(null);
    }
  }

  async function startTask(taskId: string) {
    setActionId(taskId);
    try {
      await warehouseOpsApi.updateWarehouseTaskStatus(taskId, "in_progress");
      await load();
    } catch (err) {
      setError(apiErrorFromUnknown(err, t("warehouseOps.taskUpdateFailed")));
    } finally {
      setActionId(null);
    }
  }

  if (loading) {
    return (
      <div className="flex items-center justify-center gap-2 py-12 text-text-muted">
        <Loader2 size={18} className="animate-spin" />
        {t("common.loading")}
      </div>
    );
  }

  return (
    <div className="space-y-4">
      {canManage ? (
        <WarehouseTaskAssignForm onCreated={() => void load()} />
      ) : null}

      <div className="flex justify-end">
        <Button variant="outline" size="sm" onClick={() => load()}>
          <RefreshCw size={14} />
          {t("common.refresh")}
        </Button>
      </div>
      {error ? <FormAlert tone="danger">{error}</FormAlert> : null}

      {tasks.length === 0 ? (
        <div className="rounded-xl border border-dashed border-border-light py-12 text-center text-sm text-text-muted">
          {t("warehouseOps.noTasks")}
        </div>
      ) : (
        <>
          <div className="hidden overflow-x-auto rounded-xl border border-border-light md:block">
            <table className="min-w-full text-sm">
              <thead>
                <tr className="border-b border-border-light bg-bg-secondary/50 text-text-muted">
                  <th className="px-4 py-3 text-start">
                    {t("warehouseOps.taskTitle")}
                  </th>
                  <th className="px-4 py-3 text-start">
                    {t("warehouseOps.taskType")}
                  </th>
                  <th className="px-4 py-3 text-start">{t("common.status")}</th>
                  <th className="px-4 py-3 text-end">{t("common.save")}</th>
                </tr>
              </thead>
              <tbody>
                {tasks.map((task) => (
                  <tr key={task.id} className="border-t border-border-light/70">
                    <td className="px-4 py-3 font-medium">{task.title}</td>
                    <td className="px-4 py-3">
                      {task.task_type.replace(/_/g, " ")}
                    </td>
                    <td className="px-4 py-3">
                      <Badge>{task.status}</Badge>
                    </td>
                    <td className="px-4 py-3">
                      <div className="flex justify-end gap-1">
                        {task.status === "pending" ? (
                          <Button
                            size="sm"
                            variant="outline"
                            disabled={actionId === task.id}
                            onClick={() => startTask(task.id)}
                          >
                            {t("warehouseOps.start")}
                          </Button>
                        ) : null}
                        {task.status !== "completed" ? (
                          <Button
                            size="sm"
                            disabled={actionId === task.id}
                            onClick={() => completeTask(task.id)}
                          >
                            <CheckCircle2 size={14} />
                            {t("warehouseOps.complete")}
                          </Button>
                        ) : null}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="grid gap-3 md:hidden">
            {tasks.map((task) => (
              <div
                key={task.id}
                className="rounded-xl border border-border-light bg-bg-card p-4"
              >
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <div className="font-medium">{task.title}</div>
                    <div className="text-xs text-text-muted">
                      {task.task_type}
                    </div>
                  </div>
                  <Badge>{task.status}</Badge>
                </div>
                {task.status !== "completed" ? (
                  <div className="mt-3 flex gap-2">
                    {task.status === "pending" ? (
                      <Button
                        size="sm"
                        variant="outline"
                        onClick={() => startTask(task.id)}
                      >
                        {t("warehouseOps.start")}
                      </Button>
                    ) : null}
                    <Button size="sm" onClick={() => completeTask(task.id)}>
                      {t("warehouseOps.complete")}
                    </Button>
                  </div>
                ) : null}
              </div>
            ))}
          </div>
        </>
      )}
    </div>
  );
}
