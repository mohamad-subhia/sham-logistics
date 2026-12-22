"use client";

import { LucideIcon, TrendingDown, TrendingUp } from "lucide-react";
import { cn } from "@/lib/utils";
import { useLanguage } from "@/context/LanguageContext";

interface KpiCardProps {
  label: string;
  value: string | number;
  change?: number;
  icon: LucideIcon;
  accent?: "accent" | "success" | "warning" | "info" | "danger";
  hint?: string;
}

const accentMap: Record<
  NonNullable<KpiCardProps["accent"]>,
  {
    chip: string;
    bar: string;
    glow: string;
  }
> = {
  accent: {
    chip: "text-accent border-accent/30 bg-accent/10",
    bar: "from-accent/80 to-accent/20",
    glow: "bg-accent/10",
  },
  success: {
    chip: "text-status-success border-status-success/30 bg-status-success/10",
    bar: "from-status-success/80 to-status-success/20",
    glow: "bg-status-success/10",
  },
  warning: {
    chip: "text-status-warning border-status-warning/30 bg-status-warning/10",
    bar: "from-status-warning/80 to-status-warning/20",
    glow: "bg-status-warning/10",
  },
  info: {
    chip: "text-status-info border-status-info/30 bg-status-info/10",
    bar: "from-status-info/80 to-status-info/20",
    glow: "bg-status-info/10",
  },
  danger: {
    chip: "text-status-danger border-status-danger/30 bg-status-danger/10",
    bar: "from-status-danger/80 to-status-danger/20",
    glow: "bg-status-danger/10",
  },
};

export function KpiCard({
  label,
  value,
  change,
  icon: Icon,
  accent = "accent",
  hint,
}: KpiCardProps) {
  const tone = accentMap[accent];
  const isPositive = (change ?? 0) >= 0;
  const { t } = useLanguage();

  return (
    <div
      className={cn(
        "group relative overflow-hidden rounded-2xl border border-border-light",
        "bg-bg-card/90 backdrop-blur-sm p-5",
        "shadow-soft transition-all duration-300",
        "hover:-translate-y-0.5 hover:shadow-elevated hover:border-border-primary",
      )}
    >
      <div
        aria-hidden
        className={cn(
          "pointer-events-none absolute -top-16 -right-16 h-40 w-40 rounded-full blur-3xl opacity-60 transition-opacity group-hover:opacity-100",
          tone.glow,
        )}
      />
      <div
        aria-hidden
        className={cn(
          "pointer-events-none absolute inset-x-0 top-0 h-[2px] bg-gradient-to-r",
          tone.bar,
        )}
      />

      <div className="relative flex items-start justify-between">
        <div className="min-w-0">
          <div className="text-[11px] uppercase tracking-[0.14em] text-text-muted font-medium">
            {label}
          </div>
          <div className="mt-2 text-3xl font-bold tabular-nums text-text-primary">
            {value}
          </div>
          {hint && (
            <div className="mt-1 text-xs text-text-muted truncate">{hint}</div>
          )}
        </div>
        <div
          className={cn(
            "flex h-10 w-10 shrink-0 items-center justify-center rounded-xl border",
            tone.chip,
          )}
        >
          <Icon size={18} />
        </div>
      </div>

      {typeof change === "number" && (
        <div
          className={cn(
            "relative mt-4 inline-flex items-center gap-1.5 text-xs font-semibold px-2 py-1 rounded-md",
            isPositive
              ? "text-status-success bg-status-success/10"
              : "text-status-danger bg-status-danger/10",
          )}
        >
          {isPositive ? <TrendingUp size={12} /> : <TrendingDown size={12} />}
          <span>{Math.abs(change).toFixed(1)}%</span>
          <span className="text-text-muted font-normal">
            {t("dashboard.kpi.vsLastWeek")}
          </span>
        </div>
      )}
    </div>
  );
}
