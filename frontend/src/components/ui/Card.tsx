"use client";

import React from "react";
import { cn } from "@/lib/utils";

interface CardProps extends React.HTMLAttributes<HTMLDivElement> {
  glow?: boolean;
}

export const Card = React.forwardRef<HTMLDivElement, CardProps>(
  ({ glow = false, className, ...props }, ref) => {
    return (
      <div
        ref={ref}
        className={cn(
          "glass rounded-xl p-6 border border-border-light",
          "transition-all duration-300",
          glow && "animate-glow",
          className,
        )}
        {...props}
      />
    );
  },
);

Card.displayName = "Card";
