"use client";
import { AnimatePresence, motion } from "framer-motion";
import { Droplets, Sun } from "lucide-react";
import { cn } from "@/lib/utils";
import type { ClothState } from "@/types/api";

interface StatusBadgeProps {
  state: ClothState | null | undefined;
  size?: "sm" | "md" | "lg";
}

export function StatusBadge({ state, size = "md" }: StatusBadgeProps) {
  const key = state ?? "none";

  const config = {
    WET: {
      label: "WET",
      icon: <Droplets className={size === "lg" ? "w-5 h-5" : "w-3.5 h-3.5"} />,
      className: "bg-blue-500/20 text-blue-300 border-blue-500/30",
      dot: "bg-blue-400",
    },
    DRY: {
      label: "DRY",
      icon: <Sun className={size === "lg" ? "w-5 h-5" : "w-3.5 h-3.5"} />,
      className: "bg-amber-500/20 text-amber-300 border-amber-500/30",
      dot: "bg-amber-400",
    },
    none: {
      label: "NO SESSION",
      icon: null,
      className: "bg-slate-500/20 text-slate-400 border-slate-500/30",
      dot: "bg-slate-500",
    },
  };

  const c = config[key as keyof typeof config] ?? config.none;
  const sizeClass = {
    sm: "text-xs px-2 py-0.5 gap-1",
    md: "text-sm px-3 py-1 gap-1.5",
    lg: "text-base px-4 py-2 gap-2",
  }[size];

  return (
    <AnimatePresence mode="wait">
      <motion.div
        key={key}
        initial={{ opacity: 0, y: -6 }}
        animate={{ opacity: 1, y: 0 }}
        exit={{ opacity: 0, y: 6 }}
        transition={{ duration: 0.2 }}
        className={cn(
          "inline-flex items-center rounded-full border font-semibold tracking-wide",
          sizeClass,
          c.className
        )}
      >
        <span className={cn("w-1.5 h-1.5 rounded-full", c.dot)} />
        {c.icon}
        {c.label}
      </motion.div>
    </AnimatePresence>
  );
}
