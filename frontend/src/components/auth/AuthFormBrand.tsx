"use client";

import Image from "next/image";
import { useLanguage } from "@/context/LanguageContext";
import { cdnAssetUrl } from "@/lib/cdn";

interface AuthFormBrandProps {
  className?: string;
  /** Logo width preset for auth form headers */
  size?: "md" | "lg";
}

const LOGO_WIDTH: Record<"md" | "lg", string> = {
  md: "mx-auto mb-3 h-auto w-24 max-w-[140px] object-contain sm:w-28 lg:w-[120px]",
  lg: "mx-auto mb-4 h-auto w-32 max-w-[200px] object-contain drop-shadow-[0_2px_10px_rgba(200,169,81,0.2)] sm:w-36 lg:w-44",
};

/**
 * Centered Sham Logistics logo + slogan for auth form cards.
 */
export function AuthFormBrand({
  className = "",
  size = "lg",
}: AuthFormBrandProps) {
  const { language, t } = useLanguage();
  const src = cdnAssetUrl(
    language === "ar" ? "/logo/Logo-ar.png" : "/logo/Logo-en.png",
  );

  return (
    <div className={`text-center ${className}`}>
      <Image
        src={src}
        alt={t("brand.name")}
        width={320}
        height={320}
        priority
        className={LOGO_WIDTH[size]}
      />
      <p className="text-sm font-semibold tracking-wide text-accent sm:text-base">
        {t("brand.tagline")}
      </p>
    </div>
  );
}
