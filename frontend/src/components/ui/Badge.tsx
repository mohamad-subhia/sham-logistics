"use client";

import React from "react";
import { cn } from "@/lib/utils";
import { ShipmentStatus } from "@/types/index";

type BadgeVariant = "success" | "warning" | "danger" | "info" | "default";

interface BadgeProps extends React.HTMLAttributes<HTMLDivElement> {
  variant?: BadgeVariant;
  status?: ShipmentStatus;
}

const variantClasses: Record<BadgeVariant, string> = {
  success: "bg-status-success/20 text-status-success",
  warning: "bg-status-warning/20 text-status-warning",
  danger: "bg-status-danger/20 text-status-danger",
  info: "bg-status-info/20 text-status-info",
  default: "bg-text-secondary/20 text-text-secondary",
};

const statusVariantMap: Record<ShipmentStatus, BadgeVariant> = {
  delivered: "success",
  in_transit: "info",
  picked_up: "info",
  delayed: "warning",
  cancelled: "danger",
  created: "default",
  assigned: "info",
};

export const Badge = React.forwardRef<HTMLDivElement, BadgeProps>(
  ({ variant, status, className, children, ...props }, ref) => {
    const finalVariant = status
      ? statusVariantMap[status]
      : variant || "default";

    return (
      <div
        ref={ref}
        className={cn(
          "inline-flex items-center px-3 py-1 rounded-full text-sm font-medium",
          "transition-colors duration-200",
          variantClasses[finalVariant],
          className,
        )}
        {...props}
      >
        {children}
      </div>
    );
  },
);

Badge.displayName = "Badge";
