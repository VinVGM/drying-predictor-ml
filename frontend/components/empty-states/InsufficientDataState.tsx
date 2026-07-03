"use client";
import { Progress } from "@/components/ui/progress";
import { MIN_READINGS_FOR_PREDICTION } from "@/lib/constants";

interface InsufficientDataStateProps {
  readingsCount: number;
}

export function InsufficientDataState({ readingsCount }: InsufficientDataStateProps) {
  const pct = Math.min(100, Math.round((readingsCount / MIN_READINGS_FOR_PREDICTION) * 100));
  return (
    <div className="flex flex-col items-center gap-4 py-8 text-center">
      <div className="w-full max-w-xs space-y-2">
        <div className="flex justify-between text-sm">
          <span className="text-muted-foreground">Collecting readings…</span>
          <span className="text-foreground font-medium">
            {readingsCount} / {MIN_READINGS_FOR_PREDICTION}
          </span>
        </div>
        <Progress value={pct} className="h-2" />
      </div>
      <p className="text-xs text-muted-foreground max-w-xs">
        Prediction will appear after {MIN_READINGS_FOR_PREDICTION} readings (~{MIN_READINGS_FOR_PREDICTION} minutes).
      </p>
    </div>
  );
}
