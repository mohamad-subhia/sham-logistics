"use client";

import React from "react";
import { useLanguage } from "@/context/LanguageContext";
import { Languages } from "lucide-react";

interface Props {
  variant?: "pill" | "compact" | "ghost";
  className?: string;
}

/**
 * Language switcher with inline flag glyphs. Uses emoji flag code points so
 * we don't have to bundle raster assets; the country flags render natively
 * on every major OS and stay aligned with the surrounding text.
 */
export function LanguageSwitcher({ variant = "pill", className = "" }: Props) {
  const { language, setLanguage } = useLanguage();

  if (variant === "compact") {
    return (
      <button
        type="button"
        onClick={() => setLanguage(language === "ar" ? "en" : "ar")}
        aria-label={language === "ar" ? "Switch to English" : "التبديل للعربية"}
        className={`inline-flex items-center gap-1.5 rounded-lg border border-border-light bg-bg-secondary/70 px-2.5 py-1.5 text-xs font-semibold text-text-secondary transition-colors hover:border-accent hover:text-accent ${className}`}
      >
        <Languages className="h-3.5 w-3.5" />
        <span className="font-mono tracking-wide">
          {language === "ar" ? "EN" : "AR"}
        </span>
      </button>
    );
  }

  if (variant === "ghost") {
    return (
      <div className={`inline-flex items-center gap-1 ${className}`}>
        <LangButton
          code="ar"
          flag="🇸🇾"
          label="العربية"
          active={language === "ar"}
          onClick={() => setLanguage("ar")}
          ghost
        />
        <LangButton
          code="en"
          flag="🌐"
          label="English"
          active={language === "en"}
          onClick={() => setLanguage("en")}
          ghost
        />
      </div>
    );
  }

  return (
    <div
      role="group"
      className={`inline-flex items-center gap-1 rounded-full border border-border-light bg-bg-secondary/70 p-1 shadow-sm backdrop-blur ${className}`}
    >
      <LangButton
        code="ar"
        flag="🇸🇾"
        label="العربية"
        active={language === "ar"}
        onClick={() => setLanguage("ar")}
      />
      <LangButton
        code="en"
        flag="🌐"
        label="EN"
        active={language === "en"}
        onClick={() => setLanguage("en")}
      />
    </div>
  );
}

function LangButton({
  flag,
  label,
  active,
  onClick,
  ghost = false,
}: {
  code: "ar" | "en";
  flag: string;
  label: string;
  active: boolean;
  onClick: () => void;
  ghost?: boolean;
}) {
  const base =
    "inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-semibold transition-all duration-200";
  const activeCls = ghost
    ? "text-accent"
    : "bg-accent text-bg-primary shadow-[0_4px_12px_-4px_rgba(200,169,81,0.5)]";
  const idleCls = "text-text-secondary hover:text-accent";
  return (
    <button
      type="button"
      onClick={onClick}
      className={`${base} ${active ? activeCls : idleCls}`}
      aria-pressed={active}
    >
      <span aria-hidden className="text-sm leading-none">
        {flag}
      </span>
      <span>{label}</span>
    </button>
  );
}
