"use client";
import { AnimatePresence, motion } from "framer-motion";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { cn } from "@/lib/utils";
import type { LucideIcon } from "lucide-react";

interface PredictionCardProps {
  label: string;
  value: string;
  subLabel?: string;
  icon: LucideIcon;
  accentColor?: "blue" | "amber" | "teal" | "slate";
  isLoading?: boolean;
  children?: React.ReactNode;
}

const accentMap = {
  blue:  { icon: "text-blue-400",  border: "border-blue-500/20",  glow: "shadow-blue-500/10"  },
  teal:  { icon: "text-teal-400",  border: "border-teal-500/20",  glow: "shadow-teal-500/10"  },
  amber: { icon: "text-amber-400", border: "border-amber-500/20", glow: "shadow-amber-500/10" },
  slate: { icon: "text-slate-400", border: "border-slate-500/20", glow: "shadow-slate-500/10" },
};

export function PredictionCard({
  label,
  value,
  subLabel,
  icon: Icon,
  accentColor = "slate",
  isLoading,
  children,
}: PredictionCardProps) {
  const accent = accentMap[accentColor];

  if (isLoading) {
    return (
      <Card className="border border-white/8 bg-white/3">
        <CardHeader className="pb-2">
          <Skeleton className="h-4 w-24" />
        </CardHeader>
        <CardContent>
          <Skeleton className="h-10 w-28 mb-2" />
          <Skeleton className="h-3 w-16" />
        </CardContent>
      </Card>
    );
  }

  return (
    <motion.div
      whileHover={{ y: -2, boxShadow: "0 12px 40px rgba(0,0,0,0.4)" }}
      transition={{ type: "spring", stiffness: 400, damping: 25 }}
    >
      <Card className={cn("border bg-white/3 backdrop-blur-sm shadow-lg", accent.border, accent.glow)}>
        <CardHeader className="pb-2 flex flex-row items-center gap-2">
          <Icon className={cn("w-4 h-4 flex-shrink-0", accent.icon)} />
          <CardTitle className="text-sm font-medium text-muted-foreground">{label}</CardTitle>
        </CardHeader>
        <CardContent className="pt-0">
          <AnimatePresence mode="wait">
            <motion.p
              key={value}
              initial={{ opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -8 }}
              transition={{ duration: 0.2 }}
              className="text-3xl font-bold tracking-tight text-foreground"
            >
              {value}
            </motion.p>
          </AnimatePresence>
          {subLabel && (
            <p className="text-xs text-muted-foreground mt-1">{subLabel}</p>
          )}
          {children}
        </CardContent>
      </Card>
    </motion.div>
  );
}
