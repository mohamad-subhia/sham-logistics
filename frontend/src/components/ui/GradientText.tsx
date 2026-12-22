"use client";

import React from "react";
import { cn } from "@/lib/utils";

interface GradientTextProps extends React.HTMLAttributes<HTMLSpanElement> {
  variant?: "gold" | "forest" | "mixed";
}

const gradients: Record<NonNullable<GradientTextProps["variant"]>, string> = {
  gold: "from-accent to-accent-light",
  forest: "from-brand-primary to-brand-light",
  mixed: "from-accent to-brand-light",
};

export function GradientText({
  variant = "mixed",
  className,
  children,
  ...props
}: GradientTextProps) {
  return (
    <span
      className={cn(
        "text-transparent bg-clip-text bg-gradient-to-r",
        gradients[variant],
        className,
      )}
      {...props}
    >
      {children}
    </span>
  );
}
