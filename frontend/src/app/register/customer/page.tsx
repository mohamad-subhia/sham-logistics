"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState, FormEvent, useMemo } from "react";
import { motion } from "framer-motion";
import { ArrowRight, ArrowLeft, Lock, Mail, User2 } from "lucide-react";
import { AuthFormBrand } from "@/components/auth/AuthFormBrand";
import { AuthMediaPanel } from "@/components/auth/AuthMediaPanel";
import { SocialAuthButtons } from "@/components/auth/SocialAuthButtons";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";
import { PasswordInput } from "@/components/ui/PasswordInput";
import { LanguageSwitcher } from "@/components/ui/LanguageSwitcher";
import {
  confirmPasswordError,
  passwordsMatch as passwordsMatchFn,
} from "@/lib/confirmPassword";
import { useAuth } from "@/context/AuthContext";
import { useLanguage } from "@/context/LanguageContext";
import { getRoleRedirect } from "@/lib/auth";
import { apiErrorFromUnknown } from "@/lib/utils";
import { isNonEmpty, isValidEmail, trimValue } from "@/lib/formValidation";
import { FormAlert } from "@/components/ui/FormAlert";
import { cdnAssetUrl } from "@/lib/cdn";

function getPasswordScore(password: string): number {
  let score = 0;
  if (password.length >= 8) score++;
  if (/[A-Z]/.test(password)) score++;
  if (/[0-9]/.test(password)) score++;
  if (/[^A-Za-z0-9]/.test(password)) score++;
  return score;
}

export default function RegisterCustomerPortalPage() {
  const router = useRouter();
  const { registerPortal } = useAuth();
  const { t, language } = useLanguage();
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});
  const [isSubmitting, setIsSubmitting] = useState(false);

  const score = useMemo(() => getPasswordScore(password), [password]);
  const passwordsMatch = passwordsMatchFn(password, confirmPassword);
  const confirmError = confirmPasswordError(password, confirmPassword, {
    required: t("auth.register.confirmRequired"),
    mismatch: t("auth.register.passwordMismatch"),
  });

  function validate(): boolean {
    const next: Record<string, string> = {};
    if (trimValue(fullName).length < 2) {
      next.fullName = t("validation.nameMin");
    }
    const trimmedEmail = trimValue(email);
    if (!trimmedEmail) {
      next.email = t("validation.required");
    } else if (!isValidEmail(trimmedEmail)) {
      next.email = t("validation.email");
    }
    if (!isNonEmpty(password)) {
      next.password = t("validation.passwordRequired");
    }
    if (password !== confirmPassword) {
      next.confirmPassword = t("auth.register.passwordMismatch");
    } else if (!confirmPassword) {
      next.confirmPassword = t("auth.register.confirmRequired");
    }
    setFieldErrors(next);
    return Object.keys(next).length === 0;
  }

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    if (!validate()) return;

    if (score < 2) {
      setError(t("auth.register.weakPassword"));
      return;
    }

    setIsSubmitting(true);
    try {
      const registered = await registerPortal(
        trimValue(email),
        password,
        trimValue(fullName),
      );
      router.push(getRoleRedirect(registered));
    } catch (err: unknown) {
      setError(apiErrorFromUnknown(err, t("auth.register.error")));
    } finally {
      setIsSubmitting(false);
    }
  }

  const HomeArrow = language === "ar" ? ArrowRight : ArrowLeft;
  const pad = language === "ar" ? "pr-10" : "pl-10";
  const iconSide = language === "ar" ? "right-3" : "left-3";

  const videoSrc =
    language === "ar"
      ? cdnAssetUrl("/videos/delivery_ar.mp4")
      : cdnAssetUrl("/videos/delivery_en.mp4");
  const fallbackSrc =
    language === "ar"
      ? cdnAssetUrl("/images/landingpage_ar.png")
      : cdnAssetUrl("/images/landingpage_en.png");

  return (
    <div className="min-h-screen overflow-x-hidden bg-bg-primary lg:grid lg:h-screen lg:min-h-0 lg:grid-cols-2 lg:overflow-hidden">
      <AuthMediaPanel
        kind="video"
        src={videoSrc}
        fallbackSrc={fallbackSrc}
        alt={t("auth.register.customer.title")}
        variant="card3d"
        showBrand={false}
        fitMode="contain"
        objectPosition="center center"
        badges={["liveTracking", "qrReady"]}
      />

      <div className="relative flex min-h-screen flex-col overflow-x-hidden overflow-y-auto lg:h-full lg:min-h-0">
        <div className="flex shrink-0 items-center justify-between px-4 pb-2 pt-6 sm:px-6">
          <Link
            href="/login"
            className="flex items-center gap-2 text-text-secondary transition-colors hover:text-accent"
          >
            <HomeArrow size={18} />
            <span className="text-sm">{t("auth.login.backHome")}</span>
          </Link>
          <LanguageSwitcher variant="compact" />
        </div>

        <div className="flex flex-1 items-start justify-center px-4 pb-10 pt-6 sm:px-6 sm:pt-8 lg:pt-10">
          <motion.div
            initial={{ opacity: 0, y: 24 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.5, ease: "easeOut" }}
            className="w-full max-w-lg"
          >
            <div className="glass rounded-2xl border border-border-light p-6 shadow-2xl sm:p-8">
              <div className="mb-7 text-center">
                <AuthFormBrand className="mb-6" />
                <h1 className="text-2xl font-bold">
                  {t("auth.register.customer.title")}
                </h1>
                <p className="mt-2 text-sm text-text-secondary">
                  {t("auth.register.customer.subtitle")}
                </p>
              </div>

              {error && (
                <FormAlert tone="error" className="mb-4">
                  {error}
                </FormAlert>
              )}

              <form onSubmit={handleSubmit} className="space-y-5">
                <div>
                  <div className="relative">
                    <User2
                      size={16}
                      className={`absolute ${iconSide} top-1/2 -translate-y-1/2 text-text-muted`}
                    />
                    <Input
                      value={fullName}
                      onChange={(e) => setFullName(e.target.value)}
                      disabled={isSubmitting}
                      placeholder={t("auth.register.fullName")}
                      className={`w-full ${pad}`}
                    />
                  </div>
                  {fieldErrors.fullName ? (
                    <p className="mt-1 text-xs text-status-danger">
                      {fieldErrors.fullName}
                    </p>
                  ) : null}
                </div>

                <div>
                  <div className="relative">
                    <Mail
                      size={16}
                      className={`absolute ${iconSide} top-1/2 -translate-y-1/2 text-text-muted`}
                    />
                    <Input
                      type="email"
                      autoComplete="email"
                      value={email}
                      onChange={(e) => setEmail(e.target.value)}
                      disabled={isSubmitting}
                      placeholder={t("auth.login.email")}
                      className={`w-full ${pad}`}
                    />
                  </div>
                  {fieldErrors.email ? (
                    <p className="mt-1 text-xs text-status-danger">
                      {fieldErrors.email}
                    </p>
                  ) : null}
                </div>

                <div>
                  <div className="relative">
                    <Lock
                      size={16}
                      className={`absolute ${iconSide} top-1/2 -translate-y-1/2 text-text-muted`}
                    />
                    <PasswordInput
                      autoComplete="new-password"
                      value={password}
                      onChange={setPassword}
                      disabled={isSubmitting}
                      placeholder={t("auth.login.password")}
                      className={`w-full ${pad}`}
                      showLabel={t("users.password.show")}
                      hideLabel={t("users.password.hide")}
                    />
                  </div>
                  {fieldErrors.password ? (
                    <p className="mt-1 text-xs text-status-danger">
                      {fieldErrors.password}
                    </p>
                  ) : null}
                </div>

                <div>
                  <div className="relative">
                    <Lock
                      size={16}
                      className={`absolute ${iconSide} top-1/2 -translate-y-1/2 text-text-muted`}
                    />
                    <PasswordInput
                      autoComplete="new-password"
                      value={confirmPassword}
                      onChange={setConfirmPassword}
                      disabled={isSubmitting}
                      placeholder={t("auth.register.confirmPassword")}
                      className={`w-full ${pad} ${confirmError ? "border-status-danger" : ""}`}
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
                  size="lg"
                  isLoading={isSubmitting}
                  disabled={isSubmitting || !passwordsMatch || score < 2}
                  className="w-full"
                >
                  {t("auth.register.customer.submit")}
                </Button>
              </form>

              <SocialAuthButtons intent="customer" />

              <p className="mt-6 text-center text-sm text-text-secondary">
                {t("auth.register.customer.runningLogistics")}{" "}
                <Link href="/register" className="text-accent hover:underline">
                  {t("auth.register.customer.registerCompany")}
                </Link>
              </p>
            </div>
          </motion.div>
        </div>
      </div>
    </div>
  );
}
