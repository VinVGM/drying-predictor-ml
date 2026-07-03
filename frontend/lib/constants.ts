import type { FabricType, PredictionMethod } from "@/types/api";

export const BASE_URL =
  process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export const POLL_INTERVAL = 30_000; // ms

export const ADC_MAX = 4095;

export const MIN_READINGS_FOR_PREDICTION = 5;
export const WINDOW_MIN = 15;

export const FABRIC_DURATION_ESTIMATE: Record<FabricType, number> = {
  handkerchief: 91,
  tshirt: 900,
};

export const METHOD_LABELS: Record<PredictionMethod, string> = {
  insufficient_data: "Gathering data…",
  logistic_fit: "Logistic Model",
  rate_based: "Rate Analysis",
  late_linear: "Late-Stage Linear",
  fallback_linear: "Fallback Linear",
};

export const METHOD_COLORS: Record<PredictionMethod, string> = {
  insufficient_data: "text-slate-400",
  logistic_fit: "text-sky-400",
  rate_based: "text-violet-400",
  late_linear: "text-amber-400",
  fallback_linear: "text-orange-400",
};

export const METHOD_BG: Record<PredictionMethod, string> = {
  insufficient_data: "bg-slate-500/15",
  logistic_fit: "bg-sky-500/15",
  rate_based: "bg-violet-500/15",
  late_linear: "bg-amber-500/15",
  fallback_linear: "bg-orange-500/15",
};
