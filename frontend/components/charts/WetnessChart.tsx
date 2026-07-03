"use client";
import {
  ComposedChart,
  Line,
  Area,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ReferenceLine,
  ResponsiveContainer,
} from "recharts";
import type { SensorReading } from "@/types/api";

interface WetnessChartProps {
  readings: SensorReading[];
}

function CustomTooltip({ active, payload, label }: any) {
  if (!active || !payload?.length) return null;
  const d = payload[0]?.payload as SensorReading;
  return (
    <div className="rounded-xl border border-white/10 bg-[#111827] p-3 shadow-xl text-xs space-y-1">
      <p className="font-semibold text-foreground">Elapsed: {label} min</p>
      <p className="text-blue-300">Wetness: {d.wetness} ADC</p>
      <p className={d.state === "DRY" ? "text-amber-400" : "text-blue-400"}>
        State: {d.state}
      </p>
    </div>
  );
}

export function WetnessChart({ readings }: WetnessChartProps) {
  if (!readings.length) return null;

  return (
    <ResponsiveContainer width="100%" height={320}>
      <ComposedChart data={readings} margin={{ top: 10, right: 16, left: 0, bottom: 0 }}>
        <defs>
          <linearGradient id="wetnessStroke" x1="0" y1="0" x2="1" y2="0">
            <stop offset="0%"   stopColor="#3b82f6" />
            <stop offset="50%"  stopColor="#14b8a6" />
            <stop offset="100%" stopColor="#f59e0b" />
          </linearGradient>
          <linearGradient id="wetnessFill" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%"   stopColor="#14b8a6" stopOpacity={0.15} />
            <stop offset="100%" stopColor="#14b8a6" stopOpacity={0} />
          </linearGradient>
        </defs>
        <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.05)" />
        <XAxis
          dataKey="elapsed_min"
          tick={{ fill: "#6b7280", fontSize: 11 }}
          label={{ value: "Elapsed (min)", position: "insideBottomRight", offset: -8, fill: "#6b7280", fontSize: 11 }}
          tickLine={false}
          axisLine={{ stroke: "rgba(255,255,255,0.08)" }}
        />
        <YAxis
          domain={[0, 4095]}
          tick={{ fill: "#6b7280", fontSize: 11 }}
          tickLine={false}
          axisLine={false}
          label={{ value: "Wetness ADC", angle: -90, position: "insideLeft", fill: "#6b7280", fontSize: 11 }}
        />
        <Tooltip content={<CustomTooltip />} />
        <Area
          type="monotone"
          dataKey="wetness"
          fill="url(#wetnessFill)"
          stroke="none"
          isAnimationActive={false}
        />
        <Line
          type="monotone"
          dataKey="wetness"
          stroke="url(#wetnessStroke)"
          strokeWidth={2.5}
          dot={{ r: 3.5, fill: "#0a0f1e", stroke: "#14b8a6", strokeWidth: 1.5 }}
          activeDot={{ r: 6, fill: "#14b8a6", strokeWidth: 0 }}
          isAnimationActive={false}
        />
        <ReferenceLine
          y={4095}
          stroke="#f59e0b"
          strokeDasharray="5 5"
          strokeWidth={1}
          label={{ value: "DRY", position: "insideTopRight", fill: "#f59e0b", fontSize: 10 }}
        />
      </ComposedChart>
    </ResponsiveContainer>
  );
}
