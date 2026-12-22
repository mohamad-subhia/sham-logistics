import type { AIAnalysisRecord } from "@/types/ai";
import type { TrackingEvent } from "@/types/index";

/** Max gap between tracking event time and AI `analyzed_at` to treat as same operation. */
const MATCH_WINDOW_MS = 20 * 60 * 1000;

function parseMs(iso: string | null | undefined): number | null {
  if (!iso) return null;
  const ms = Date.parse(iso);
  return Number.isFinite(ms) ? ms : null;
}

export function trackingEventMs(ev: TrackingEvent): number {
  return parseMs(ev.event_time) ?? parseMs(ev.created_at) ?? 0;
}

export function analysisMs(a: AIAnalysisRecord): number {
  return parseMs(a.analyzed_at) ?? 0;
}

export function matchAnalysesToTrackingEvents(
  events: TrackingEvent[],
  analyses: AIAnalysisRecord[],
): {
  byEventId: Map<string, AIAnalysisRecord>;
  unmatched: AIAnalysisRecord[];
} {
  const byEventId = new Map<string, AIAnalysisRecord>();
  const usedAnalysisIds = new Set<string>();

  const sortedEvents = [...events].sort(
    (a, b) => trackingEventMs(b) - trackingEventMs(a),
  );

  for (const ev of sortedEvents) {
    const eventMs = trackingEventMs(ev);
    if (!eventMs) continue;

    let best: AIAnalysisRecord | null = null;
    let bestDelta = MATCH_WINDOW_MS + 1;

    for (const analysis of analyses) {
      if (usedAnalysisIds.has(analysis.id)) continue;
      const aMs = analysisMs(analysis);
      if (!aMs) continue;
      const delta = Math.abs(aMs - eventMs);
      if (delta <= MATCH_WINDOW_MS && delta < bestDelta) {
        best = analysis;
        bestDelta = delta;
      }
    }

    if (best) {
      usedAnalysisIds.add(best.id);
      byEventId.set(ev.id, best);
    }
  }

  const unmatched = analyses
    .filter((a) => !usedAnalysisIds.has(a.id))
    .sort((a, b) => analysisMs(b) - analysisMs(a));

  return { byEventId, unmatched };
}

export function riskToneFromScore(
  score: number,
): "success" | "warning" | "danger" {
  const pct = Math.round(score * 100);
  if (pct < 35) return "success";
  if (pct < 70) return "warning";
  return "danger";
}
