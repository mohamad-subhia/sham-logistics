export type PublicRiskLevel = "low" | "medium" | "high";

export interface PublicDeliveryInsight {
  delay_probability: number;
  risk_level: PublicRiskLevel | string;
  summary?: string | null;
  factors?: unknown;
}
