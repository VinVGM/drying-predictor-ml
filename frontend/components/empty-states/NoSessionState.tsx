"use client";
import { motion } from "framer-motion";
import { Wifi } from "lucide-react";

export function NoSessionState() {
  return (
    <motion.div
      className="flex flex-col items-center justify-center gap-4 py-16 text-center"
      animate={{ scale: [1, 1.02, 1] }}
      transition={{ duration: 3, repeat: Infinity, ease: "easeInOut" }}
    >
      <div className="w-16 h-16 rounded-full bg-slate-500/10 flex items-center justify-center">
        <Wifi className="w-8 h-8 text-slate-500" />
      </div>
      <div>
        <p className="text-base font-semibold text-foreground">Waiting for session</p>
        <p className="text-sm text-muted-foreground mt-1 max-w-xs">
          Place your cloth and power on the ESP32 to begin a session.
        </p>
      </div>
    </motion.div>
  );
}
