"use client";

import Link from "next/link";
import { FormEvent, useMemo, useState, Suspense } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { motion } from "framer-motion";
import { ArrowLeft, ArrowRight, Lock } from "lucide-react";
import { AuthFormBrand } from "@/components/auth/AuthFormBrand";
import { Button } from "@/components/ui/Button";
import { PasswordInput } from "@/components/ui/PasswordInput";
import { LanguageSwitcher } from "@/components/ui/LanguageSwitcher";
import { FormAlert } from "@/components/ui/FormAlert";
import { useLanguage } from "@/context/LanguageContext";
import { resetPassword } from "@/lib/api/authApi";
import { apiErrorFromUnknown } from "@/lib/utils";
import {
  confirmPasswordError,
  passwordsMatch as passwordsMatchFn,
} from "@/lib/confirmPassword";

function getPasswordScore(password: string): number {
  let score = 0;
  if (password.length >= 8) score++;
  if (/[A-Z]/.test(password)) score++;
  if (/[0-9]/.test(password)) score++;
  if (/[^A-Za-z0-9]/.test(password)) score++;
  return score;
}

function ResetPasswordForm() {
  const router = useRouter();
  const params = useSearchParams();
  const token = params.get("token") || "";
  const { t, language } = useLanguage();
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const score = useMemo(() => getPasswordScore(password), [password]);
  const match = passwordsMatchFn(password, confirm);
  const confirmError = confirmPasswordError(password, confirm, {
    required: t("auth.register.confirmRequired"),
    mismatch: t("auth.register.passwordMismatch"),
  });

  const HomeArrow = language === "ar" ? ArrowRight : ArrowLeft;
  const pad = language === "ar" ? "pr-10" : "pl-10";
  const iconSide = language === "ar" ? "right-3" : "left-3";

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    if (!token) {
      setError(t("auth.reset.missingToken"));
      return;
    }
    if (confirmError || score < 2) {
      setError(t("auth.register.weakPassword"));
      return;
    }
    setLoading(true);
    try {
      await resetPassword(token, password, confirm);
      router.push("/login?reset=1");
    } catch (err: unknown) {
      setError(apiErrorFromUnknown(err, t("auth.reset.error")));
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="min-h-screen bg-bg-primary px-4 py-8">
      <div className="mx-auto flex max-w-md flex-col gap-6">
        <div className="flex items-center justify-between">
          <Link
            href="/login"
            className="flex items-center gap-2 text-sm text-text-secondary hover:text-accent"
          >
            <HomeArrow size={16} />
            {t("auth.forgot.backLogin")}
          </Link>
          <LanguageSwitcher variant="compact" />
        </div>

        <motion.div
          initial={{ opacity: 0, y: 16 }}
          animate={{ opacity: 1, y: 0 }}
          className="glass rounded-2xl border border-border-light p-6 sm:p-8"
        >
          <AuthFormBrand className="mb-6" />
          <h1 className="text-xl font-bold">{t("auth.reset.title")}</h1>
          <p className="mt-2 text-sm text-text-secondary">
            {t("auth.reset.subtitle")}
          </p>

          {error ? (
            <FormAlert tone="error" className="mt-4">
              {error}
            </FormAlert>
          ) : null}

          <form onSubmit={handleSubmit} className="mt-6 space-y-4">
            <div>
              <label className="mb-2 block text-sm font-medium text-text-secondary">
                {t("auth.login.password")}
              </label>
              <div className="relative">
                <Lock
                  size={16}
                  className={`absolute ${iconSide} top-1/2 -translate-y-1/2 text-text-muted z-10`}
                />
                <PasswordInput
                  value={password}
                  onChange={setPassword}
                  autoComplete="new-password"
                  disabled={loading}
                  className={`w-full ${pad}`}
                  showLabel={t("users.password.show")}
                  hideLabel={t("users.password.hide")}
                />
              </div>
            </div>
            <div>
              <label className="mb-2 block text-sm font-medium text-text-secondary">
                {t("auth.register.confirmPassword")}
              </label>
              <div className="relative">
                <Lock
                  size={16}
                  className={`absolute ${iconSide} top-1/2 -translate-y-1/2 text-text-muted z-10`}
                />
                <PasswordInput
                  value={confirm}
                  onChange={setConfirm}
                  autoComplete="new-password"
                  disabled={loading}
                  className={`w-full ${pad}`}
                  showLabel={t("users.password.show")}
                  hideLabel={t("users.password.hide")}
                />
              </div>
              {confirmError ? (
                <p className="mt-1 text-xs text-status-danger">
                  {confirmError}
                </p>
              ) : null}
            </div>
            <Button
              type="submit"
              className="w-full"
              size="lg"
              isLoading={loading}
              disabled={loading || !match || score < 2 || !token}
            >
              {t("auth.reset.submit")}
            </Button>
          </form>
        </motion.div>
      </div>
    </div>
  );
}

export default function ResetPasswordPage() {
  return (
    <Suspense fallback={<div className="min-h-screen bg-bg-primary" />}>
      <ResetPasswordForm />
    </Suspense>
  );
}
