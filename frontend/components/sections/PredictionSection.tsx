"use client";
import { motion } from "framer-motion";
import { Clock, Timer, Hourglass } from "lucide-react";
import { PredictionCard } from "@/components/cards/PredictionCard";
import { MethodBadge } from "@/components/cards/MethodBadge";
import { NoSessionState } from "@/components/empty-states/NoSessionState";
import { InsufficientDataState } from "@/components/empty-states/InsufficientDataState";
import { Progress } from "@/components/ui/progress";
import { formatMinutes, timeProgress } from "@/lib/utils";
import { WINDOW_MIN } from "@/lib/constants";
import type { PredictionResponse } from "@/types/api";

interface PredictionSectionProps {
  prediction: PredictionResponse | undefined;
  isLoading: boolean;
}

const container = {
  hidden: {},
  show: { transition: { staggerChildren: 0.1 } },
};
const item = {
  hidden: { opacity: 0, y: 24 },
  show:  { opacity: 1, y: 0, transition: { duration: 0.4 } },
};

export function PredictionSection({ prediction, isLoading }: PredictionSectionProps) {
  const detail = prediction?.prediction;
  const noSession = !prediction?.session_id;
  const insufficientData = detail?.method === "insufficient_data";
  const remainingMin = detail?.remaining_min;
  const totalMin = detail?.total_min;
  const elapsedMin = prediction?.elapsed_min;
  const fabric = prediction?.fabric_type ?? "handkerchief";

  const elapsed = formatMinutes(elapsedMin);
  const remaining = formatMinutes(remainingMin);
  const total = totalMin ? formatMinutes(totalMin) : null;
  const std = detail?.std_min ? formatMinutes(detail.std_min) : null;

  const progress = timeProgress(elapsedMin, remainingMin, totalMin, fabric);
  const isNearDry = remainingMin != null && remainingMin < 10;

  return (
    <section className="px-4 py-20 max-w-5xl mx-auto w-full">
      <motion.div
        initial={{ opacity: 0, y: 12 }}
        whileInView={{ opacity: 1, y: 0 }}
        viewport={{ once: true }}
        transition={{ duration: 0.4 }}
        className="mb-8"
      >
        <h2 className="text-2xl font-bold tracking-tight">Predictions</h2>
        <p className="text-sm text-muted-foreground mt-1">ML-powered drying time estimates</p>
      </motion.div>

      {noSession && !isLoading ? (
        <NoSessionState />
      ) : insufficientData ? (
        <InsufficientDataState readingsCount={prediction?.readings_count ?? 0} />
      ) : (
        <motion.div
          className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 gap-4"
          variants={container}
          initial="hidden"
          whileInView="show"
          viewport={{ once: true }}
        >
          <motion.div variants={item}>
            <PredictionCard
              label="Time Remaining"
              value={remaining}
              subLabel={isNearDry ? "Almost dry!" : "Until dry"}
              icon={Timer}
              accentColor={isNearDry ? "amber" : "blue"}
              isLoading={isLoading}
            />
          </motion.div>

          <motion.div variants={item}>
            <PredictionCard
              label="Total Drying Time"
              value={total ?? "—"}
              subLabel={
                totalMin
                  ? (std ? `±${std} confidence` : "ML estimate")
                  : `Available after ${WINDOW_MIN} min`
              }
              icon={Clock}
              accentColor={totalMin ? "teal" : "slate"}
              isLoading={isLoading}
            >
              {detail?.std_min != null && totalMin != null && (
                <div className="mt-2">
                  <div className="h-1 rounded-full bg-white/5 relative overflow-hidden">
                    <div
                      className="absolute inset-y-0 bg-teal-500/40 rounded-full"
                      style={{
                        left: `${Math.max(0, 50 - (detail.std_min / totalMin) * 50)}%`,
                        right: `${Math.max(0, 50 - (detail.std_min / totalMin) * 50)}%`,
                      }}
                    />
                    <div className="absolute inset-y-0 left-1/2 w-0.5 bg-teal-400" />
                  </div>
                </div>
              )}
            </PredictionCard>
          </motion.div>

          <motion.div variants={item}>
            <PredictionCard
              label="Elapsed"
              value={elapsed}
              subLabel={`${progress}% through session`}
              icon={Hourglass}
              accentColor="teal"
              isLoading={isLoading}
            >
              <div className="mt-3">
                <Progress value={progress} className="h-1.5" />
              </div>
            </PredictionCard>
          </motion.div>
        </motion.div>
      )}

      {detail?.method && (
        <motion.div
          className="flex justify-center mt-6"
          initial={{ opacity: 0 }}
          whileInView={{ opacity: 1 }}
          viewport={{ once: true }}
          transition={{ delay: 0.3 }}
        >
          <MethodBadge method={detail.method} />
        </motion.div>
      )}
    </section>
  );
}
