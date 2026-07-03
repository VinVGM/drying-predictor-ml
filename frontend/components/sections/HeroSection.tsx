"use client";
import { useEffect, useState } from "react";
import { motion } from "framer-motion";
import { WetnessRing } from "@/components/cards/WetnessRing";
import { StatusBadge } from "@/components/cards/StatusBadge";
import { cn, relativeTime } from "@/lib/utils";
import type { PredictionResponse, SessionResponse, StatusResponse, FabricType } from "@/types/api";

interface HeroSectionProps {
  status: StatusResponse | undefined;
  prediction: PredictionResponse | undefined;
  session: SessionResponse | undefined;
  effectiveFabric: FabricType;
  onFabricChange: (f: FabricType) => void;
  isUpdating: boolean;
}

const container = {
  hidden: {},
  show: { transition: { staggerChildren: 0.1 } },
};
const item = {
  hidden: { opacity: 0, y: 20 },
  show:  { opacity: 1, y: 0, transition: { duration: 0.4 } },
};

export function HeroSection({
  prediction,
  effectiveFabric,
  onFabricChange,
  isUpdating,
}: HeroSectionProps) {
  const [relTime, setRelTime] = useState("");

  useEffect(() => {
    const update = () => setRelTime(relativeTime(prediction?.last_updated));
    update();
    const id = setInterval(update, 30_000);
    return () => clearInterval(id);
  }, [prediction?.last_updated]);

  const ringSize = typeof window !== "undefined" && window.innerWidth < 640 ? 180 : 240;

  return (
    <section className="min-h-screen flex flex-col items-center justify-center gap-8 px-4 pt-16 pb-32">
      <motion.div
        className="flex flex-col items-center gap-8"
        variants={container}
        initial="hidden"
        animate="show"
      >
        {/* State badge */}
        <motion.div variants={item}>
          <StatusBadge state={prediction?.current_state} size="lg" />
        </motion.div>

        {/* Wetness ring */}
        <motion.div variants={item}>
          <WetnessRing
            wetness={prediction?.current_wetness}
            size={240}
          />
        </motion.div>

        {/* Fabric selector */}
        <motion.div variants={item} className="flex gap-2 p-1 rounded-full bg-white/5 border border-white/10">
          {(["handkerchief", "tshirt"] as FabricType[]).map((f) => {
            const isActive = effectiveFabric === f;
            return (
              <button
                key={f}
                onClick={() => onFabricChange(f)}
                disabled={isUpdating}
                className="relative px-5 py-2 rounded-full text-sm font-medium transition-colors disabled:opacity-50"
              >
                {isActive && (
                  <motion.div
                    layoutId="fabric-sel"
                    className="absolute inset-0 rounded-full bg-white/15 border border-white/20"
                    transition={{ type: "spring", stiffness: 400, damping: 30 }}
                  />
                )}
                <span className={cn("relative z-10 capitalize", isActive ? "text-white" : "text-slate-400")}>
                  {f === "handkerchief" ? "Handkerchief" : "T-Shirt"}
                </span>
              </button>
            );
          })}
        </motion.div>

        {/* Last updated */}
        <motion.p variants={item} className="text-xs text-muted-foreground">
          {prediction?.readings_count
            ? `${prediction.readings_count} readings · Updated ${relTime}`
            : "Waiting for data…"}
        </motion.p>
      </motion.div>
    </section>
  );
}
