"use client";

import { useState } from "react";
import { Eye, EyeOff } from "lucide-react";
import { Input } from "@/components/ui/Input";
import { cn } from "@/lib/utils";

export interface PasswordInputProps {
  id?: string;
  value: string;
  onChange: (value: string) => void;
  autoComplete?: string;
  placeholder?: string;
  floatingLabel?: string;
  disabled?: boolean;
  className?: string;
  "aria-label"?: string;
  showLabel?: string;
  hideLabel?: string;
}

/** Accessible password field with show/hide toggle (RTL-safe). */
export function PasswordInput({
  id,
  value,
  onChange,
  autoComplete = "current-password",
  placeholder,
  floatingLabel,
  disabled,
  className,
  "aria-label": ariaLabel,
  showLabel = "Show password",
  hideLabel = "Hide password",
}: PasswordInputProps) {
  const [visible, setVisible] = useState(false);

  return (
    <div className="relative">
      <Input
        id={id}
        type={visible ? "text" : "password"}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        autoComplete={autoComplete}
        placeholder={placeholder}
        floatingLabel={floatingLabel}
        disabled={disabled}
        aria-label={ariaLabel}
        className={cn("pe-10", className)}
      />
      <button
        type="button"
        tabIndex={0}
        onClick={() => setVisible((v) => !v)}
        className="absolute inset-y-0 end-2 flex items-center text-text-muted hover:text-text-primary focus:outline-none focus-visible:ring-2 focus-visible:ring-accent/40 rounded"
        aria-label={visible ? hideLabel : showLabel}
        aria-pressed={visible}
      >
        {visible ? (
          <EyeOff size={16} aria-hidden />
        ) : (
          <Eye size={16} aria-hidden />
        )}
      </button>
    </div>
  );
}
