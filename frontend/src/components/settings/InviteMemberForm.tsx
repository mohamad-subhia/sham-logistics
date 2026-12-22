"use client";

import { useState } from "react";
import { UserPlus } from "lucide-react";

import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";
import { PasswordInput } from "@/components/ui/PasswordInput";
import { useLanguage } from "@/context/LanguageContext";
import { apiClient } from "@/lib/api";
import { apiErrorFromUnknown } from "@/lib/utils";
import { isValidEmail, trimValue } from "@/lib/formValidation";
import { TENANT_ROLE_PICKER_OPTIONS } from "@/lib/userPermissions";
import {
  type InvitableMemberRole,
  translateRoleLabel,
} from "@/lib/settingsPermissions";
import { nativeSelectClassName } from "@/lib/formStyles";

interface InviteMemberFormProps {
  onInvited: () => void;
}

export function InviteMemberForm({ onInvited }: InviteMemberFormProps) {
  const { t } = useLanguage();
  const [email, setEmail] = useState("");
  const [fullName, setFullName] = useState("");
  const [password, setPassword] = useState("");
  const [role, setRole] = useState<InvitableMemberRole>("customer");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});
  const [success, setSuccess] = useState(false);

  function validate(): boolean {
    const next: Record<string, string> = {};
    const trimmedEmail = trimValue(email);
    if (!trimmedEmail) {
      next.email = t("validation.required");
    } else if (!isValidEmail(trimmedEmail)) {
      next.email = t("validation.email");
    }
    if (trimValue(fullName).length < 2) {
      next.fullName = t("settings.invite.validation.name");
    }
    if (password.length < 8) {
      next.password = t("settings.invite.validation.passwordLength");
    } else if (!/[A-Z]/.test(password)) {
      next.password = t("settings.invite.validation.passwordUpper");
    } else if (!/\d/.test(password)) {
      next.password = t("settings.invite.validation.passwordDigit");
    }
    setFieldErrors(next);
    return Object.keys(next).length === 0;
  }

  async function handleSubmit() {
    setSuccess(false);
    setError(null);
    if (!validate()) return;
    if (!TENANT_ROLE_PICKER_OPTIONS.includes(role)) {
      setError(t("security.actionNotAllowed"));
      return;
    }

    setSubmitting(true);
    try {
      await apiClient.inviteTenantMember({
        email: email.trim(),
        full_name: fullName.trim(),
        password,
        role,
      });
      setEmail("");
      setFullName("");
      setPassword("");
      setRole("customer");
      setSuccess(true);
      onInvited();
    } catch (err: unknown) {
      setError(apiErrorFromUnknown(err, t("settings.invite.failed")));
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="space-y-4 rounded-xl border border-border-light bg-bg-secondary/30 p-4">
      <div className="flex items-center gap-2 text-sm font-semibold text-text-primary">
        <UserPlus size={16} className="text-accent" />
        {t("settings.invite.title")}
      </div>
      <p className="text-xs text-text-muted">{t("settings.invite.desc")}</p>

      {error && (
        <div
          className="rounded-lg border border-status-danger/30 bg-status-danger/10 px-3 py-2 text-sm text-status-danger"
          role="alert"
        >
          {error}
        </div>
      )}
      {success && (
        <div className="rounded-lg border border-status-success/30 bg-status-success/10 px-3 py-2 text-sm text-status-success">
          {t("settings.invite.success")}
        </div>
      )}

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
        <Field label={t("common.email")} error={fieldErrors.email}>
          <Input
            type="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            disabled={submitting}
            autoComplete="off"
            placeholder={t("common.email")}
          />
        </Field>
        <Field label={t("common.name")} error={fieldErrors.fullName}>
          <Input
            value={fullName}
            onChange={(e) => setFullName(e.target.value)}
            disabled={submitting}
            autoComplete="off"
            placeholder={t("common.name")}
          />
        </Field>
        <Field
          label={t("settings.invite.password")}
          error={fieldErrors.password}
        >
          <PasswordInput
            value={password}
            onChange={setPassword}
            disabled={submitting}
            autoComplete="new-password"
            placeholder={t("settings.invite.password")}
            showLabel={t("users.password.show")}
            hideLabel={t("users.password.hide")}
          />
        </Field>
        <Field label={t("common.role")}>
          <select
            className={nativeSelectClassName}
            value={role}
            onChange={(e) => setRole(e.target.value as InvitableMemberRole)}
            disabled={submitting}
          >
            {TENANT_ROLE_PICKER_OPTIONS.map((r) => (
              <option key={r} value={r}>
                {translateRoleLabel(r, t)}
              </option>
            ))}
          </select>
        </Field>
      </div>

      <div className="flex justify-end">
        <Button
          type="button"
          size="sm"
          isLoading={submitting}
          disabled={submitting}
          onClick={() => void handleSubmit()}
        >
          {t("settings.invite.submit")}
        </Button>
      </div>
    </div>
  );
}

function Field({
  label,
  error,
  children,
}: {
  label: string;
  error?: string;
  children: React.ReactNode;
}) {
  return (
    <label className="block space-y-1.5">
      <span className="text-[11px] font-semibold uppercase tracking-[0.14em] text-text-muted">
        {label}
      </span>
      {children}
      {error ? (
        <span className="text-xs text-status-danger">{error}</span>
      ) : null}
    </label>
  );
}
