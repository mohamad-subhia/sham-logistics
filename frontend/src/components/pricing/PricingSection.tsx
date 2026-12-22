"use client";

import { useState } from "react";
import Link from "next/link";
import { AnimatePresence, motion } from "framer-motion";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { Badge } from "@/components/ui/Badge";
import { DisplayCurrencySelector } from "@/components/pricing/DisplayCurrencySelector";
import { PlanPriceDisplay } from "@/components/pricing/PlanPriceDisplay";
import { Reveal } from "@/components/landing/helpers";
import {
  PREMIUM_EASE,
  containerVariants,
  itemVariants,
  slideUp,
} from "@/components/landing/motion";
import { useLanguage } from "@/context/LanguageContext";
import type { PlanCode } from "@/lib/pricingDisplay";

type PricingSectionProps = {
  showComparison?: boolean;
  className?: string;
};

const COMPARISON_ROWS = [
  "shipments",
  "seats",
  "ai",
  "tracking",
  "api",
  "support",
] as const;

export function PricingSection({
  showComparison = false,
  className = "",
}: PricingSectionProps) {
  const { t, language } = useLanguage();
  const [isAnnual, setIsAnnual] = useState(false);
  const cycle = isAnnual ? "yearly" : "monthly";

  const plans: Array<{
    name: string;
    planCode: PlanCode;
    features: string[];
    cta: string;
    highlighted: boolean;
    badge?: string;
  }> = [
    {
      name: t("pricing.free.name"),
      planCode: "free",
      features: [1, 2, 3, 4, 5].map((i) => t(`pricing.free.feat.${i}`)),
      cta: t("pricing.free.cta"),
      highlighted: false,
    },
    {
      name: t("pricing.pro.name"),
      planCode: "pro",
      features: [1, 2, 3, 4, 5, 6, 7].map((i) => t(`pricing.pro.feat.${i}`)),
      cta: t("pricing.pro.cta"),
      highlighted: true,
      badge: t("pricing.popular"),
    },
    {
      name: t("pricing.enterprise.name"),
      planCode: "enterprise",
      features: [1, 2, 3, 4, 5, 6, 7, 8].map((i) =>
        t(`pricing.enterprise.feat.${i}`),
      ),
      cta: t("pricing.enterprise.cta"),
      highlighted: false,
    },
  ];

  const enterpriseName = t("pricing.enterprise.name");

  function planHref(planCode: PlanCode, planName: string) {
    if (planName === enterpriseName) return "#enterprise";
    return `/register/onboarding?plan=${planCode}&cycle=${cycle}`;
  }

  return (
    <section
      id="pricing"
      className={`relative py-24 px-4 sm:px-6 lg:px-8 bg-bg-secondary/30 ${className}`}
    >
      <div className="max-w-7xl mx-auto">
        <Reveal variants={slideUp} className="text-center mb-12">
          <h2 className="text-3xl md:text-4xl font-bold text-text-primary mb-3">
            {t("pricing.title")}
          </h2>
          <p className="text-base text-text-secondary max-w-2xl mx-auto mb-7">
            {t("pricing.subtitle")}
          </p>

          <div className="flex flex-wrap items-center justify-center gap-4 mb-4">
            <span
              className={`text-sm transition-colors ${
                !isAnnual ? "text-text-primary" : "text-text-secondary"
              }`}
            >
              {t("pricing.monthly")}
            </span>
            <motion.button
              type="button"
              onClick={() => setIsAnnual(!isAnnual)}
              whileTap={{ scale: 0.94 }}
              transition={{ duration: 0.15 }}
              className="relative w-12 h-6 bg-bg-secondary rounded-full border border-border-light transition-colors duration-300 hover:border-accent focus:outline-none focus-visible:ring-2 focus-visible:ring-accent/50"
              aria-pressed={isAnnual}
              aria-label={t("pricing.yearly")}
            >
              <motion.div
                className="absolute w-5 h-5 bg-accent rounded-full top-0.5"
                animate={
                  language === "ar"
                    ? { right: isAnnual ? "26px" : "2px" }
                    : { left: isAnnual ? "26px" : "2px" }
                }
                transition={{ type: "spring", stiffness: 320, damping: 25 }}
              />
            </motion.button>
            <span
              className={`text-sm transition-colors ${
                isAnnual ? "text-text-primary" : "text-text-secondary"
              }`}
            >
              {t("pricing.yearly")}{" "}
              <AnimatePresence>
                {isAnnual && (
                  <motion.span
                    key="save"
                    initial={{ opacity: 0, scale: 0.9 }}
                    animate={{ opacity: 1, scale: 1 }}
                    exit={{ opacity: 0, scale: 0.9 }}
                    transition={{ duration: 0.25, ease: PREMIUM_EASE }}
                    className="text-accent inline-block"
                  >
                    {t("pricing.save20")}
                  </motion.span>
                )}
              </AnimatePresence>
            </span>
          </div>
          <div className="flex flex-wrap items-center justify-center gap-3">
            <DisplayCurrencySelector />
          </div>
          <p className="mt-3 text-xs text-text-muted text-center max-w-xl mx-auto">
            {t("billing.usdChargeNote")}
          </p>
        </Reveal>

        <Reveal
          variants={containerVariants}
          className="grid grid-cols-1 md:grid-cols-3 gap-6"
        >
          {plans.map((plan, i) => (
            <motion.div
              key={plan.planCode}
              variants={itemVariants}
              whileHover={{ y: -8, scale: 1.01 }}
              transition={{ duration: 0.3, ease: PREMIUM_EASE }}
              className={`relative ${plan.highlighted ? "lg:scale-[1.02]" : ""}`}
            >
              <Card
                className={`h-full flex flex-col transition-shadow duration-300 ${
                  plan.highlighted
                    ? "border-accent shadow-lg shadow-accent/20 ring-1 ring-accent/30"
                    : "hover:border-accent/30"
                }`}
              >
                {plan.badge && (
                  <motion.div
                    className="absolute -top-4 left-1/2 -translate-x-1/2"
                    initial={{ scale: 0 }}
                    whileInView={{ scale: 1 }}
                    viewport={{ once: true }}
                    transition={{
                      type: "spring",
                      stiffness: 320,
                      damping: 22,
                      delay: i * 0.1,
                    }}
                  >
                    <Badge className="bg-accent text-bg-primary">
                      {plan.badge}
                    </Badge>
                  </motion.div>
                )}

                <div className="mb-6">
                  <h3 className="text-2xl font-bold text-text-primary mb-3">
                    {plan.name}
                  </h3>
                  <PlanPriceDisplay
                    planCode={plan.planCode}
                    cycle={cycle}
                    size="lg"
                  />
                </div>

                <ul className="space-y-2.5 mb-7">
                  {plan.features.map((feature, j) => (
                    <Reveal
                      as="li"
                      key={feature}
                      variants={itemVariants}
                      amount={0.6}
                      transition={{ delay: j * 0.05 }}
                      className="text-text-secondary flex items-start gap-2"
                    >
                      <motion.span
                        initial={{ scale: 0 }}
                        whileInView={{ scale: 1 }}
                        viewport={{ once: true }}
                        transition={{
                          type: "spring",
                          stiffness: 320,
                          damping: 22,
                          delay: j * 0.05,
                        }}
                        className="w-5 h-5 rounded-full bg-accent/20 flex items-center justify-center flex-shrink-0 mt-0.5"
                      >
                        <span className="w-2 h-2 bg-accent rounded-full" />
                      </motion.span>
                      {feature}
                    </Reveal>
                  ))}
                </ul>

                <motion.div
                  whileHover={{ y: -1 }}
                  whileTap={{ scale: 0.98 }}
                  transition={{ duration: 0.2, ease: PREMIUM_EASE }}
                  className="mt-auto"
                >
                  <Link href={planHref(plan.planCode, plan.name)}>
                    <Button
                      variant={plan.highlighted ? "primary" : "outline"}
                      className="w-full"
                    >
                      {plan.cta}
                    </Button>
                  </Link>
                </motion.div>
              </Card>
            </motion.div>
          ))}
        </Reveal>

        {showComparison ? (
          <Reveal variants={slideUp} className="mt-16">
            <h3 className="text-xl font-bold text-text-primary text-center mb-6">
              {t("pricing.compareTitle")}
            </h3>
            <div className="overflow-x-auto rounded-xl border border-border-light">
              <table className="min-w-full text-sm">
                <thead className="bg-bg-muted">
                  <tr>
                    <th className="px-4 py-3 text-start text-text-muted">
                      {t("pricing.compareFeature")}
                    </th>
                    {plans.map((p) => (
                      <th
                        key={p.planCode}
                        className="px-4 py-3 text-center font-semibold text-text-primary"
                      >
                        {p.name}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {COMPARISON_ROWS.map((row) => (
                    <tr key={row} className="border-t border-border-light">
                      <td className="px-4 py-3 text-text-secondary">
                        {t(`pricing.compare.${row}`)}
                      </td>
                      {(["free", "pro", "enterprise"] as const).map((code) => (
                        <td
                          key={code}
                          className="px-4 py-3 text-center text-text-primary"
                        >
                          {t(`pricing.compare.${code}.${row}`)}
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Reveal>
        ) : null}
      </div>
    </section>
  );
}
