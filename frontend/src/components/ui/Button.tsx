"use client";

import React from "react";
import { cn } from "@/lib/utils";

type ButtonVariant =
  | "primary"
  | "secondary"
  | "outline"
  | "ghost"
  | "accent"
  | "danger";
type ButtonSize = "sm" | "md" | "lg";

interface ButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: ButtonVariant;
  size?: ButtonSize;
  isLoading?: boolean;
  children: React.ReactNode;
}

const variantClasses: Record<ButtonVariant, string> = {
  // Default primary = forest green in light theme; warm gold in dark theme.
  // This keeps CTAs legible on the deep green dark palette.
  primary: [
    "bg-brand-primary text-white hover:bg-brand-light shadow-soft ring-0",
    "focus-visible:ring-2 focus-visible:ring-brand-light/50",
    "dark:bg-accent dark:text-bg-primary dark:hover:bg-accent-light",
    "dark:focus-visible:ring-accent/50",
  ].join(" "),
  // "Pay / CTA" style — warm gold in both themes.
  accent:
    "bg-accent text-white dark:text-bg-primary hover:bg-accent-light shadow-soft focus-visible:ring-2 focus-visible:ring-accent/50",
  secondary:
    "bg-bg-secondary text-text-primary border border-border-light hover:border-border-primary hover:bg-bg-card",
  outline:
    "border border-accent/60 text-accent hover:bg-accent/10 focus-visible:ring-2 focus-visible:ring-accent/40",
  ghost: "text-text-primary hover:bg-bg-secondary/60 border border-transparent",
  danger:
    "bg-status-danger text-white hover:bg-status-danger/90 shadow-soft focus-visible:ring-2 focus-visible:ring-status-danger/40",
};

const sizeClasses: Record<ButtonSize, string> = {
  sm: "px-3 py-1.5 text-sm",
  md: "px-4 py-2 text-sm",
  lg: "px-6 py-3 text-base",
};

export const Button = React.forwardRef<HTMLButtonElement, ButtonProps>(
  (
    {
      variant = "primary",
      size = "md",
      isLoading = false,
      disabled = false,
      className,
      children,
      ...props
    },
    ref,
  ) => {
    return (
      <button
        ref={ref}
        disabled={disabled || isLoading}
        className={cn(
          "inline-flex items-center justify-center gap-2 rounded-lg font-medium whitespace-nowrap",
          "transition-all duration-200 cursor-pointer select-none",
          "focus:outline-none focus-visible:ring-offset-2 focus-visible:ring-offset-bg-primary",
          "disabled:opacity-50 disabled:cursor-not-allowed",
          "active:scale-[0.98]",
          variantClasses[variant],
          sizeClasses[size],
          className,
        )}
        {...props}
      >
        {isLoading && (
          <span className="spinner h-4 w-4 border-2 border-current border-t-transparent rounded-full" />
        )}
        {children}
      </button>
    );
  },
);

Button.displayName = "Button";
