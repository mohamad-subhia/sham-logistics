import { Suspense } from "react";
import OAuthCallbackClient from "./OAuthCallbackClient";

export default function OAuthCallbackPage() {
  return (
    <Suspense
      fallback={
        <div className="flex min-h-screen items-center justify-center bg-bg-primary px-4">
          <p className="text-text-secondary">Loading…</p>
        </div>
      }
    >
      <OAuthCallbackClient />
    </Suspense>
  );
}
