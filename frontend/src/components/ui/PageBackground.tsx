"use client";

import React from "react";

/**
 * Ambient backdrop used by every authenticated page. Two radial glows
 * (forest green + warm gold) with a subtle dotted grid on top — same DNA
 * as the landing page hero. Purely decorative, pointer-events: none.
 */
export function PageBackground() {
  return (
    <div
      aria-hidden
      className="pointer-events-none fixed inset-0 -z-10 overflow-hidden"
    >
      <div className="absolute inset-0 bg-[radial-gradient(ellipse_at_top_left,_rgba(11,61,46,0.18),_transparent_55%)] dark:bg-[radial-gradient(ellipse_at_top_left,_rgba(11,61,46,0.35),_transparent_55%)]" />
      <div className="absolute inset-0 bg-[radial-gradient(ellipse_at_bottom_right,_rgba(200,169,81,0.10),_transparent_60%)] dark:bg-[radial-gradient(ellipse_at_bottom_right,_rgba(200,169,81,0.08),_transparent_65%)]" />
      <div
        className="absolute inset-0 opacity-[0.35] dark:opacity-[0.25]"
        style={{
          backgroundImage:
            "radial-gradient(circle at 1px 1px, rgb(var(--border-primary) / 0.6) 1px, transparent 0)",
          backgroundSize: "28px 28px",
          maskImage:
            "radial-gradient(ellipse at center, black 40%, transparent 80%)",
          WebkitMaskImage:
            "radial-gradient(ellipse at center, black 40%, transparent 80%)",
        }}
      />
    </div>
  );
}
