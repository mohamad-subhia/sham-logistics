"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState, FormEvent } from "react";
import { motion } from "framer-motion";
import { Lock, Mail, ArrowRight, ArrowLeft } from "lucide-react";
import { AuthFormBrand } from "@/components/auth/AuthFormBrand";
import { AuthMediaPanel } from "@/components/auth/AuthMediaPanel";
import { SocialAuthButtons } from "@/components/auth/SocialAuthButtons";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";
import { PasswordInput } from "@/components/ui/PasswordInput";
import { LanguageSwitcher } from "@/components/ui/LanguageSwitcher";
import { useAuth } from "@/context/AuthContext";
import { useLanguage } from "@/context/LanguageContext";
import { getRoleRedirect } from "@/lib/auth";
import { apiErrorFromUnknown } from "@/lib/utils";
import { isNonEmpty, isValidEmail, trimValue } from "@/lib/formValidation";
import { FormAlert } from "@/components/ui/FormAlert";
import { cdnAssetUrl } from "@/lib/cdn";

export default function LoginPage() {
  const router = useRouter();
  const { login } = useAuth();
  const { t, language } = useLanguage();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});
  const [isSubmitting, setIsSubmitting] = useState(false);

  function validate(): boolean {
    const next: Record<string, string> = {};
    const trimmedEmail = trimValue(email);
    if (!trimmedEmail) {
      next.email = t("validation.required");
    } else if (!isValidEmail(trimmedEmail)) {
      next.email = t("validation.email");
    }
    if (!isNonEmpty(password)) {
      next.password = t("validation.passwordRequired");
    }
    setFieldErrors(next);
    return Object.keys(next).length === 0;
  }

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    if (!validate()) return;

    setIsSubmitting(true);
    try {
      const loggedIn = await login(trimValue(email), password.trim());
      router.push(getRoleRedirect(loggedIn));
    } catch (err: unknown) {
      setError(apiErrorFromUnknown(err, t("auth.login.error")));
    } finally {
      setIsSubmitting(false);
    }
  }

  const HomeArrow = language === "ar" ? ArrowRight : ArrowLeft;
  const pad = language === "ar" ? "pr-10" : "pl-10";
  const iconSide = language === "ar" ? "right-3" : "left-3";

  const imageSrc =
    language === "ar"
      ? cdnAssetUrl("/images/landingpage_ar.png")
      : cdnAssetUrl("/images/landingpage_en.png");

  const mediaFooter = (
    <>
      <div className="mb-4 inline-flex items-center gap-2 rounded-full border border-accent/30 bg-accent/10 px-3 py-1 text-[11px] font-semibold text-accent">
        {t("auth.login.visual.badge")}
      </div>
      <h2 className="mb-3 text-2xl font-extrabold leading-tight text-text-primary xl:text-3xl">
        {t("auth.login.visual.title")}
      </h2>
      <ul className="space-y-2 text-sm text-text-secondary">
        {[1, 2, 3].map((i) => (
          <li key={i} className="flex items-start gap-2">
            <span className="mt-1.5 h-2 w-2 shrink-0 rounded-full bg-accent" />
            <span>{t(`auth.login.visual.item.${i}`)}</span>
          </li>
        ))}
      </ul>
    </>
  );

  return (
    <div className="min-h-screen overflow-x-hidden bg-bg-primary lg:grid lg:h-screen lg:min-h-0 lg:grid-cols-2 lg:overflow-hidden">
      <AuthMediaPanel
        kind="image"
        src={imageSrc}
        alt={t("auth.login.visual.title")}
        fitMode="cover"
        objectPosition="center 26%"
        overlay="dark"
        variant="fullBleed"
        showBrand={false}
        footer={mediaFooter}
      />

      <div className="relative flex min-h-screen flex-col overflow-x-hidden overflow-y-auto lg:h-full lg:min-h-0">
        <div className="absolute inset-0 -z-10">
          <div className="absolute inset-0 bg-[radial-gradient(ellipse_at_top,_rgba(16,79,59,0.18),_transparent_60%)] dark:bg-[radial-gradient(ellipse_at_top,_rgba(16,79,59,0.4),_transparent_60%)]" />
          <div className="absolute inset-0 bg-[radial-gradient(ellipse_at_bottom,_rgba(200,169,81,0.12),_transparent_70%)] dark:bg-[radial-gradient(ellipse_at_bottom,_rgba(200,169,81,0.08),_transparent_70%)]" />
        </div>

        <div className="flex shrink-0 items-center justify-between px-4 pb-2 pt-6 sm:px-6">
          <Link
            href="/"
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
            className="w-full max-w-md"
          >
            <div className="glass rounded-2xl border border-border-light p-6 shadow-2xl sm:p-8">
              <div className="mb-7 text-center">
                <AuthFormBrand className="mb-6" />
                <h1 className="text-2xl font-bold">{t("auth.login.title")}</h1>
                <p className="mt-2 text-sm text-text-secondary">
                  {t("auth.login.subtitle")}
                </p>
              </div>

              {error && (
                <FormAlert tone="error" className="mb-4">
                  {error}
                </FormAlert>
              )}

              <form onSubmit={handleSubmit} className="space-y-5">
                <div>
                  <label className="mb-2 block text-sm font-medium text-text-secondary">
                    {t("auth.login.email")}
                  </label>
                  <div className="relative">
                    <Mail
                      size={16}
                      className={`absolute ${iconSide} top-1/2 -translate-y-1/2 text-text-muted`}
                    />
                    <Input
                      type="email"
                      autoComplete="email"
                      placeholder={t("auth.login.emailPlaceholder")}
                      value={email}
                      onChange={(e) => setEmail(e.target.value)}
                      disabled={isSubmitting}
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
                  <label className="mb-2 block text-sm font-medium text-text-secondary">
                    {t("auth.login.password")}
                  </label>
                  <div className="relative">
                    <Lock
                      size={16}
                      className={`absolute ${iconSide} top-1/2 -translate-y-1/2 text-text-muted`}
                    />
                    <PasswordInput
                      autoComplete="current-password"
                      placeholder={t("auth.login.password")}
                      value={password}
                      onChange={setPassword}
                      disabled={isSubmitting}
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
                  <p className="mt-2 text-end">
                    <Link
                      href="/forgot-password"
                      className="text-xs text-accent hover:underline"
                    >
                      {t("auth.login.forgot")}
                    </Link>
                  </p>
                </div>

                <Button
                  type="submit"
                  size="lg"
                  isLoading={isSubmitting}
                  disabled={isSubmitting}
                  className="w-full"
                >
                  {isSubmitting
                    ? t("auth.login.submitting")
                    : t("auth.login.submit")}
                </Button>
              </form>

              <SocialAuthButtons intent="login" />

              <p className="mt-6 text-center text-sm text-text-secondary">
                {t("auth.login.noAccount")}{" "}
                <Link href="/register" className="text-accent hover:underline">
                  {t("auth.login.createOne")}
                </Link>
              </p>
              <p className="mt-3 text-center text-sm text-text-muted">
                {t("auth.login.customerSignupPrompt")}{" "}
                <Link
                  href="/register/customer"
                  className="text-accent hover:underline"
                >
                  {t("auth.login.customerSignupLink")}
                </Link>
              </p>
            </div>
          </motion.div>
        </div>
      </div>
    </div>
  );
}
