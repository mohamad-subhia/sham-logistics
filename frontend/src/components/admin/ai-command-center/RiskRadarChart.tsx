"use client";

import {
  PolarAngleAxis,
  PolarGrid,
  PolarRadiusAxis,
  Radar,
  RadarChart,
  ResponsiveContainer,
} from "recharts";
import type { RiskRadar } from "@/types/aiCommandCenter";

interface RiskRadarChartProps {
  data: RiskRadar;
  className?: string;
}

export function RiskRadarChart({ data, className = "" }: RiskRadarChartProps) {
  const chartData = [
    { axis: "Ops", value: data.operational },
    { axis: "Weather", value: data.weather },
    { axis: "Traffic", value: data.traffic },
    { axis: "Security", value: data.security },
    { axis: "Border", value: data.border },
    { axis: "Driver", value: data.driver },
  ];

  return (
    <div className={`h-[220px] w-full ${className}`}>
      <ResponsiveContainer width="100%" height="100%">
        <RadarChart data={chartData} cx="50%" cy="50%" outerRadius="72%">
          <PolarGrid stroke="rgba(255,255,255,0.12)" />
          <PolarAngleAxis
            dataKey="axis"
            tick={{ fill: "#94a3b8", fontSize: 10 }}
          />
          <PolarRadiusAxis
            angle={30}
            domain={[0, 100]}
            tick={false}
            axisLine={false}
          />
          <Radar
            name="Risk"
            dataKey="value"
            stroke="#34d399"
            fill="#34d399"
            fillOpacity={0.35}
          />
        </RadarChart>
      </ResponsiveContainer>
    </div>
  );
}
