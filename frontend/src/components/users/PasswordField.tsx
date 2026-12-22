"use client";

import { useMemo, useState } from "react";
import { Eye, EyeOff } from "lucide-react";
import { Input } from "@/components/ui/Input";
import { cn } from "@/lib/utils";

export function getPasswordScore(password: string): number {
  let score = 0;
  if (password.length >= 8) score++;
  if (/[A-Z]/.test(password)) score++;
  if (/[0-9]/.test(password)) score++;
  if (/[^A-Za-z0-9]/.test(password)) score++;
  return score;
}

const STRENGTH_KEYS = [
  "users.password.weak",
  "users.password.fair",
  "users.password.good",
  "users.password.strong",
  "users.password.strong",
] as const;

const STRENGTH_COLORS = [
  "bg-status-danger",
  "bg-status-danger",
  "bg-status-warning",
  "bg-status-info",
  "bg-status-success",
];

interface PasswordFieldProps {
  id: string;
  label: string;
  value: string;
  onChange: (value: string) => void;
  error?: string;
  autoComplete?: string;
  t: (key: string) => string;
}

export function PasswordField({
  id,
  label,
  value,
  onChange,
  error,
  autoComplete = "new-password",
  t,
}: PasswordFieldProps) {
  const [visible, setVisible] = useState(false);
  const score = useMemo(() => getPasswordScore(value), [value]);
  const strengthIndex = value.length === 0 ? -1 : Math.min(score, 4);

  return (
    <div className="space-y-2">
      <div className="relative">
        <Input
          id={id}
          type={visible ? "text" : "password"}
          value={value}
          onChange={(e) => onChange(e.target.value)}
          autoComplete={autoComplete}
          placeholder={label}
          className={cn("pe-10", error && "border-status-danger")}
        />
        <button
          type="button"
          onClick={() => setVisible((v) => !v)}
          className="absolute inset-y-0 end-2 flex items-center text-text-muted hover:text-text-primary"
          aria-label={
            visible ? t("users.password.hide") : t("users.password.show")
          }
        >
          {visible ? <EyeOff size={16} /> : <Eye size={16} />}
        </button>
      </div>
      {value.length > 0 && (
        <div className="space-y-1">
          <div className="flex gap-1">
            {STRENGTH_COLORS.map((color, i) => (
              <span
                key={color + i}
                className={cn(
                  "h-1 flex-1 rounded-full bg-bg-secondary",
                  i <= strengthIndex && color,
                )}
              />
            ))}
          </div>
          <p className="text-xs text-text-muted">
            {t(STRENGTH_KEYS[Math.max(strengthIndex, 0)])}
          </p>
        </div>
      )}
      {error ? <p className="text-xs text-status-danger">{error}</p> : null}
    </div>
  );
}
