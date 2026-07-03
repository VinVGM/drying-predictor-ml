"use client";
import { WifiOff } from "lucide-react";

export function MqttDisconnectedState() {
  return (
    <div className="flex items-start gap-3 rounded-lg border border-amber-500/20 bg-amber-500/5 px-4 py-3">
      <WifiOff className="w-4 h-4 text-amber-400 flex-shrink-0 mt-0.5" />
      <div>
        <p className="text-sm font-medium text-amber-300">Live feed disconnected</p>
        <p className="text-xs text-muted-foreground mt-0.5">
          Showing last cached prediction. Data will not update until MQTT reconnects.
        </p>
      </div>
    </div>
  );
}
