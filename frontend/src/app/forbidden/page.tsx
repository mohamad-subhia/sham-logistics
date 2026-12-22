"use client";

import { Suspense } from "react";
import { useSearchParams } from "next/navigation";
import {
  PermissionDenied,
  type PermissionDeniedReason,
} from "@/components/PermissionDenied";

function ForbiddenInner() {
  const searchParams = useSearchParams();
  const raw = searchParams.get("reason");
  const reason: PermissionDeniedReason =
    raw === "tenant" ? "tenant" : raw === "portal" ? "portal" : "role";

  return <PermissionDenied reason={reason} />;
}

export default function ForbiddenPage() {
  return (
    <Suspense
      fallback={
        <div className="min-h-screen flex items-center justify-center bg-bg-primary">
          <div className="w-10 h-10 rounded-full border-2 border-accent border-t-transparent animate-spin" />
        </div>
      }
    >
      <ForbiddenInner />
    </Suspense>
  );
}
