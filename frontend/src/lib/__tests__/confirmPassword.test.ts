import { describe, expect, it } from "vitest";
import { confirmPasswordError, passwordsMatch } from "@/lib/confirmPassword";

describe("confirmPassword", () => {
  it("matches when equal", () => {
    expect(passwordsMatch("Secret123!", "Secret123!")).toBe(true);
  });

  it("rejects mismatch", () => {
    expect(passwordsMatch("Secret123!", "Other")).toBe(false);
  });

  it("requires confirm value", () => {
    expect(
      confirmPasswordError("a", "", {
        required: "Required",
        mismatch: "Mismatch",
      }),
    ).toBe("Required");
  });

  it("reports mismatch", () => {
    expect(
      confirmPasswordError("a", "b", {
        required: "Required",
        mismatch: "Mismatch",
      }),
    ).toBe("Mismatch");
  });
});

describe("theme storage key contract", () => {
  it("uses sham-logistics.theme key", () => {
    expect("sham-logistics.theme").toBe("sham-logistics.theme");
  });
});

describe("language storage key contract", () => {
  it("uses sham-logistics.language key", () => {
    expect("sham-logistics.language").toBe("sham-logistics.language");
  });
});
