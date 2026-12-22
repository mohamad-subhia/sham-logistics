"use client";

import { CdnImage } from "@/components/files/CdnImage";
import { withCacheBust } from "@/lib/cdn";

type Props = {
  fullName?: string | null;
  avatarUrl?: string | null;
  size?: "sm" | "md";
  className?: string;
};

function initialsFrom(name: string | null | undefined): string {
  return (
    name
      ?.split(/\s+/)
      .map((p) => p[0])
      .filter(Boolean)
      .slice(0, 2)
      .join("")
      .toUpperCase() || "U"
  );
}

const sizeMap = {
  sm: { box: "h-8 w-8 text-xs", img: 32 },
  md: { box: "h-10 w-10 text-sm", img: 40 },
} as const;

/** Profile image from R2/CDN, or initials fallback. */
export function UserAvatar({
  fullName,
  avatarUrl,
  size = "sm",
  className = "",
}: Props) {
  const initials = initialsFrom(fullName);
  const display = avatarUrl ? withCacheBust(avatarUrl) : null;
  const { box, img } = sizeMap[size];
  const base = `flex shrink-0 items-center justify-center overflow-hidden rounded-full border border-accent/40 ${box} ${className}`;

  if (display) {
    return (
      <div className={`${base} bg-bg-secondary`}>
        <CdnImage
          src={display}
          alt={fullName || "Profile"}
          width={img}
          height={img}
          className="h-full w-full object-cover"
        />
      </div>
    );
  }

  return (
    <div className={`${base} bg-accent/20 font-semibold text-accent`}>
      {initials}
    </div>
  );
}
