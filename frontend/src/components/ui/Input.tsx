"use client";

import React from "react";
import { cn } from "@/lib/utils";

interface InputProps extends React.InputHTMLAttributes<HTMLInputElement> {
  floatingLabel?: string;
  disableFloatingLabel?: boolean;
}

export const Input = React.forwardRef<HTMLInputElement, InputProps>(
  (
    {
      className,
      type = "text",
      placeholder,
      floatingLabel,
      disableFloatingLabel = false,
      id,
      ...props
    },
    ref,
  ) => {
    const canFloat =
      !disableFloatingLabel &&
      type !== "hidden" &&
      type !== "file" &&
      !!(floatingLabel || placeholder);
    const labelText = floatingLabel || placeholder || "";
    const labelId = id || props.name;

    if (!canFloat) {
      return (
        <input
          ref={ref}
          id={id}
          type={type}
          className={cn(
            "w-full px-4 py-2 rounded-lg",
            "bg-bg-secondary border border-border-light",
            "text-text-primary placeholder-text-muted",
            "focus:outline-none focus:border-brand-primary focus:ring-1 focus:ring-brand-primary/20 dark:focus:border-amber-300/40 dark:focus:ring-amber-300/20",
            "disabled:opacity-50 disabled:cursor-not-allowed",
            "transition-colors duration-200",
            className,
          )}
          placeholder={placeholder}
          {...props}
        />
      );
    }

    return (
      <div className="relative">
        <input
          ref={ref}
          id={id}
          type={type}
          placeholder=" "
          className={cn(
            "peer w-full px-4 pt-5 pb-2 rounded-lg",
            "bg-bg-secondary border border-border-light",
            "text-text-primary placeholder-transparent",
            "focus:outline-none focus:border-brand-primary focus:ring-1 focus:ring-brand-primary/20 dark:focus:border-amber-300/40 dark:focus:ring-amber-300/20",
            "disabled:opacity-50 disabled:cursor-not-allowed",
            "transition-colors duration-200",
            className,
          )}
          {...props}
        />
        {labelText && (
          <label
            htmlFor={labelId}
            className={cn(
              "absolute start-4 top-1/2 -translate-y-1/2",
              "z-10 bg-bg-secondary px-1 text-text-muted text-sm pointer-events-none",
              "transition-all duration-200",
              "peer-focus:top-0 peer-focus:-translate-y-1/2 peer-focus:text-xs peer-focus:text-brand-primary dark:peer-focus:text-amber-200",
              "peer-[:not(:placeholder-shown)]:top-0 peer-[:not(:placeholder-shown)]:-translate-y-1/2 peer-[:not(:placeholder-shown)]:text-xs",
            )}
          >
            {labelText}
          </label>
        )}
      </div>
    );
  },
);

Input.displayName = "Input";
