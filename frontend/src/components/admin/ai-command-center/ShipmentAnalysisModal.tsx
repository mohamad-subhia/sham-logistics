"use client";

import { X } from "lucide-react";
import { motion, AnimatePresence } from "framer-motion";
import { useLanguage } from "@/context/LanguageContext";
import type {
  ShipmentIntelligence,
  TopRiskShipment,
} from "@/types/aiCommandCenter";
import { RiskRadarChart } from "./RiskRadarChart";

interface ShipmentAnalysisModalProps {
  open: boolean;
  preview: TopRiskShipment | null;
  detail: ShipmentIntelligence | null;
  onClose: () => void;
}

export function ShipmentAnalysisModal({
  open,
  preview,
  detail,
  onClose,
}: ShipmentAnalysisModalProps) {
  const { t } = useLanguage();

  return (
    <AnimatePresence>
      {open && preview ? (
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/60 backdrop-blur-sm"
          onClick={onClose}
        >
          <motion.div
            initial={{ opacity: 0, scale: 0.96, y: 12 }}
            animate={{ opacity: 1, scale: 1, y: 0 }}
            exit={{ opacity: 0, scale: 0.96, y: 12 }}
            onClick={(e) => e.stopPropagation()}
            className="w-full max-w-2xl max-h-[90vh] overflow-y-auto rounded-2xl border border-white/15 bg-bg-card/95 p-6 shadow-2xl"
          >
            <div className="flex items-start justify-between gap-3 mb-4">
              <div>
                <p className="text-[10px] uppercase tracking-wider text-accent">
                  {t("adminAi.modal.title")}
                </p>
                <h2 className="font-mono text-xl font-bold">
                  {preview.tracking_number}
                </h2>
                <p className="text-sm text-text-muted">{preview.tenant_name}</p>
              </div>
              <button
                type="button"
                onClick={onClose}
                className="rounded-lg p-2 text-text-muted hover:bg-bg-secondary"
                aria-label={t("common.close")}
              >
                <X size={18} />
              </button>
            </div>

            {detail ? (
              <div className="space-y-4 text-sm">
                <div className="grid grid-cols-3 gap-3">
                  <Metric
                    label={t("adminAi.risk")}
                    value={`${(detail.risk_score * 100).toFixed(0)}%`}
                  />
                  <Metric
                    label={t("adminAi.delay")}
                    value={`${(detail.delay_probability * 100).toFixed(0)}%`}
                  />
                  <Metric
                    label={t("adminAi.conf")}
                    value={`${detail.confidence_score.toFixed(0)}%`}
                  />
                </div>
                <p className="text-text-secondary leading-relaxed">
                  {detail.ai_narrative}
                </p>
                <RiskRadarChart data={detail.risk_radar} />
                <div>
                  <p className="text-xs font-semibold mb-2">
                    {t("adminAi.recentAnalyses")}
                  </p>
                  <ul className="space-y-2 max-h-40 overflow-y-auto">
                    {detail.recent_analyses.map((a, i) => (
                      <li
                        key={String(a.id ?? i)}
                        className="rounded-lg border border-border-light/60 px-3 py-2 text-xs"
                      >
                        <span className="text-text-muted">
                          {a.analyzed_at ? String(a.analyzed_at) : "—"}
                        </span>
                        <span className="mx-2">·</span>
                        <span>
                          risk {(Number(a.risk_score) * 100).toFixed(0)}% ·
                          delay {(Number(a.delay_probability) * 100).toFixed(0)}
                          %
                        </span>
                      </li>
                    ))}
                  </ul>
                </div>
              </div>
            ) : (
              <p className="text-text-muted text-sm">{t("common.loading")}</p>
            )}
          </motion.div>
        </motion.div>
      ) : null}
    </AnimatePresence>
  );
}

function Metric({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-xl bg-bg-secondary/50 px-3 py-2">
      <p className="text-[10px] text-text-muted">{label}</p>
      <p className="text-lg font-semibold">{value}</p>
    </div>
  );
}
