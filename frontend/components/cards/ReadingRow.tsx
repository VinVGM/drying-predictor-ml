"use client";
import { motion } from "framer-motion";
import { TableCell, TableRow } from "@/components/ui/table";
import { StatusBadge } from "@/components/cards/StatusBadge";
import { wetnessToColor } from "@/lib/utils";
import type { SensorReading } from "@/types/api";

interface ReadingRowProps {
  reading: SensorReading;
  isLatest?: boolean;
  index: number;
}

export function ReadingRow({ reading, isLatest, index }: ReadingRowProps) {
  const color = wetnessToColor(reading.wetness);
  return (
    <motion.tr
      initial={{ opacity: 0, x: -8 }}
      animate={{ opacity: 1, x: 0 }}
      transition={{ delay: index * 0.04, duration: 0.3 }}
      className={
        isLatest
          ? "border-l-2 bg-white/5 [border-left-color:var(--accent-blue)]"
          : ""
      }
    >
      <TableCell className="font-mono text-sm">{reading.elapsed_min}</TableCell>
      <TableCell>
        <div className="flex items-center gap-2">
          <span
            className="w-2 h-2 rounded-full flex-shrink-0"
            style={{ backgroundColor: color }}
          />
          <span className="font-mono text-sm">{reading.wetness}</span>
        </div>
      </TableCell>
      <TableCell className="text-sm">{reading.temperature.toFixed(1)}</TableCell>
      <TableCell className="text-sm">{reading.humidity.toFixed(1)}</TableCell>
      <TableCell>
        <StatusBadge state={reading.state} size="sm" />
      </TableCell>
    </motion.tr>
  );
}
