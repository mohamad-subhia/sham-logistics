export function riskSignalColor(
  riskScore: number,
  delayProbability: number,
): string {
  const score = Math.max(riskScore ?? 0, delayProbability ?? 0);
  if (score >= 0.75) return "#f87171";
  if (score >= 0.55) return "#fb923c";
  if (score >= 0.33) return "#fbbf24";
  return "#34d399";
}

export function riskSignalLabel(
  riskScore: number,
  delayProbability: number,
  t: (k: string) => string,
): string {
  const score = Math.max(riskScore ?? 0, delayProbability ?? 0);
  if (score >= 0.75) return t("adminAi.risk.high");
  if (score >= 0.55) return t("adminAi.risk.elevated");
  if (score >= 0.33) return t("adminAi.risk.moderate");
  return t("adminAi.risk.low");
}

export function deliveryStatusLabel(
  delayProbability: number,
  t: (k: string) => string,
): string {
  const d = (delayProbability ?? 0) * 100;
  if (d >= 65) return t("adminAi.status.highDelay");
  if (d >= 40) return t("adminAi.status.moderateDelay");
  if (d >= 22) return t("adminAi.status.minorDelay");
  return t("adminAi.status.onSchedule");
}
