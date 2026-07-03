"use client";
import { motion } from "framer-motion";
import { cn } from "@/lib/utils";
import { METHOD_LABELS, METHOD_COLORS, METHOD_BG } from "@/lib/constants";
import type { PredictionMethod } from "@/types/api";

interface MethodBadgeProps {
  method: PredictionMethod | null | undefined;
}

export function MethodBadge({ method }: MethodBadgeProps) {
  if (!method) return null;
  const label = METHOD_LABELS[method];
  const color = METHOD_COLORS[method];
  const bg = METHOD_BG[method];
  const isPulsing = method !== "insufficient_data";

  return (
    <div className={cn("inline-flex items-center gap-2 rounded-full px-3 py-1 text-xs font-medium border border-white/5", bg, color)}>
      {isPulsing && (
        <motion.span
          className="w-1.5 h-1.5 rounded-full bg-current"
          animate={{ opacity: [1, 0.3, 1] }}
          transition={{ duration: 1.5, repeat: Infinity }}
        />
      )}
      {label}
    </div>
  );
}
