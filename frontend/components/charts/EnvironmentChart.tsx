"use client";
import {
  ComposedChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
  ResponsiveContainer,
} from "recharts";
import type { SensorReading } from "@/types/api";

interface EnvironmentChartProps {
  readings: SensorReading[];
}

function CustomTooltip({ active, payload, label }: any) {
  if (!active || !payload?.length) return null;
  return (
    <div className="rounded-xl border border-white/10 bg-[#111827] p-3 shadow-xl text-xs space-y-1">
      <p className="font-semibold text-foreground">{label} min</p>
      {payload.map((p: any) => (
        <p key={p.dataKey} style={{ color: p.color }}>
          {p.name}: {Number(p.value).toFixed(1)}
          {p.dataKey === "temperature" ? "°C" : "%"}
        </p>
      ))}
    </div>
  );
}

export function EnvironmentChart({ readings }: EnvironmentChartProps) {
  if (!readings.length) return null;

  return (
    <ResponsiveContainer width="100%" height={200}>
      <ComposedChart data={readings} margin={{ top: 8, right: 40, left: 0, bottom: 0 }}>
        <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.05)" />
        <XAxis
          dataKey="elapsed_min"
          tick={{ fill: "#6b7280", fontSize: 11 }}
          tickLine={false}
          axisLine={{ stroke: "rgba(255,255,255,0.08)" }}
        />
        <YAxis
          yAxisId="temp"
          domain={["auto", "auto"]}
          tick={{ fill: "#f97316", fontSize: 11 }}
          tickLine={false}
          axisLine={false}
          label={{ value: "°C", position: "insideTopLeft", fill: "#f97316", fontSize: 11 }}
        />
        <YAxis
          yAxisId="hum"
          orientation="right"
          domain={["auto", "auto"]}
          tick={{ fill: "#60a5fa", fontSize: 11 }}
          tickLine={false}
          axisLine={false}
          label={{ value: "%", position: "insideTopRight", fill: "#60a5fa", fontSize: 11 }}
        />
        <Tooltip content={<CustomTooltip />} />
        <Legend
          wrapperStyle={{ fontSize: "11px", paddingTop: "8px" }}
          formatter={(value) => <span style={{ color: "#94a3b8" }}>{value}</span>}
        />
        <Line
          yAxisId="temp"
          type="monotone"
          dataKey="temperature"
          name="Temperature"
          stroke="#f97316"
          strokeWidth={2}
          dot={false}
          isAnimationActive={false}
        />
        <Line
          yAxisId="hum"
          type="monotone"
          dataKey="humidity"
          name="Humidity"
          stroke="#60a5fa"
          strokeWidth={2}
          dot={false}
          isAnimationActive={false}
        />
      </ComposedChart>
    </ResponsiveContainer>
  );
}
