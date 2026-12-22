"use client";

import { FormEvent, useCallback, useEffect, useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import {
  KeyRound,
  Pencil,
  Plus,
  Shield,
  UserCheck,
  UserX,
  Users,
  X,
} from "lucide-react";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";
import { FormAlert } from "@/components/ui/FormAlert";
import { PasswordField } from "@/components/users/PasswordField";
import { PermissionMatrixPanel } from "@/components/users/PermissionMatrixPanel";
import { tenantApi } from "@/lib/api/tenantApi";
import { useLanguage } from "@/context/LanguageContext";
import { apiErrorFromUnknown } from "@/lib/utils";
import type { User, UserRole } from "@/types/index";
import {
  TENANT_ROLE_PICKER_OPTIONS,
  canManageUsers,
  canResetUserPasswords,
  canViewPermissionMatrix,
  roleLabel,
} from "@/lib/userPermissions";
import { nativeSelectClassName } from "@/lib/formStyles";
import { isTenantDirectoryMember } from "@/lib/roleAccess";

type Member = {
  id: string;
  email: string;
  full_name: string;
  role: UserRole;
  is_active: boolean;
  created_at: string;
};

type DialogMode = "create" | "edit" | "password" | null;

interface UsersManagementPanelProps {
  currentUser: User;
}

export function UsersManagementPanel({
  currentUser,
}: UsersManagementPanelProps) {
  const { t } = useLanguage();
  const [members, setMembers] = useState<Member[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);
  const [dialog, setDialog] = useState<DialogMode>(null);
  const [selected, setSelected] = useState<Member | null>(null);
  const [showMatrix, setShowMatrix] = useState(false);

  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [role, setRole] = useState<UserRole>("driver");
  const [password, setPassword] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const canManage = canManageUsers(currentUser);
  const canReset = canResetUserPasswords(currentUser);
  const canMatrix = canViewPermissionMatrix(currentUser);

  const loadMembers = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await tenantApi.listTenantMembers();
      const rows = Array.isArray(data) ? data : [];
      setMembers(rows.filter((m) => isTenantDirectoryMember(m.role)));
    } catch (err) {
      setError(apiErrorFromUnknown(err, t("users.loadFailed")));
    } finally {
      setLoading(false);
    }
  }, [t]);

  useEffect(() => {
    loadMembers();
  }, [loadMembers]);

  function openCreate() {
    setSelected(null);
    setFullName("");
    setEmail("");
    setRole("driver");
    setPassword("");
    setDialog("create");
  }

  function openEdit(member: Member) {
    setSelected(member);
    setFullName(member.full_name);
    setEmail(member.email);
    setRole(member.role);
    setPassword("");
    setDialog("edit");
  }

  function openPassword(member: Member) {
    setSelected(member);
    setPassword("");
    setDialog("password");
  }

  function closeDialog() {
    setDialog(null);
    setSelected(null);
    setPassword("");
  }

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    if (!canManage && dialog !== "password") return;
    setSubmitting(true);
    setError(null);
    setSuccess(null);
    try {
      if (dialog === "create") {
        await tenantApi.createTenantUser({
          email,
          full_name: fullName,
          password,
          role,
        });
        setSuccess(t("users.saved"));
      } else if (dialog === "edit" && selected) {
        await tenantApi.updateTenantMember(selected.id, {
          full_name: fullName,
          email,
          role,
        });
        setSuccess(t("users.saved"));
      } else if (dialog === "password" && selected && canReset) {
        await tenantApi.resetTenantMemberPassword(selected.id, password);
        setSuccess(t("users.passwordReset"));
      }
      closeDialog();
      await loadMembers();
    } catch (err) {
      setError(apiErrorFromUnknown(err, t("users.loadFailed")));
    } finally {
      setSubmitting(false);
    }
  }

  async function toggleActive(member: Member) {
    if (!canManage || member.id === currentUser.id) return;
    try {
      await tenantApi.setTenantMemberStatus(member.id, !member.is_active);
      await loadMembers();
    } catch (err) {
      setError(apiErrorFromUnknown(err, t("users.loadFailed")));
    }
  }

  return (
    <div className="space-y-6">
      {error ? <FormAlert tone="danger">{error}</FormAlert> : null}
      {success ? <FormAlert tone="success">{success}</FormAlert> : null}

      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2 text-sm text-text-muted">
          <Users size={16} />
          <span>{members.length}</span>
        </div>
        <div className="flex flex-wrap gap-2">
          {canMatrix ? (
            <Button
              variant="outline"
              size="sm"
              onClick={() => setShowMatrix((v) => !v)}
            >
              <Shield size={14} />
              {t("users.permissionMatrix")}
            </Button>
          ) : null}
          {canManage ? (
            <Button size="sm" onClick={openCreate}>
              <Plus size={14} />
              {t("users.addUser")}
            </Button>
          ) : null}
        </div>
      </div>

      {showMatrix && canMatrix ? <PermissionMatrixPanel /> : null}

      {loading ? (
        <div className="py-12 text-center text-sm text-text-muted">
          {t("common.loading")}
        </div>
      ) : members.length === 0 ? (
        <div className="rounded-xl border border-dashed border-border-light py-12 text-center text-sm text-text-muted">
          {t("users.noUsers")}
        </div>
      ) : (
        <>
          <div className="hidden overflow-x-auto rounded-xl border border-border-light md:block">
            <table className="min-w-full text-sm">
              <thead>
                <tr className="border-b border-border-light bg-bg-secondary/50 text-text-muted">
                  <th className="px-4 py-3 text-start">
                    {t("users.fullName")}
                  </th>
                  <th className="px-4 py-3 text-start">{t("users.email")}</th>
                  <th className="px-4 py-3 text-start">{t("users.role")}</th>
                  <th className="px-4 py-3 text-start">{t("common.status")}</th>
                  {canManage ? (
                    <th className="px-4 py-3 text-end">{t("common.save")}</th>
                  ) : null}
                </tr>
              </thead>
              <tbody>
                {members.map((member) => (
                  <tr
                    key={member.id}
                    className="border-t border-border-light/70"
                  >
                    <td className="px-4 py-3 font-medium">
                      {member.full_name}
                    </td>
                    <td className="px-4 py-3 text-text-secondary">
                      {member.email}
                    </td>
                    <td className="px-4 py-3">{roleLabel(member.role, t)}</td>
                    <td className="px-4 py-3">
                      <Badge variant={member.is_active ? "success" : "default"}>
                        {member.is_active
                          ? t("users.active")
                          : t("users.inactive")}
                      </Badge>
                    </td>
                    {canManage ? (
                      <td className="px-4 py-3">
                        <div className="flex justify-end gap-1">
                          <Button
                            variant="ghost"
                            size="sm"
                            onClick={() => openEdit(member)}
                            disabled={member.id === currentUser.id}
                          >
                            <Pencil size={14} />
                          </Button>
                          {canReset ? (
                            <Button
                              variant="ghost"
                              size="sm"
                              onClick={() => openPassword(member)}
                            >
                              <KeyRound size={14} />
                            </Button>
                          ) : null}
                          <Button
                            variant="ghost"
                            size="sm"
                            onClick={() => toggleActive(member)}
                            disabled={member.id === currentUser.id}
                          >
                            {member.is_active ? (
                              <UserX size={14} />
                            ) : (
                              <UserCheck size={14} />
                            )}
                          </Button>
                        </div>
                      </td>
                    ) : null}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="grid gap-3 md:hidden">
            {members.map((member) => (
              <div
                key={member.id}
                className="rounded-xl border border-border-light bg-bg-card p-4 shadow-sm"
              >
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <div className="font-medium">{member.full_name}</div>
                    <div className="text-xs text-text-muted">
                      {member.email}
                    </div>
                  </div>
                  <Badge variant={member.is_active ? "success" : "default"}>
                    {member.is_active ? t("users.active") : t("users.inactive")}
                  </Badge>
                </div>
                <div className="mt-2 text-sm text-text-secondary">
                  {roleLabel(member.role, t)}
                </div>
                {canManage && member.id !== currentUser.id ? (
                  <div className="mt-3 flex flex-wrap gap-2">
                    <Button
                      variant="outline"
                      size="sm"
                      onClick={() => openEdit(member)}
                    >
                      {t("users.editUser")}
                    </Button>
                    {canReset ? (
                      <Button
                        variant="outline"
                        size="sm"
                        onClick={() => openPassword(member)}
                      >
                        {t("users.resetPassword")}
                      </Button>
                    ) : null}
                  </div>
                ) : null}
              </div>
            ))}
          </div>
        </>
      )}

      <AnimatePresence>
        {dialog ? (
          <motion.div
            className="fixed inset-0 z-50 flex items-center justify-center p-4"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
          >
            <button
              type="button"
              className="absolute inset-0 bg-black/50"
              aria-label="Close"
              onClick={closeDialog}
            />
            <motion.form
              onSubmit={handleSubmit}
              className="relative z-10 w-full max-w-md rounded-2xl border border-border-light bg-bg-primary p-6 shadow-xl"
              initial={{ scale: 0.96, opacity: 0 }}
              animate={{ scale: 1, opacity: 1 }}
              exit={{ scale: 0.96, opacity: 0 }}
            >
              <div className="mb-4 flex items-center justify-between">
                <h3 className="text-lg font-semibold">
                  {dialog === "create"
                    ? t("users.addUser")
                    : dialog === "edit"
                      ? t("users.editUser")
                      : t("users.resetPassword")}
                </h3>
                <button
                  type="button"
                  onClick={closeDialog}
                  className="text-text-muted"
                >
                  <X size={18} />
                </button>
              </div>

              {dialog !== "password" ? (
                <>
                  <div className="space-y-3">
                    <div>
                      <Input
                        value={fullName}
                        onChange={(e) => setFullName(e.target.value)}
                        required
                        placeholder={t("users.fullName")}
                      />
                    </div>
                    <div>
                      <Input
                        type="email"
                        value={email}
                        onChange={(e) => setEmail(e.target.value)}
                        required
                        placeholder={t("users.email")}
                      />
                    </div>
                    <label className="block text-sm font-medium">
                      {t("users.role")}
                    </label>
                    <select
                      className={nativeSelectClassName}
                      value={role}
                      onChange={(e) => setRole(e.target.value as UserRole)}
                    >
                      {TENANT_ROLE_PICKER_OPTIONS.map((r) => (
                        <option key={r} value={r}>
                          {roleLabel(r, t)}
                        </option>
                      ))}
                    </select>
                  </div>
                  {dialog === "create" ? (
                    <div className="mt-3">
                      <PasswordField
                        id="create-password"
                        label={t("users.newPassword")}
                        value={password}
                        onChange={setPassword}
                        t={t}
                      />
                    </div>
                  ) : null}
                </>
              ) : (
                <PasswordField
                  id="reset-password"
                  label={t("users.newPassword")}
                  value={password}
                  onChange={setPassword}
                  t={t}
                />
              )}

              <div className="mt-6 flex justify-end gap-2">
                <Button type="button" variant="outline" onClick={closeDialog}>
                  {t("common.cancel")}
                </Button>
                <Button type="submit" disabled={submitting}>
                  {t("common.save")}
                </Button>
              </div>
            </motion.form>
          </motion.div>
        ) : null}
      </AnimatePresence>
    </div>
  );
}
