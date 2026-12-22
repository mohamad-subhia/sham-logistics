"use client";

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

interface DataPoint {
  date: string;
  shipments: number;
  delivered: number;
}

interface ShipmentVolumeChartProps {
  data: DataPoint[];
  title?: string;
}

export function ShipmentVolumeChart({ data, title }: ShipmentVolumeChartProps) {
  const { t } = useLanguage();
  const resolvedTitle = title ?? t("dashboard.volume.chartTitle");
  return (
    <div className="glass rounded-xl border border-border-light p-5">
      <div className="flex items-center justify-between mb-4">
        <div>
          <h3 className="font-semibold">{resolvedTitle}</h3>
          <p className="text-xs text-text-muted mt-0.5">
            {t("dashboard.volume.chartDesc")}
          </p>
        </div>
        <div className="flex items-center gap-4 text-xs">
          <span className="flex items-center gap-2">
            <span className="w-2 h-2 rounded-full bg-accent" />
            {t("dashboard.volume.created")}
          </span>
          <span className="flex items-center gap-2">
            <span className="w-2 h-2 rounded-full bg-status-success" />
            {t("dashboard.volume.delivered")}
          </span>
        </div>
      </div>

      <div className="h-64">
        <ResponsiveContainer width="100%" height="100%">
          <AreaChart
            data={data}
            margin={{ top: 10, right: 10, left: -20, bottom: 0 }}
          >
            <defs>
              <linearGradient id="gradCreated" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor="#C8A951" stopOpacity={0.4} />
                <stop offset="100%" stopColor="#C8A951" stopOpacity={0} />
              </linearGradient>
              <linearGradient id="gradDelivered" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor="#22C55E" stopOpacity={0.4} />
                <stop offset="100%" stopColor="#22C55E" stopOpacity={0} />
              </linearGradient>
            </defs>
            <CartesianGrid
              strokeDasharray="3 3"
              stroke="rgba(255,255,255,0.05)"
            />
            <XAxis
              dataKey="date"
              stroke="#6B7F77"
              fontSize={11}
              tickLine={false}
              axisLine={false}
            />
            <YAxis
              stroke="#6B7F77"
              fontSize={11}
              tickLine={false}
              axisLine={false}
            />
            <Tooltip
              contentStyle={{
                background: "#152019",
                border: "1px solid #2A3F35",
                borderRadius: 8,
                fontSize: 12,
              }}
              labelStyle={{ color: "#F0F0F0" }}
            />
            <Area
              type="monotone"
              dataKey="shipments"
              stroke="#C8A951"
              fill="url(#gradCreated)"
              strokeWidth={2}
            />
            <Area
              type="monotone"
              dataKey="delivered"
              stroke="#22C55E"
              fill="url(#gradDelivered)"
              strokeWidth={2}
            />
          </AreaChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}
