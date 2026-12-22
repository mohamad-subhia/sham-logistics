import { describe, expect, it } from "vitest";
import { formatUsageLabel } from "@/lib/billingDisplay";

describe("formatUsageLabel", () => {
  it("shows unlimited label when limit is -1", () => {
    expect(formatUsageLabel(0, -1, "en-US", "Unlimited", "—")).toBe(
      "0 / Unlimited",
    );
    expect(formatUsageLabel(28, -1, "ar-SY", "غير محدود", "—")).toBe(
      "٢٨ / غير محدود",
    );
  });

  it("formats numeric limits", () => {
    expect(formatUsageLabel(5, 100, "en-US", "Unlimited", "—")).toBe("5 / 100");
  });
});
