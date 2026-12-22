"use client";

import { useState } from "react";
import {
  MoreHorizontal,
  PauseCircle,
  PlayCircle,
  RefreshCw,
  UserPlus,
  XCircle,
} from "lucide-react";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { FormAlert } from "@/components/ui/FormAlert";
import { Input } from "@/components/ui/Input";
import { PasswordInput } from "@/components/ui/PasswordInput";
import { Modal } from "@/components/ui/Modal";
import { useLanguage } from "@/context/LanguageContext";
import { adminApi, type TenantOverview } from "@/lib/api/adminApi";
import { apiErrorFromUnknown } from "@/lib/utils";

interface TenantManagementTableProps {
  tenants: TenantOverview[];
  loading: boolean;
  onChanged: () => void;
  textAlign: string;
  locale: string;
}

export function TenantManagementTable({
  tenants,
  loading,
  onChanged,
  textAlign,
  locale,
}: TenantManagementTableProps) {
  const { t } = useLanguage();
  const [busyId, setBusyId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [orgAdminTenant, setOrgAdminTenant] = useState<TenantOverview | null>(
    null,
  );
  const [form, setForm] = useState({ email: "", full_name: "", password: "" });

  async function runAction(tenantId: string, action: () => Promise<void>) {
    setBusyId(tenantId);
    setError(null);
    try {
      await action();
      onChanged();
    } catch (err) {
      setError(apiErrorFromUnknown(err, t("admin.actions.failed")));
    } finally {
      setBusyId(null);
    }
  }

  async function submitOrgAdmin(e: React.FormEvent) {
    e.preventDefault();
    if (!orgAdminTenant) return;
    setBusyId(orgAdminTenant.id);
    setError(null);
    try {
      await adminApi.createOrgAdmin(orgAdminTenant.id, form);
      setOrgAdminTenant(null);
      setForm({ email: "", full_name: "", password: "" });
      onChanged();
    } catch (err) {
      setError(apiErrorFromUnknown(err, t("admin.actions.failed")));
    } finally {
      setBusyId(null);
    }
  }

  return (
    <>
      {error ? (
        <FormAlert tone="error" className="mb-4">
          {error}
        </FormAlert>
      ) : null}

      <div className="overflow-x-auto">
        <table className="w-full text-sm">
          <thead>
            <tr
              className={`${textAlign} text-[10px] uppercase tracking-[0.14em] text-text-muted border-b border-border-light bg-bg-secondary/30`}
            >
              <th className="px-5 py-3 font-semibold">{t("admin.col.name")}</th>
              <th className="px-5 py-3 font-semibold">{t("admin.col.plan")}</th>
              <th className="px-5 py-3 font-semibold">
                {t("admin.col.status")}
              </th>
              <th className="px-5 py-3 font-semibold">
                {t("admin.col.users")}
              </th>
              <th className="px-5 py-3 font-semibold">
                {t("admin.col.subscription")}
              </th>
              <th className="px-5 py-3 font-semibold">
                {t("admin.col.created")}
              </th>
              <th className="px-5 py-3 font-semibold text-end">
                {t("admin.col.actions")}
              </th>
            </tr>
          </thead>
          <tbody>
            {loading && (
              <tr>
                <td colSpan={7} className="px-5 py-12 text-center">
                  <div className="inline-block h-6 w-6 animate-spin rounded-full border-2 border-accent border-t-transparent" />
                </td>
              </tr>
            )}
            {!loading && tenants.length === 0 && (
              <tr>
                <td
                  colSpan={7}
                  className="px-5 py-12 text-center text-text-muted"
                >
                  {t("admin.noTenants")}
                </td>
              </tr>
            )}
            {!loading &&
              tenants.map((tn) => (
                <tr
                  key={tn.id}
                  className="border-b border-border-light/50 hover:bg-bg-secondary/40 transition-colors"
                >
                  <td className="px-5 py-3">
                    <div className="font-medium">{tn.name}</div>
                    <div className="text-xs font-mono text-text-muted">
                      {tn.slug}
                    </div>
                  </td>
                  <td className="px-5 py-3">
                    <Badge
                      variant={
                        tn.plan === "enterprise"
                          ? "success"
                          : tn.plan === "pro"
                            ? "info"
                            : "default"
                      }
                    >
                      {tn.plan}
                    </Badge>
                  </td>
                  <td className="px-5 py-3">
                    {tn.is_active ? (
                      <span className="inline-flex items-center gap-1.5 text-xs font-medium text-status-success">
                        <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-status-success" />
                        {t("common.active")}
                      </span>
                    ) : (
                      <Badge variant="danger">{t("common.suspended")}</Badge>
                    )}
                  </td>
                  <td className="px-5 py-3">{tn.user_count}</td>
                  <td className="px-5 py-3 text-xs text-text-secondary">
                    {tn.subscription ? (
                      <>
                        <div className="capitalize">
                          {tn.subscription.status}
                        </div>
                        <div className="text-text-muted">
                          {tn.subscription.shipments_used}{" "}
                          {t("admin.limit.shipments")}
                        </div>
                      </>
                    ) : (
                      "—"
                    )}
                  </td>
                  <td className="px-5 py-3 text-xs text-text-muted">
                    {new Date(tn.created_at).toLocaleDateString(locale, {
                      month: "short",
                      day: "numeric",
                      year: "numeric",
                    })}
                  </td>
                  <td className="px-5 py-3">
                    <div className="flex flex-wrap items-center justify-end gap-1">
                      {tn.is_active ? (
                        <Button
                          size="sm"
                          variant="outline"
                          disabled={busyId === tn.id}
                          onClick={() =>
                            runAction(tn.id, () =>
                              adminApi.suspendTenant(
                                tn.id,
                                "Suspended by platform admin",
                              ),
                            )
                          }
                          title={t("admin.actions.suspend")}
                        >
                          <PauseCircle size={14} />
                        </Button>
                      ) : (
                        <Button
                          size="sm"
                          variant="outline"
                          disabled={busyId === tn.id}
                          onClick={() =>
                            runAction(tn.id, () =>
                              adminApi.activateTenant(tn.id),
                            )
                          }
                          title={t("admin.actions.activate")}
                        >
                          <PlayCircle size={14} />
                        </Button>
                      )}
                      <Button
                        size="sm"
                        variant="outline"
                        disabled={busyId === tn.id}
                        onClick={() =>
                          runAction(tn.id, () =>
                            adminApi.resetTenantUsage(tn.id),
                          )
                        }
                        title={t("admin.actions.resetUsage")}
                      >
                        <RefreshCw size={14} />
                      </Button>
                      <Button
                        size="sm"
                        variant="outline"
                        disabled={busyId === tn.id}
                        onClick={() => {
                          setOrgAdminTenant(tn);
                          setForm({ email: "", full_name: "", password: "" });
                        }}
                        title={t("admin.actions.addOrgAdmin")}
                      >
                        <UserPlus size={14} />
                      </Button>
                      <Button
                        size="sm"
                        variant="outline"
                        disabled={busyId === tn.id || !tn.is_active}
                        onClick={() =>
                          runAction(tn.id, () =>
                            adminApi.deactivateTenant(
                              tn.id,
                              "Deactivated by platform admin",
                            ),
                          )
                        }
                        title={t("admin.actions.deactivate")}
                      >
                        <XCircle size={14} />
                      </Button>
                      <MoreHorizontal size={14} className="text-text-muted" />
                    </div>
                  </td>
                </tr>
              ))}
          </tbody>
        </table>
      </div>

      <Modal
        open={!!orgAdminTenant}
        onClose={() => setOrgAdminTenant(null)}
        title={t("admin.actions.addOrgAdmin")}
      >
        <form onSubmit={submitOrgAdmin} className="space-y-4">
          <p className="text-sm text-text-secondary">{orgAdminTenant?.name}</p>
          <Input
            placeholder={t("admin.actions.email")}
            value={form.email}
            onChange={(e) => setForm((f) => ({ ...f, email: e.target.value }))}
            required
          />
          <Input
            placeholder={t("admin.actions.fullName")}
            value={form.full_name}
            onChange={(e) =>
              setForm((f) => ({ ...f, full_name: e.target.value }))
            }
            required
          />
          <PasswordInput
            placeholder={t("admin.actions.password")}
            value={form.password}
            onChange={(v) => setForm((f) => ({ ...f, password: v }))}
            autoComplete="new-password"
            showLabel={t("users.password.show")}
            hideLabel={t("users.password.hide")}
          />
          <Button
            type="submit"
            className="w-full"
            isLoading={busyId === orgAdminTenant?.id}
          >
            {t("admin.actions.create")}
          </Button>
        </form>
      </Modal>
    </>
  );
}
