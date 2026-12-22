"use client";

import React from "react";
import { type LucideIcon } from "lucide-react";
import { cn } from "@/lib/utils";

interface StatPillProps {
  icon?: LucideIcon;
  label: string;
  value?: string | number;
  tone?: "neutral" | "accent" | "success" | "warning" | "danger" | "info";
  className?: string;
}

const toneMap: Record<NonNullable<StatPillProps["tone"]>, string> = {
  neutral: "border-border-light bg-bg-secondary/60 text-text-secondary",
  accent: "border-accent/30 bg-accent/10 text-accent",
  success: "border-status-success/30 bg-status-success/10 text-status-success",
  warning: "border-status-warning/30 bg-status-warning/10 text-status-warning",
  danger: "border-status-danger/30 bg-status-danger/10 text-status-danger",
  info: "border-status-info/30 bg-status-info/10 text-status-info",
};

/**
 * Compact informational pill used in PageHeader meta rows.
 *
 *   <StatPill icon={Truck} label="Live shipments" value={42} tone="accent" />
 */
export function StatPill({
  icon: Icon,
  label,
  value,
  tone = "neutral",
  className,
}: StatPillProps) {
  return (
    <span
      className={cn(
        "inline-flex items-center gap-2 rounded-full border px-3 py-1 text-xs font-medium",
        toneMap[tone],
        className,
      )}
    >
      {Icon && <Icon size={12} />}
      <span className="uppercase tracking-wider opacity-80">{label}</span>
      {value !== undefined && (
        <span className="font-mono text-sm font-semibold opacity-100">
          {value}
        </span>
      )}
    </span>
  );
}
