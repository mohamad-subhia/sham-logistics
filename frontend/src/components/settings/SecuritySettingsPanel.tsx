"use client";

import { FormEvent, useCallback, useEffect, useMemo, useState } from "react";
import { Monitor, Shield, Smartphone } from "lucide-react";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { FormAlert } from "@/components/ui/FormAlert";
import { PasswordInput } from "@/components/ui/PasswordInput";
import { SectionCard } from "@/components/ui/SectionCard";
import { useLanguage } from "@/context/LanguageContext";
import {
  changePassword,
  listSessions,
  revokeOtherSessions,
  revokeSession,
  type SessionInfo,
} from "@/lib/api/authApi";
import {
  confirmPasswordError,
  passwordsMatch as passwordsMatchFn,
} from "@/lib/confirmPassword";
import { apiErrorFromUnknown, formatDate } from "@/lib/utils";
import { clearTokens } from "@/lib/auth";
import { useRouter } from "next/navigation";

function getPasswordScore(password: string): number {
  let score = 0;
  if (password.length >= 8) score++;
  if (/[A-Z]/.test(password)) score++;
  if (/[0-9]/.test(password)) score++;
  if (/[^A-Za-z0-9]/.test(password)) score++;
  return score;
}

export function SecuritySettingsPanel() {
  const { t, language } = useLanguage();
  const router = useRouter();

  const [sessions, setSessions] = useState<SessionInfo[]>([]);
  const [sessionsLoading, setSessionsLoading] = useState(true);
  const [sessionError, setSessionError] = useState<string | null>(null);
  const [revokingId, setRevokingId] = useState<string | null>(null);

  const [oldPassword, setOldPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [pwdError, setPwdError] = useState<string | null>(null);
  const [pwdSuccess, setPwdSuccess] = useState(false);
  const [pwdLoading, setPwdLoading] = useState(false);

  const score = useMemo(() => getPasswordScore(newPassword), [newPassword]);
  const match = passwordsMatchFn(newPassword, confirmPassword);
  const confirmError = confirmPasswordError(newPassword, confirmPassword, {
    required: t("auth.register.confirmRequired"),
    mismatch: t("auth.register.passwordMismatch"),
  });

  const loadSessions = useCallback(async () => {
    setSessionsLoading(true);
    setSessionError(null);
    try {
      setSessions(await listSessions());
    } catch (err: unknown) {
      setSessionError(
        apiErrorFromUnknown(err, t("security.sessions.loadFailed")),
      );
    } finally {
      setSessionsLoading(false);
    }
  }, [t]);

  useEffect(() => {
    void loadSessions();
  }, [loadSessions]);

  async function handleChangePassword(e: FormEvent) {
    e.preventDefault();
    setPwdError(null);
    setPwdSuccess(false);
    if (confirmError || score < 2) {
      setPwdError(t("auth.register.weakPassword"));
      return;
    }
    setPwdLoading(true);
    try {
      await changePassword(oldPassword, newPassword, confirmPassword);
      setPwdSuccess(true);
      setOldPassword("");
      setNewPassword("");
      setConfirmPassword("");
      clearTokens();
      router.push("/login?passwordChanged=1");
    } catch (err: unknown) {
      setPwdError(apiErrorFromUnknown(err, t("security.password.failed")));
    } finally {
      setPwdLoading(false);
    }
  }

  async function handleRevoke(id: string) {
    setRevokingId(id);
    try {
      await revokeSession(id);
      await loadSessions();
    } catch (err: unknown) {
      setSessionError(
        apiErrorFromUnknown(err, t("security.sessions.revokeFailed")),
      );
    } finally {
      setRevokingId(null);
    }
  }

  async function handleRevokeOthers() {
    setRevokingId("others");
    try {
      await revokeOtherSessions();
      await loadSessions();
    } catch (err: unknown) {
      setSessionError(
        apiErrorFromUnknown(err, t("security.sessions.revokeFailed")),
      );
    } finally {
      setRevokingId(null);
    }
  }

  return (
    <div className="space-y-6">
      <SectionCard
        title={t("security.password.title")}
        description={t("security.password.desc")}
      >
        {pwdError ? (
          <FormAlert tone="error" className="mb-4">
            {pwdError}
          </FormAlert>
        ) : null}
        {pwdSuccess ? (
          <FormAlert tone="success" className="mb-4">
            {t("security.password.success")}
          </FormAlert>
        ) : null}
        <form onSubmit={handleChangePassword} className="space-y-4 max-w-lg">
          <div>
            <label className="mb-1 block text-sm font-medium">
              {t("security.password.current")}
            </label>
            <PasswordInput
              value={oldPassword}
              onChange={setOldPassword}
              autoComplete="current-password"
              showLabel={t("users.password.show")}
              hideLabel={t("users.password.hide")}
            />
          </div>
          <div>
            <label className="mb-1 block text-sm font-medium">
              {t("security.password.new")}
            </label>
            <PasswordInput
              value={newPassword}
              onChange={setNewPassword}
              autoComplete="new-password"
              showLabel={t("users.password.show")}
              hideLabel={t("users.password.hide")}
            />
          </div>
          <div>
            <label className="mb-1 block text-sm font-medium">
              {t("auth.register.confirmPassword")}
            </label>
            <PasswordInput
              value={confirmPassword}
              onChange={setConfirmPassword}
              autoComplete="new-password"
              showLabel={t("users.password.show")}
              hideLabel={t("users.password.hide")}
            />
            {confirmError ? (
              <p className="mt-1 text-xs text-status-danger">{confirmError}</p>
            ) : null}
          </div>
          <Button
            type="submit"
            isLoading={pwdLoading}
            disabled={pwdLoading || !match || score < 2 || !oldPassword}
          >
            {t("security.password.submit")}
          </Button>
        </form>
      </SectionCard>

      <SectionCard
        title={t("security.sessions.title")}
        description={t("security.sessions.desc")}
      >
        {sessionError ? (
          <FormAlert tone="error" className="mb-4">
            {sessionError}
          </FormAlert>
        ) : null}
        {sessionsLoading ? (
          <p className="text-sm text-text-muted">{t("common.loading")}</p>
        ) : sessions.length === 0 ? (
          <p className="text-sm text-text-muted">
            {t("security.sessions.empty")}
          </p>
        ) : (
          <ul className="space-y-3">
            {sessions.map((s) => (
              <li
                key={s.id}
                className="flex flex-col gap-3 rounded-xl border border-border-light bg-bg-secondary/50 p-4 sm:flex-row sm:items-center sm:justify-between"
              >
                <div className="flex min-w-0 items-start gap-3">
                  {s.device === "Mobile" ? (
                    <Smartphone
                      className="mt-0.5 shrink-0 text-accent"
                      size={18}
                    />
                  ) : (
                    <Monitor
                      className="mt-0.5 shrink-0 text-accent"
                      size={18}
                    />
                  )}
                  <div className="min-w-0">
                    <p className="font-medium text-text-primary">
                      {s.browser} · {s.device}
                      {s.is_current ? (
                        <span className="ms-2 text-xs text-status-success">
                          {t("security.sessions.current")}
                        </span>
                      ) : null}
                    </p>
                    <p className="text-xs text-text-muted truncate">
                      {s.ip_address || "—"} ·{" "}
                      {formatDate(
                        s.last_seen_at || s.created_at,
                        "long",
                        language,
                      )}
                    </p>
                  </div>
                </div>
                {!s.is_current ? (
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    className="shrink-0 min-h-[44px]"
                    isLoading={revokingId === s.id}
                    disabled={revokingId !== null}
                    onClick={() => void handleRevoke(s.id)}
                  >
                    {t("security.sessions.revoke")}
                  </Button>
                ) : null}
              </li>
            ))}
          </ul>
        )}
        {sessions.length > 1 ? (
          <Button
            type="button"
            variant="ghost"
            size="sm"
            className="mt-4 min-h-[44px]"
            isLoading={revokingId === "others"}
            disabled={revokingId !== null}
            onClick={() => void handleRevokeOthers()}
          >
            {t("security.sessions.revokeOthers")}
          </Button>
        ) : null}
      </SectionCard>

      <Card className="border-dashed border-border-light p-5">
        <div className="flex items-start gap-3">
          <Shield className="shrink-0 text-text-muted" size={20} />
          <div>
            <h3 className="font-semibold">{t("security.mfa.title")}</h3>
            <p className="mt-1 text-sm text-text-secondary">
              {t("security.mfa.desc")}
            </p>
            <Button
              type="button"
              variant="outline"
              size="sm"
              className="mt-3"
              disabled
            >
              {t("security.mfa.comingSoon")}
            </Button>
          </div>
        </div>
      </Card>
    </div>
  );
}
