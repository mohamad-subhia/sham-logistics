"use client";

import Link from "next/link";
import { FormEvent, useState } from "react";
import { motion } from "framer-motion";
import { ArrowLeft, ArrowRight, Mail } from "lucide-react";
import { AuthFormBrand } from "@/components/auth/AuthFormBrand";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";
import { LanguageSwitcher } from "@/components/ui/LanguageSwitcher";
import { FormAlert } from "@/components/ui/FormAlert";
import { useLanguage } from "@/context/LanguageContext";
import { forgotPassword } from "@/lib/api/authApi";
import { apiErrorFromUnknown } from "@/lib/utils";
import { isValidEmail, trimValue } from "@/lib/formValidation";

export default function ForgotPasswordPage() {
  const { t, language } = useLanguage();
  const [email, setEmail] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState(false);
  const [loading, setLoading] = useState(false);

  const HomeArrow = language === "ar" ? ArrowRight : ArrowLeft;
  const pad = language === "ar" ? "pr-10" : "pl-10";
  const iconSide = language === "ar" ? "right-3" : "left-3";

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    const trimmed = trimValue(email);
    if (!trimmed || !isValidEmail(trimmed)) {
      setError(t("validation.email"));
      return;
    }
    setLoading(true);
    try {
      await forgotPassword(trimmed);
      setSuccess(true);
    } catch (err: unknown) {
      setError(apiErrorFromUnknown(err, t("auth.forgot.error")));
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
          <h1 className="text-xl font-bold">{t("auth.forgot.title")}</h1>
          <p className="mt-2 text-sm text-text-secondary">
            {t("auth.forgot.subtitle")}
          </p>

          {error ? (
            <FormAlert tone="error" className="mt-4">
              {error}
            </FormAlert>
          ) : null}
          {success ? (
            <FormAlert tone="success" className="mt-4">
              {t("auth.forgot.success")}
            </FormAlert>
          ) : null}

          {!success ? (
            <form onSubmit={handleSubmit} className="mt-6 space-y-4">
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
                    disabled={loading}
                    placeholder={t("auth.login.email")}
                    className={`w-full ${pad}`}
                  />
                </div>
              </div>
              <Button
                type="submit"
                className="w-full"
                size="lg"
                isLoading={loading}
                disabled={loading}
              >
                {t("auth.forgot.submit")}
              </Button>
            </form>
          ) : (
            <Link href="/login" className="mt-6 block">
              <Button variant="outline" className="w-full">
                {t("auth.forgot.backLogin")}
              </Button>
            </Link>
          )}
        </motion.div>
      </div>
    </div>
  );
}
