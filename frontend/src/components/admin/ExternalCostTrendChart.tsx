"use client";

import { useId, useMemo } from "react";
import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { useLanguage } from "@/context/LanguageContext";

export interface ExternalCostTrendPoint {
  label: string;
  cost: number;
}

interface ExternalCostTrendChartProps {
  title: string;
  points: ExternalCostTrendPoint[];
}

export function ExternalCostTrendChart({
  title,
  points,
}: ExternalCostTrendChartProps) {
  const { t } = useLanguage();
  const gradientId = useId().replace(/:/g, "");
  const latest = points.length ? points[points.length - 1].cost : 0;

  const yDomain = useMemo(() => {
    if (!points.length) return [0, 1] as [number, number];
    const values = points.map((p) => p.cost);
    const min = Math.min(...values);
    const max = Math.max(...values);
    const pad = Math.max((max - min) * 0.15, max * 0.05, 0.001);
    return [Math.max(0, min - pad), max + pad] as [number, number];
  }, [points]);

  return (
    <div className="rounded-lg border border-border-light p-3">
      <div className="mb-2 flex items-center justify-between text-[11px] text-text-muted">
        <span className="font-medium text-text-secondary">{title}</span>
        <span className="tabular-nums font-semibold text-text-primary">
          €{latest.toFixed(4)}
        </span>
      </div>
      {points.length < 2 ? (
        <p className="flex h-40 items-center justify-center text-xs text-text-muted">
          {t("adminNav.externalTrendEmpty")}
        </p>
      ) : (
        <div className="h-40 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <AreaChart
              data={points}
              margin={{ top: 8, right: 8, left: 0, bottom: 0 }}
            >
              <defs>
                <linearGradient id={gradientId} x1="0" y1="0" x2="0" y2="1">
                  <stop offset="0%" stopColor="#C8A951" stopOpacity={0.45} />
                  <stop offset="100%" stopColor="#C8A951" stopOpacity={0.05} />
                </linearGradient>
              </defs>
              <CartesianGrid
                strokeDasharray="3 3"
                stroke="rgba(42, 63, 53, 0.35)"
                vertical={false}
              />
              <XAxis
                dataKey="label"
                tick={{ fontSize: 10, fill: "#6B7F77" }}
                tickLine={false}
                axisLine={false}
                interval="preserveStartEnd"
                minTickGap={24}
              />
              <YAxis
                domain={yDomain}
                tick={{ fontSize: 10, fill: "#6B7F77" }}
                tickLine={false}
                axisLine={false}
                width={48}
                tickFormatter={(v: number) => `€${Number(v).toFixed(3)}`}
              />
              <Tooltip
                cursor={{
                  stroke: "#C8A951",
                  strokeWidth: 1,
                  strokeDasharray: "4 4",
                }}
                contentStyle={{
                  background: "#152019",
                  border: "1px solid #2A3F35",
                  borderRadius: 8,
                  fontSize: 12,
                }}
                labelStyle={{ color: "#F0F0F0", marginBottom: 4 }}
                formatter={(value: number) => [
                  `€${Number(value).toFixed(4)}`,
                  t("adminNav.externalTrendCost"),
                ]}
              />
              <Area
                type="monotone"
                dataKey="cost"
                stroke="#C8A951"
                strokeWidth={2}
                fill={`url(#${gradientId})`}
                dot={{ r: 2, fill: "#C8A951", strokeWidth: 0 }}
                activeDot={{
                  r: 4,
                  fill: "#E4C76A",
                  stroke: "#152019",
                  strokeWidth: 2,
                }}
              />
            </AreaChart>
          </ResponsiveContainer>
        </div>
      )}
    </div>
  );
}
