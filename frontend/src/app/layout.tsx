import type { Metadata } from "next";
import "./globals.css";
import { AuthProvider } from "@/context/AuthContext";
import { DisplayCurrencyProvider } from "@/context/DisplayCurrencyContext";
import { ThemeProvider } from "@/context/ThemeContext";
import { LanguageProvider } from "@/context/LanguageContext";

export const metadata: Metadata = {
  title: {
    default: "Sham Logistics",
    template: "%s | Sham Logistics",
  },
  description:
    "Sham Logistics — an AI-powered operating system for shipments and supply chains, built in Syria and ready for the world. Real-time tracking, predictive intelligence, and bilingual experiences.",
  keywords: [
    "Sham Logistics",
    "logistics",
    "supply chain",
    "Syria",
    "AI logistics",
    "tracking",
  ],
  authors: [{ name: "Sham Logistics" }],
  creator: "Sham Logistics",
  icons: {
    icon: [{ url: "/logo/Logo-en.png", type: "image/png" }],
    apple: [{ url: "/logo/Logo-en.png" }],
    shortcut: ["/logo/Logo-en.png"],
  },
  openGraph: {
    type: "website",
    locale: "en_US",
    alternateLocale: ["ar_SY"],
    url: "https://shamlogistics.sy",
    description:
      "AI logistics platform made in Syria for the world — real-time tracking and predictive supply chain intelligence.",
  },
};

/**
 * Pick the initial <html lang/dir> purely from the user's device / stored
 * preference so the first paint matches the language the LanguageProvider
 * will resolve to on the client. Default to Arabic to preserve the previous
 * behaviour when we can't detect anything (e.g. search bots).
 */
const languageInitScript = `
(function () {
  try {
    var stored = localStorage.getItem('sham-logistics.language');
    var lang = stored;
    if (lang !== 'ar' && lang !== 'en') {
      var nav = navigator || {};
      var langs = (nav.languages && nav.languages.length) ? nav.languages : [nav.language];
      lang = 'en';
      for (var i = 0; i < langs.length; i++) {
        var code = (langs[i] || '').toLowerCase();
        if (code.indexOf('ar') === 0) { lang = 'ar'; break; }
        if (code.indexOf('en') === 0) { lang = 'en'; break; }
      }
    }
    var dir = lang === 'ar' ? 'rtl' : 'ltr';
    document.documentElement.setAttribute('lang', lang);
    document.documentElement.setAttribute('dir', dir);
  } catch (e) {}
})();
`;

const themeInitScript = `
(function () {
  try {
    var stored = localStorage.getItem('sham-logistics.theme') || localStorage.getItem('ailos-theme');
    var mode = stored || 'system';
    var resolved = mode;
    if (mode === 'system') {
      resolved = window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light';
    }
    var root = document.documentElement;
    if (resolved === 'dark') root.classList.add('dark');
    else root.classList.remove('dark');
    root.style.colorScheme = resolved;
  } catch (e) {}
})();
`;

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html
      lang="ar"
      dir="rtl"
      className="scroll-smooth"
      suppressHydrationWarning
    >
      <head>
        <meta charSet="utf-8" />
        <meta name="viewport" content="width=device-width, initial-scale=1" />
        <script dangerouslySetInnerHTML={{ __html: languageInitScript }} />
        <script dangerouslySetInnerHTML={{ __html: themeInitScript }} />
      </head>
      <body
        className="bg-bg-primary text-text-primary antialiased font-sans overflow-x-hidden"
        suppressHydrationWarning
      >
        <LanguageProvider>
          <ThemeProvider>
            <AuthProvider>
              <DisplayCurrencyProvider>
                <div id="root">{children}</div>
              </DisplayCurrencyProvider>
            </AuthProvider>
          </ThemeProvider>
        </LanguageProvider>
      </body>
    </html>
  );
}
