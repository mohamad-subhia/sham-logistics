"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { FormEvent, Suspense, useMemo, useState } from "react";
import { motion } from "framer-motion";
import {
  ArrowLeft,
  ArrowRight,
  Building2,
  CheckCircle2,
  FileUp,
  Lock,
  Mail,
  Phone,
  User2,
} from "lucide-react";
import { AuthFormBrand } from "@/components/auth/AuthFormBrand";
import { PlanPriceDisplay } from "@/components/pricing/PlanPriceDisplay";
import { Button } from "@/components/ui/Button";
import { FormAlert } from "@/components/ui/FormAlert";
import { Input } from "@/components/ui/Input";
import { Textarea } from "@/components/ui/Textarea";
import { PasswordInput } from "@/components/ui/PasswordInput";
import { LanguageSwitcher } from "@/components/ui/LanguageSwitcher";
import { useAuth } from "@/context/AuthContext";
import { useLanguage } from "@/context/LanguageContext";
import { getRoleRedirect } from "@/lib/auth";
import { authApi, type RegisterOptions } from "@/lib/api/authApi";
import { onboardingApi } from "@/lib/api/onboardingApi";
import type { PlanCode } from "@/lib/pricingDisplay";
import { apiErrorFromUnknown } from "@/lib/utils";
import { isNonEmpty, isValidEmail, trimValue } from "@/lib/formValidation";

const STEPS = ["plan", "account", "documents", "done"] as const;
type Step = (typeof STEPS)[number];

function normalizePlan(value: string | null): PlanCode {
  if (value === "pro" || value === "enterprise") return value;
  return "free";
}

function OnboardingContent() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const { register, isAuthenticated, user } = useAuth();
  const { t, language } = useLanguage();

  const initialPlan = normalizePlan(searchParams.get("plan"));
  const initialCycle =
    searchParams.get("cycle") === "yearly" ? "yearly" : "monthly";

  const [step, setStep] = useState<Step>(
    isAuthenticated && user?.pending_activation ? "documents" : "plan",
  );
  const [plan, setPlan] = useState<PlanCode>(initialPlan);
  const [cycle, setCycle] = useState<"monthly" | "yearly">(initialCycle);
  const [fullName, setFullName] = useState("");
  const [companyName, setCompanyName] = useState("");
  const [phone, setPhone] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [message, setMessage] = useState("");
  const [files, setFiles] = useState<File[]>([]);
  const [uploadedCount, setUploadedCount] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  const stepIndex = STEPS.indexOf(step);
  const HomeArrow = language === "ar" ? ArrowRight : ArrowLeft;
  const pad = language === "ar" ? "pr-10" : "pl-10";
  const iconSide = language === "ar" ? "right-3" : "left-3";

  const planLabel = useMemo(() => {
    if (plan === "pro") return t("pricing.pro.name");
    if (plan === "enterprise") return t("pricing.enterprise.name");
    return t("pricing.free.name");
  }, [plan, t]);

  async function handleRegister(e: FormEvent) {
    e.preventDefault();
    setError(null);
    const trimmedEmail = trimValue(email);
    if (
      trimValue(fullName).length < 2 ||
      !isValidEmail(trimmedEmail) ||
      !isNonEmpty(password)
    ) {
      setError(t("onboarding.validation"));
      return;
    }

    setIsSubmitting(true);
    try {
      const opts: RegisterOptions = {
        phone: trimValue(phone) || undefined,
        requested_plan: plan,
        billing_cycle: cycle,
        message: trimValue(message) || undefined,
      };
      await register(
        trimmedEmail,
        password,
        trimValue(fullName),
        trimValue(companyName) || undefined,
        opts,
      );
      setStep("documents");
    } catch (err) {
      setError(apiErrorFromUnknown(err, t("auth.register.error")));
    } finally {
      setIsSubmitting(false);
    }
  }

  async function handleUploadDocuments() {
    setError(null);
    if (files.length === 0) {
      setError(t("onboarding.documentsRequired"));
      return;
    }
    setIsSubmitting(true);
    try {
      for (const file of files) {
        await onboardingApi.uploadOnboardingDocument(file);
      }
      setUploadedCount(files.length);
      setStep("done");
    } catch (err) {
      setError(apiErrorFromUnknown(err, t("onboarding.uploadFailed")));
    } finally {
      setIsSubmitting(false);
    }
  }

  function finish() {
    if (user) {
      router.push(getRoleRedirect(user));
      return;
    }
    router.push("/dashboard/pending-activation");
  }

  return (
    <div className="min-h-screen bg-bg-primary">
      <div className="mx-auto max-w-2xl px-4 py-8 sm:px-6">
        <div className="mb-6 flex items-center justify-between">
          <Link
            href="/pricing"
            className="flex items-center gap-2 text-sm text-text-secondary hover:text-accent"
          >
            <HomeArrow size={16} />
            {t("onboarding.backPricing")}
          </Link>
          <LanguageSwitcher variant="compact" />
        </div>

        <div className="mb-8 text-center">
          <AuthFormBrand className="mb-4 justify-center" />
          <h1 className="text-2xl font-bold">{t("onboarding.title")}</h1>
          <p className="mt-2 text-sm text-text-secondary">
            {t("onboarding.subtitle")}
          </p>
        </div>

        <div className="mb-8 flex justify-center gap-2">
          {STEPS.map((s, i) => (
            <div
              key={s}
              className={`h-2 w-12 rounded-full transition-colors ${
                i <= stepIndex ? "bg-accent" : "bg-bg-secondary"
              }`}
            />
          ))}
        </div>

        {error ? (
          <FormAlert tone="error" className="mb-4">
            {error}
          </FormAlert>
        ) : null}

        <motion.div
          key={step}
          initial={{ opacity: 0, y: 12 }}
          animate={{ opacity: 1, y: 0 }}
          className="glass rounded-2xl border border-border-light p-6 shadow-xl sm:p-8"
        >
          {step === "plan" ? (
            <div className="space-y-6">
              <h2 className="text-lg font-semibold">
                {t("onboarding.stepPlan")}
              </h2>
              <div className="flex justify-center gap-3">
                <Button
                  type="button"
                  variant={cycle === "monthly" ? "primary" : "outline"}
                  size="sm"
                  onClick={() => setCycle("monthly")}
                >
                  {t("pricing.monthly")}
                </Button>
                <Button
                  type="button"
                  variant={cycle === "yearly" ? "primary" : "outline"}
                  size="sm"
                  onClick={() => setCycle("yearly")}
                >
                  {t("pricing.yearly")}
                </Button>
              </div>
              <div className="grid gap-3 sm:grid-cols-3">
                {(["free", "pro", "enterprise"] as const).map((code) => (
                  <button
                    key={code}
                    type="button"
                    onClick={() => setPlan(code)}
                    className={`rounded-xl border p-4 text-start transition-colors ${
                      plan === code
                        ? "border-accent bg-accent/10"
                        : "border-border-light hover:border-accent/40"
                    }`}
                  >
                    <div className="font-semibold capitalize">
                      {code === "free"
                        ? t("pricing.free.name")
                        : code === "pro"
                          ? t("pricing.pro.name")
                          : t("pricing.enterprise.name")}
                    </div>
                    <PlanPriceDisplay
                      planCode={code}
                      cycle={cycle}
                      size="default"
                    />
                  </button>
                ))}
              </div>
              <Button className="w-full" onClick={() => setStep("account")}>
                {t("onboarding.continue")}
              </Button>
            </div>
          ) : null}

          {step === "account" ? (
            <form onSubmit={handleRegister} className="space-y-4">
              <h2 className="text-lg font-semibold">
                {t("onboarding.stepAccount")}
              </h2>
              <p className="text-sm text-text-secondary">
                {planLabel} ·{" "}
                {cycle === "yearly"
                  ? t("pricing.yearly")
                  : t("pricing.monthly")}
              </p>
              <div className="relative">
                <User2
                  size={16}
                  className={`absolute ${iconSide} top-1/2 -translate-y-1/2 text-text-muted`}
                />
                <Input
                  placeholder={t("auth.register.fullNamePlaceholder")}
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  className={pad}
                />
              </div>
              <div className="relative">
                <Building2
                  size={16}
                  className={`absolute ${iconSide} top-1/2 -translate-y-1/2 text-text-muted`}
                />
                <Input
                  placeholder={t("auth.register.companyPlaceholder")}
                  value={companyName}
                  onChange={(e) => setCompanyName(e.target.value)}
                  className={pad}
                />
              </div>
              <div className="relative">
                <Phone
                  size={16}
                  className={`absolute ${iconSide} top-1/2 -translate-y-1/2 text-text-muted`}
                />
                <Input
                  placeholder={t("landing.contact.phone")}
                  value={phone}
                  onChange={(e) => setPhone(e.target.value)}
                  className={pad}
                />
              </div>
              <div className="relative">
                <Mail
                  size={16}
                  className={`absolute ${iconSide} top-1/2 -translate-y-1/2 text-text-muted`}
                />
                <Input
                  type="email"
                  placeholder={t("auth.login.emailPlaceholder")}
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  className={pad}
                />
              </div>
              <div className="relative">
                <Lock
                  size={16}
                  className={`absolute ${iconSide} top-1/2 -translate-y-1/2 text-text-muted`}
                />
                <PasswordInput
                  placeholder={t("auth.register.password8")}
                  value={password}
                  onChange={setPassword}
                  className={pad}
                  autoComplete="new-password"
                  showLabel={t("users.password.show")}
                  hideLabel={t("users.password.hide")}
                />
              </div>
              <Textarea
                rows={3}
                placeholder={t("onboarding.messagePlaceholder")}
                value={message}
                onChange={(e) => setMessage(e.target.value)}
              />
              <div className="flex gap-3">
                <Button
                  type="button"
                  variant="outline"
                  onClick={() => setStep("plan")}
                >
                  {t("onboarding.back")}
                </Button>
                <Button
                  type="submit"
                  className="flex-1"
                  isLoading={isSubmitting}
                >
                  {t("onboarding.createAccount")}
                </Button>
              </div>
            </form>
          ) : null}

          {step === "documents" ? (
            <div className="space-y-4">
              <h2 className="text-lg font-semibold">
                {t("onboarding.stepDocuments")}
              </h2>
              <p className="text-sm text-text-secondary">
                {t("onboarding.documentsHint")}
              </p>
              <label className="flex cursor-pointer flex-col items-center gap-3 rounded-xl border border-dashed border-border-light p-8 hover:border-accent/50">
                <FileUp className="text-accent" />
                <span className="text-sm text-text-secondary">
                  {t("onboarding.uploadLabel")}
                </span>
                <input
                  type="file"
                  multiple
                  accept=".pdf,.png,.jpg,.jpeg,.webp,.doc,.docx"
                  className="hidden"
                  onChange={(e) => setFiles(Array.from(e.target.files || []))}
                />
              </label>
              {files.length > 0 ? (
                <ul className="text-sm text-text-secondary">
                  {files.map((f) => (
                    <li key={f.name}>{f.name}</li>
                  ))}
                </ul>
              ) : null}
              <Button
                className="w-full"
                isLoading={isSubmitting}
                onClick={handleUploadDocuments}
              >
                {t("onboarding.submitActivation")}
              </Button>
            </div>
          ) : null}

          {step === "done" ? (
            <div className="space-y-4 text-center">
              <CheckCircle2 className="mx-auto text-status-success" size={48} />
              <h2 className="text-lg font-semibold">
                {t("onboarding.doneTitle")}
              </h2>
              <p className="text-sm text-text-secondary">
                {t("onboarding.doneDesc")}
              </p>
              {uploadedCount > 0 ? (
                <p className="text-xs text-text-muted">
                  {t("onboarding.documentsUploaded")}
                </p>
              ) : null}
              <Button className="w-full" onClick={finish}>
                {t("onboarding.viewStatus")}
              </Button>
            </div>
          ) : null}
        </motion.div>
      </div>
    </div>
  );
}

export default function OnboardingPage() {
  const { t } = useLanguage();
  return (
    <Suspense
      fallback={
        <div className="flex min-h-screen items-center justify-center text-text-muted">
          {t("common.loading")}
        </div>
      }
    >
      <OnboardingContent />
    </Suspense>
  );
}
