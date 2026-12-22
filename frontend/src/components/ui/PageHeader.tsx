"use client";

import React from "react";
import { motion } from "framer-motion";
import { type LucideIcon } from "lucide-react";
import { cn } from "@/lib/utils";

interface PageHeaderProps {
  /** Eyebrow / role label shown above the title (e.g. "Admin"). */
  eyebrow?: string;
  /** Icon shown in the eyebrow chip. */
  eyebrowIcon?: LucideIcon;
  /** Main page heading. */
  title: React.ReactNode;
  /** Supporting description shown under the title. */
  description?: React.ReactNode;
  /** Primary action buttons / chips rendered at the end of the row. */
  actions?: React.ReactNode;
  /** Small pills of metadata shown between title and actions. */
  meta?: React.ReactNode;
  className?: string;
}

export function PageHeader({
  eyebrow,
  eyebrowIcon: EyebrowIcon,
  title,
  description,
  actions,
  meta,
  className,
}: PageHeaderProps) {
  return (
    <motion.header
      initial={{ opacity: 0, y: 12 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.45, ease: "easeOut" }}
      className={cn(
        "relative overflow-hidden rounded-2xl border border-border-light",
        "bg-bg-secondary/70 backdrop-blur-sm",
        "px-4 py-5 sm:px-6 sm:py-6 md:px-8 md:py-7",
        "shadow-soft",
        className,
      )}
    >
      {/* Decorative glow inside the header */}
      <div
        aria-hidden
        className="pointer-events-none absolute -top-24 -right-24 h-64 w-64 rounded-full bg-accent/10 blur-3xl"
      />
      <div
        aria-hidden
        className="pointer-events-none absolute -bottom-24 -left-10 h-48 w-48 rounded-full bg-brand-primary/15 blur-3xl"
      />

      <div className="relative grid gap-5 lg:grid-cols-[minmax(0,1fr)_auto] lg:items-start lg:gap-6 xl:gap-8">
        <div className="min-w-0 [min-width:min(100%,17.5rem)]">
          {eyebrow && (
            <div className="inline-flex max-w-full items-center gap-2 rounded-full border border-accent/30 bg-accent/10 px-3 py-1 text-xs font-medium uppercase tracking-wider text-accent">
              {EyebrowIcon && <EyebrowIcon size={12} className="shrink-0" />}
              <span className="truncate">{eyebrow}</span>
            </div>
          )}
          <h1 className="mt-3 text-balance text-2xl font-bold leading-tight text-text-primary md:text-3xl">
            {title}
          </h1>
          {description && (
            <p className="mt-2 max-w-2xl text-pretty text-sm leading-relaxed text-text-secondary md:text-base">
              {description}
            </p>
          )}
          {meta && (
            <div className="mt-4 flex flex-wrap items-center gap-2">{meta}</div>
          )}
        </div>

        {actions && (
          <div className="flex w-full min-w-0 flex-col gap-2 sm:flex-row sm:flex-wrap sm:items-center lg:max-w-md lg:justify-end xl:max-w-none xl:[&>*]:shrink-0">
            {actions}
          </div>
        )}
      </div>
    </motion.header>
  );
}
