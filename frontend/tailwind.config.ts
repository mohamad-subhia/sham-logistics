import type { Config } from "tailwindcss";

const config: Config = {
  darkMode: "class",
  content: [
    "./src/pages/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/components/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/app/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    extend: {
      colors: {
        // Surfaces
        "bg-primary": "rgb(var(--bg-primary) / <alpha-value>)",
        "bg-secondary": "rgb(var(--bg-secondary) / <alpha-value>)",
        "bg-card": "rgb(var(--bg-card) / <alpha-value>)",

        // Brand (green)
        "brand-primary": "rgb(var(--brand-primary) / <alpha-value>)",
        "brand-light": "rgb(var(--brand-light) / <alpha-value>)",
        "brand-dark": "rgb(var(--brand-dark) / <alpha-value>)",

        // Accent (gold)
        accent: "rgb(var(--accent) / <alpha-value>)",
        "accent-light": "rgb(var(--accent-light) / <alpha-value>)",
        "accent-dark": "rgb(var(--accent-dark) / <alpha-value>)",

        // Text
        "text-primary": "rgb(var(--text-primary) / <alpha-value>)",
        "text-secondary": "rgb(var(--text-secondary) / <alpha-value>)",
        "text-muted": "rgb(var(--text-muted) / <alpha-value>)",

        // Borders
        "border-primary": "rgb(var(--border-primary) / <alpha-value>)",
        "border-light": "rgb(var(--border-light) / <alpha-value>)",

        // Status
        "status-success": "rgb(var(--status-success) / <alpha-value>)",
        "status-warning": "rgb(var(--status-warning) / <alpha-value>)",
        "status-danger": "rgb(var(--status-danger) / <alpha-value>)",
        "status-info": "rgb(var(--status-info) / <alpha-value>)",
      },
      fontFamily: {
        sans: ["Tajawal", "Cairo", "Inter", "system-ui", "sans-serif"],
        display: ["Cairo", "Tajawal", "Inter", "system-ui", "sans-serif"],
        mono: ["JetBrains Mono", "monospace"],
      },
      backdropBlur: {
        xs: "2px",
      },
      animation: {
        "pulse-slow": "pulse 3s cubic-bezier(0.4, 0, 0.6, 1) infinite",
        glow: "glow 2s ease-in-out infinite alternate",
      },
      keyframes: {
        glow: {
          "0%": { boxShadow: "0 0 5px rgba(200, 169, 81, 0.2)" },
          "100%": { boxShadow: "0 0 20px rgba(200, 169, 81, 0.4)" },
        },
      },
      spacing: {
        "128": "32rem",
        "144": "36rem",
      },
      maxWidth: {
        "7xl": "80rem",
        "8xl": "88rem",
      },
    },
  },
  plugins: [],
};
export default config;
