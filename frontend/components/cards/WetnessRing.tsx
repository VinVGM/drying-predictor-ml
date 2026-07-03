"use client";
import { useEffect, useRef } from "react";
import { motion, useSpring, useTransform } from "framer-motion";
import { dryingProgress, wetnessToColor } from "@/lib/utils";

interface WetnessRingProps {
  wetness: number | null | undefined;
  size?: number;
}

export function WetnessRing({ wetness, size = 240 }: WetnessRingProps) {
  const progress = dryingProgress(wetness);
  const color = wetnessToColor(wetness);

  const strokeWidth = size * 0.065;
  const radius = (size - strokeWidth) / 2;
  const cx = size / 2;
  const cy = size / 2;
  const circumference = 2 * Math.PI * radius;

  // Animate stroke-dashoffset smoothly
  const springValue = useSpring(progress, { stiffness: 60, damping: 20 });
  const dashOffset = useTransform(
    springValue,
    [0, 100],
    [circumference, 0]
  );

  // Update spring target when progress changes
  useEffect(() => {
    springValue.set(progress);
  }, [progress, springValue]);

  const isDry = progress >= 97;
  const decorativeR = radius + strokeWidth * 1.6;
  const decCircumference = 2 * Math.PI * decorativeR;

  return (
    <div className="relative inline-flex items-center justify-center" style={{ width: size, height: size }}>
      {/* Outer decorative spinning ring */}
      <motion.svg
        className="absolute inset-0"
        width={size + strokeWidth * 4}
        height={size + strokeWidth * 4}
        style={{ top: -strokeWidth * 2, left: -strokeWidth * 2 }}
        animate={{ rotate: 360 }}
        transition={{ duration: 20, repeat: Infinity, ease: "linear" }}
      >
        <circle
          cx={(size + strokeWidth * 4) / 2}
          cy={(size + strokeWidth * 4) / 2}
          r={decorativeR + strokeWidth * 1.5}
          fill="none"
          stroke={color}
          strokeWidth={1}
          strokeDasharray={`${decCircumference * 0.08} ${decCircumference * 0.92}`}
          opacity={0.2}
        />
      </motion.svg>

      {/* Main ring */}
      <svg width={size} height={size} className="relative z-10 -rotate-90">
        {/* Track */}
        <circle
          cx={cx}
          cy={cy}
          r={radius}
          fill="none"
          stroke="rgba(255,255,255,0.06)"
          strokeWidth={strokeWidth}
        />
        {/* Progress arc */}
        <motion.circle
          cx={cx}
          cy={cy}
          r={radius}
          fill="none"
          stroke={color}
          strokeWidth={strokeWidth}
          strokeLinecap="round"
          strokeDasharray={circumference}
          style={{ strokeDashoffset: dashOffset }}
          filter={`drop-shadow(0 0 ${strokeWidth * 0.8}px ${color})`}
        />
      </svg>

      {/* Center text */}
      <div className="absolute inset-0 flex flex-col items-center justify-center z-20">
        <motion.span
          key={progress}
          initial={{ opacity: 0, scale: 0.8 }}
          animate={
            isDry
              ? { opacity: 1, scale: [1, 1.15, 0.95, 1.05, 1] }
              : { opacity: 1, scale: 1 }
          }
          transition={{ duration: isDry ? 0.6 : 0.3 }}
          className="font-bold tabular-nums leading-none"
          style={{ fontSize: size * 0.18, color }}
        >
          {progress}%
        </motion.span>
        <span
          className="text-muted-foreground tabular-nums"
          style={{ fontSize: size * 0.07 }}
        >
          {wetness ?? "--"} / 4095
        </span>
        <span
          className="text-muted-foreground/60 uppercase tracking-wider mt-1"
          style={{ fontSize: size * 0.055 }}
        >
          {isDry ? "DRY" : "DRYING"}
        </span>
      </div>
    </div>
  );
}
