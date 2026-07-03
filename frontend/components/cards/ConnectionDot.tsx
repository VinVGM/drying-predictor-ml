"use client";
import { motion } from "framer-motion";
import { cn } from "@/lib/utils";

interface ConnectionDotProps {
  connected: boolean | undefined;
  className?: string;
}

export function ConnectionDot({ connected, className }: ConnectionDotProps) {
  const color =
    connected === undefined
      ? "bg-slate-400"
      : connected
      ? "bg-green-400"
      : "bg-red-400";

  const ringColor =
    connected === undefined
      ? "border-slate-400/50"
      : connected
      ? "border-green-400/50"
      : "border-red-400/50";

  return (
    <span className={cn("relative inline-flex items-center justify-center w-3 h-3", className)}>
      {connected && (
        <motion.span
          className={cn("absolute inset-0 rounded-full border-2", ringColor)}
          animate={{ scale: [1, 1.8, 1], opacity: [0.8, 0, 0.8] }}
          transition={{ duration: 2, repeat: Infinity, ease: "easeInOut" }}
        />
      )}
      <span className={cn("w-2.5 h-2.5 rounded-full", color)} />
    </span>
  );
}
