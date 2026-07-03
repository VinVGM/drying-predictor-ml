import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";
import { ADC_MAX, FABRIC_DURATION_ESTIMATE } from "@/lib/constants";
import type { FabricType } from "@/types/api";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

/** ADC 0 (wet) → 0%, ADC 4095 (dry) → 100% */
export function dryingProgress(wetness: number | null | undefined): number {
  if (wetness == null) return 0;
  return Math.round((Math.max(0, Math.min(ADC_MAX, wetness)) / ADC_MAX) * 100);
}

/**
 * Returns rgb color interpolating:
 *   0%   → #3b82f6 (blue)
 *   50%  → #14b8a6 (teal)
 *   100% → #f59e0b (amber)
 */
export function wetnessToColor(wetness: number | null | undefined): string {
  const pct = dryingProgress(wetness) / 100;
  const blue  = { r: 59,  g: 130, b: 246 };
  const teal  = { r: 20,  g: 184, b: 166 };
  const amber = { r: 245, g: 158, b: 11  };

  let r: number, g: number, b: number;
  if (pct <= 0.5) {
    const t = pct / 0.5;
    r = Math.round(blue.r + (teal.r - blue.r) * t);
    g = Math.round(blue.g + (teal.g - blue.g) * t);
    b = Math.round(blue.b + (teal.b - blue.b) * t);
  } else {
    const t = (pct - 0.5) / 0.5;
    r = Math.round(teal.r + (amber.r - teal.r) * t);
    g = Math.round(teal.g + (amber.g - teal.g) * t);
    b = Math.round(teal.b + (amber.b - teal.b) * t);
  }
  return `rgb(${r},${g},${b})`;
}

/** Minutes → "1h 5m" or "47m" or "--" */
export function formatMinutes(min: number | null | undefined): string {
  if (min == null) return "--";
  const m = Math.round(min);
  if (m < 0) return "--";
  if (m >= 60) {
    const h = Math.floor(m / 60);
    const rem = m % 60;
    return rem > 0 ? `${h}h ${rem}m` : `${h}h`;
  }
  return `${m}m`;
}

/** 0–100 progress through session */
export function timeProgress(
  elapsed: number | null | undefined,
  remaining: number | null | undefined,
  total: number | null | undefined,
  fabricType: FabricType
): number {
  if (elapsed == null) return 0;
  if (total != null && total > 0)
    return Math.min(100, Math.round((elapsed / total) * 100));
  if (remaining != null && remaining > 0)
    return Math.min(100, Math.round((elapsed / (elapsed + remaining)) * 100));
  const ceiling = FABRIC_DURATION_ESTIMATE[fabricType];
  return Math.min(100, Math.round((elapsed / ceiling) * 100));
}

/** "just now", "2m ago", "1h ago" */
export function relativeTime(isoStr: string | null | undefined): string {
  if (!isoStr) return "never";
  const diff = Math.floor((Date.now() - new Date(isoStr).getTime()) / 1000);
  if (diff < 10) return "just now";
  if (diff < 60) return `${diff}s ago`;
  if (diff < 3600) return `${Math.floor(diff / 60)}m ago`;
  return `${Math.floor(diff / 3600)}h ago`;
}
