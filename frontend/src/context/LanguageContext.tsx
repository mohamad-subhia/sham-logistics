"use client";

import React, {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
} from "react";
import { DICTIONARIES, type Language } from "@/i18n/dictionaries";

const STORAGE_KEY = "sham-logistics.language";

interface LanguageContextValue {
  language: Language;
  dir: "rtl" | "ltr";
  setLanguage: (lang: Language) => void;
  toggleLanguage: () => void;
  t: (key: string, fallback?: string) => string;
}

const LanguageContext = createContext<LanguageContextValue | null>(null);

function detectInitialLanguage(): Language {
  if (typeof window === "undefined") return "ar";

  const stored = window.localStorage.getItem(STORAGE_KEY);
  if (stored === "ar" || stored === "en") return stored;

  const nav = window.navigator;
  const candidates = [
    ...(Array.isArray(nav.languages) ? nav.languages : []),
    nav.language,
  ].filter(Boolean) as string[];

  for (const code of candidates) {
    const normalized = code.toLowerCase();
    if (normalized.startsWith("ar")) return "ar";
    if (normalized.startsWith("en")) return "en";
  }

  return "en";
}

export function LanguageProvider({ children }: { children: React.ReactNode }) {
  // Default to Arabic on SSR so RTL markup matches the initial HTML lang/dir.
  // The effect below switches immediately on mount if the user / device prefers English.
  const [language, setLanguageState] = useState<Language>("ar");
  const [hydrated, setHydrated] = useState(false);

  useEffect(() => {
    const initial = detectInitialLanguage();
    setLanguageState(initial);
    setHydrated(true);
  }, []);

  useEffect(() => {
    if (!hydrated || typeof document === "undefined") return;
    const dir = language === "ar" ? "rtl" : "ltr";
    document.documentElement.setAttribute("lang", language);
    document.documentElement.setAttribute("dir", dir);
    try {
      window.localStorage.setItem(STORAGE_KEY, language);
    } catch {
      // ignore quota errors
    }
  }, [language, hydrated]);

  const setLanguage = useCallback((lang: Language) => {
    setLanguageState(lang);
  }, []);

  const toggleLanguage = useCallback(() => {
    setLanguageState((prev) => (prev === "ar" ? "en" : "ar"));
  }, []);

  const t = useCallback(
    (key: string, fallback?: string) => {
      const dict = DICTIONARIES[language] || DICTIONARIES.ar;
      const value = dict[key];
      if (value !== undefined) return value;
      const enFallback = DICTIONARIES.en[key];
      if (enFallback !== undefined) return enFallback;
      return fallback ?? key;
    },
    [language],
  );

  const value = useMemo<LanguageContextValue>(
    () => ({
      language,
      dir: language === "ar" ? "rtl" : "ltr",
      setLanguage,
      toggleLanguage,
      t,
    }),
    [language, setLanguage, toggleLanguage, t],
  );

  return (
    <LanguageContext.Provider value={value}>
      {children}
    </LanguageContext.Provider>
  );
}

export function useLanguage() {
  const ctx = useContext(LanguageContext);
  if (!ctx) {
    throw new Error("useLanguage must be used within a LanguageProvider");
  }
  return ctx;
}

/** Convenience alias when components only need the translate function. */
export function useT() {
  return useLanguage().t;
}
