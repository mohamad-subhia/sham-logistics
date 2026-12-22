"use client";

import { Activity, Sparkles } from "lucide-react";
import { Badge } from "@/components/ui/Badge";
import { Card } from "@/components/ui/Card";
import { AiAnalysisSnapshot } from "@/components/ai/AiAnalysisSnapshot";
import { useLanguage } from "@/context/LanguageContext";
import { matchAnalysesToTrackingEvents } from "@/lib/aiAnalysisMatch";
import { formatDate, getStatusLabel } from "@/lib/utils";
import type { AIAnalysisRecord } from "@/types/ai";
import type { TrackingEvent } from "@/types/index";

interface ShipmentAiTrackingTimelineProps {
  events: TrackingEvent[];
  analyses: AIAnalysisRecord[];
  analysesLoading?: boolean;
}

export function ShipmentAiTrackingTimeline({
  events,
  analyses,
  analysesLoading = false,
}: ShipmentAiTrackingTimelineProps) {
  const { t, language } = useLanguage();
  const markerSide = language === "ar" ? "-right-[7px]" : "-left-[7px]";
  const borderSide = language === "ar" ? "border-r" : "border-l";
  const paddingSide = language === "ar" ? "pr-4 mr-2" : "pl-4 ml-2";

  const sortedEvents = [...events].sort(
    (a, b) =>
      new Date(b.event_time || b.created_at).getTime() -
      new Date(a.event_time || a.created_at).getTime(),
  );

  const { byEventId, unmatched } = matchAnalysesToTrackingEvents(
    events,
    analyses,
  );

  return (
    <div className="space-y-6">
      <Card>
        <h2 className="font-semibold mb-4 flex items-center gap-2">
          <Activity size={18} className="text-accent" />
          {t("detail.timeline")} ({events.length})
        </h2>
        {events.length === 0 ? (
          <p className="text-text-muted text-sm text-center py-6">
            {t("detail.noEvents")}
          </p>
        ) : (
          <ol
            className={`relative ${borderSide} border-border-light ${language === "ar" ? "mr-2" : "ml-2"} space-y-5`}
          >
            {sortedEvents.map((ev) => {
              const matched = byEventId.get(ev.id);
              return (
                <li key={ev.id} className={paddingSide}>
                  <span
                    className={`absolute ${markerSide} mt-1 w-3 h-3 rounded-full bg-accent border-2 border-bg-primary`}
                  />
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge status={ev.status}>
                      {getStatusLabel(ev.status, language)}
                    </Badge>
                    <span className="text-xs text-text-muted">
                      {formatDate(
                        ev.event_time || ev.created_at,
                        "long",
                        language,
                      )}
                    </span>
                    {ev.source ? (
                      <span className="text-[10px] uppercase text-text-muted font-mono">
                        {ev.source}
                      </span>
                    ) : null}
                  </div>
                  <p className="text-sm text-text-secondary mt-1">
                    {ev.location?.address || t("track.locationUpdate")}
                    {ev.latitude != null && ev.longitude != null
                      ? ` · ${ev.latitude.toFixed(4)}, ${ev.longitude.toFixed(4)}`
                      : ""}
                  </p>
                  {ev.notes ? (
                    <p className="text-xs text-text-muted mt-1">{ev.notes}</p>
                  ) : null}

                  {analysesLoading ? (
                    <p className="mt-2 text-xs text-text-muted animate-pulse">
                      {t("detail.aiLoading")}
                    </p>
                  ) : matched ? (
                    <AiAnalysisSnapshot analysis={matched} compact />
                  ) : analyses.length > 0 ? (
                    <p className="mt-2 text-xs text-text-muted italic">
                      {t("detail.aiNoMatchForEvent")}
                    </p>
                  ) : null}
                </li>
              );
            })}
          </ol>
        )}
      </Card>

      {!analysesLoading && unmatched.length > 0 ? (
        <Card>
          <h2 className="font-semibold mb-4 flex items-center gap-2">
            <Sparkles size={18} className="text-accent" />
            {t("detail.aiOrphanSection")} ({unmatched.length})
          </h2>
          <p className="text-xs text-text-muted mb-4">
            {t("detail.aiOrphanHint")}
          </p>
          <ul className="space-y-4">
            {unmatched.map((analysis) => (
              <li key={analysis.id}>
                <AiAnalysisSnapshot analysis={analysis} />
              </li>
            ))}
          </ul>
        </Card>
      ) : null}

      {!analysesLoading && events.length > 0 && analyses.length === 0 ? (
        <Card className="border-dashed">
          <p className="text-sm text-text-muted text-center py-4">
            {t("detail.aiNoAnalyses")}
          </p>
        </Card>
      ) : null}
    </div>
  );
}
