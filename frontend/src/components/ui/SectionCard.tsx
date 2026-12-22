"use client";

import React from "react";
import { type LucideIcon } from "lucide-react";
import { cn } from "@/lib/utils";

interface SectionCardProps extends Omit<
  React.HTMLAttributes<HTMLDivElement>,
  "title"
> {
  title?: React.ReactNode;
  description?: React.ReactNode;
  icon?: LucideIcon;
  actions?: React.ReactNode;
  /** Remove default padding — useful for tables / maps that bleed to edges. */
  bleed?: boolean;
  /** Tone of the icon chip + accent line. */
  tone?: "accent" | "success" | "warning" | "info" | "danger";
  headerClassName?: string;
  bodyClassName?: string;
}

const toneMap: Record<NonNullable<SectionCardProps["tone"]>, string> = {
  accent: "text-accent bg-accent/10 border-accent/30",
  success: "text-status-success bg-status-success/10 border-status-success/30",
  warning: "text-status-warning bg-status-warning/10 border-status-warning/30",
  info: "text-status-info bg-status-info/10 border-status-info/30",
  danger: "text-status-danger bg-status-danger/10 border-status-danger/30",
};

export function SectionCard({
  title,
  description,
  icon: Icon,
  actions,
  bleed = false,
  tone = "accent",
  className,
  headerClassName,
  bodyClassName,
  children,
  ...props
}: SectionCardProps) {
  const hasHeader = !!(title || description || actions || Icon);

  return (
    <div
      className={cn(
        "relative rounded-2xl border border-border-light bg-bg-card/90 backdrop-blur-sm",
        "shadow-soft transition-all duration-200",
        "hover:border-border-primary",
        className,
      )}
      {...props}
    >
      {hasHeader && (
        <div
          className={cn(
            "flex items-start justify-between gap-3 px-5 py-4 md:px-6",
            "border-b border-border-light",
            headerClassName,
          )}
        >
          <div className="flex items-start gap-3 min-w-0">
            {Icon && (
              <div
                className={cn(
                  "flex h-9 w-9 shrink-0 items-center justify-center rounded-lg border",
                  toneMap[tone],
                )}
              >
                <Icon size={16} />
              </div>
            )}
            <div className="min-w-0">
              {title && (
                <h3 className="font-semibold text-text-primary leading-tight truncate">
                  {title}
                </h3>
              )}
              {description && (
                <p className="mt-0.5 text-xs text-text-muted">{description}</p>
              )}
            </div>
          </div>
          {actions && (
            <div className="flex shrink-0 items-center gap-2">{actions}</div>
          )}
        </div>
      )}
      <div className={cn(bleed ? "" : "p-5 md:p-6", bodyClassName)}>
        {children}
      </div>
    </div>
  );
}
