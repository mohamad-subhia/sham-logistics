"use client";

import { useState } from "react";
import { Loader2 } from "lucide-react";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";
import { Textarea } from "@/components/ui/Textarea";
import { FormAlert } from "@/components/ui/FormAlert";
import { useLanguage } from "@/context/LanguageContext";
import { salesCrmApi } from "@/lib/api/salesCrmApi";
import { apiErrorFromUnknown } from "@/lib/utils";

type FormType = "contact_sales" | "request_demo" | "pricing_inquiry";

export function ContactSalesForms() {
  const { t } = useLanguage();
  const [formType, setFormType] = useState<FormType>("contact_sales");
  const [contactName, setContactName] = useState("");
  const [companyName, setCompanyName] = useState("");
  const [phone, setPhone] = useState("");
  const [email, setEmail] = useState("");
  const [requestedPlan, setRequestedPlan] = useState("");
  const [message, setMessage] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [submitted, setSubmitted] = useState(false);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setLoading(true);
    setError(null);
    try {
      await salesCrmApi.submitPublicContact({
        inquiry_type: formType,
        contact_name: contactName,
        company_name: companyName || undefined,
        phone: phone || undefined,
        email,
        requested_plan: requestedPlan || undefined,
        message,
      });
      setSubmitted(true);
      setContactName("");
      setCompanyName("");
      setPhone("");
      setEmail("");
      setRequestedPlan("");
      setMessage("");
    } catch (err) {
      setError(apiErrorFromUnknown(err, t("landing.contact.failed")));
    } finally {
      setLoading(false);
    }
  }

  const tabs: { id: FormType; label: string }[] = [
    { id: "contact_sales", label: t("landing.contact.sales") },
    { id: "request_demo", label: t("landing.contact.demo") },
    { id: "pricing_inquiry", label: t("landing.contact.pricing") },
  ];

  return (
    <div className="mx-auto max-w-xl text-start">
      <div className="mb-4 flex flex-wrap justify-center gap-2">
        {tabs.map((tab) => (
          <Button
            key={tab.id}
            type="button"
            size="sm"
            variant={formType === tab.id ? "primary" : "outline"}
            onClick={() => {
              setFormType(tab.id);
              setSubmitted(false);
            }}
          >
            {tab.label}
          </Button>
        ))}
      </div>

      {submitted ? (
        <FormAlert tone="success">{t("landing.contact.success")}</FormAlert>
      ) : (
        <form
          onSubmit={handleSubmit}
          className="space-y-3 rounded-2xl border border-border-light bg-bg-card/80 p-6"
        >
          <Input
            placeholder={t("landing.contact.name")}
            value={contactName}
            onChange={(e) => setContactName(e.target.value)}
            required
          />
          <Input
            placeholder={t("landing.contact.company")}
            value={companyName}
            onChange={(e) => setCompanyName(e.target.value)}
          />
          <Input
            type="email"
            placeholder={t("landing.contact.email")}
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            required
          />
          <Input
            placeholder={t("landing.contact.phone")}
            value={phone}
            onChange={(e) => setPhone(e.target.value)}
          />
          {formType === "pricing_inquiry" ? (
            <Input
              placeholder={t("landing.contact.plan")}
              value={requestedPlan}
              onChange={(e) => setRequestedPlan(e.target.value)}
            />
          ) : null}
          <Textarea
            rows={3}
            placeholder={t("landing.contact.message")}
            value={message}
            onChange={(e) => setMessage(e.target.value)}
            required
          />
          {error ? <FormAlert tone="error">{error}</FormAlert> : null}
          <Button
            type="submit"
            variant="primary"
            className="w-full"
            disabled={loading}
          >
            {loading ? (
              <Loader2 size={16} className="animate-spin" />
            ) : (
              t("landing.contact.submit")
            )}
          </Button>
        </form>
      )}
    </div>
  );
}
