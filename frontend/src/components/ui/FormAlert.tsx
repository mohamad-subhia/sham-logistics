"use client";

import { AlertCircle, CheckCircle2, Info } from "lucide-react";

import { cn } from "@/lib/utils";

type FormAlertTone = "error" | "success" | "info" | "danger";

interface FormAlertProps {
  tone?: FormAlertTone;
  children: React.ReactNode;
  className?: string;
  role?: "alert" | "status";
}

const toneStyles: Record<FormAlertTone, string> = {
  error: "border-status-danger/30 bg-status-danger/10 text-status-danger",
  danger: "border-status-danger/30 bg-status-danger/10 text-status-danger",
  success: "border-status-success/30 bg-status-success/10 text-status-success",
  info: "border-status-info/30 bg-status-info/10 text-status-info",
};

const icons: Record<FormAlertTone, typeof AlertCircle> = {
  error: AlertCircle,
  danger: AlertCircle,
  success: CheckCircle2,
  info: Info,
};

export function FormAlert({
  tone = "error",
  children,
  className,
  role = tone === "success" ? "status" : "alert",
}: FormAlertProps) {
  const Icon = icons[tone];
  return (
    <div
      role={role}
      className={cn(
        "flex items-start gap-2 rounded-lg border px-3 py-2 text-sm",
        toneStyles[tone],
        className,
      )}
    >
      <Icon size={16} className="mt-0.5 shrink-0" aria-hidden />
      <div className="min-w-0 flex-1">{children}</div>
    </div>
  );
}
