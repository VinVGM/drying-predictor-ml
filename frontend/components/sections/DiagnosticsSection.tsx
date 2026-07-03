"use client";
import { motion } from "framer-motion";
import { Cpu, Wifi, Server, Database } from "lucide-react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { ConnectionDot } from "@/components/cards/ConnectionDot";
import { MqttDisconnectedState } from "@/components/empty-states/MqttDisconnectedState";
import { relativeTime } from "@/lib/utils";
import type { StatusResponse } from "@/types/api";

interface DiagnosticsSectionProps {
  status: StatusResponse | undefined;
  error: Error | undefined;
  isLoading: boolean;
}

const container = {
  hidden: {},
  show: { transition: { staggerChildren: 0.08 } },
};
const item = {
  hidden: { opacity: 0, y: 16 },
  show:  { opacity: 1, y: 0, transition: { duration: 0.35 } },
};

export function DiagnosticsSection({ status, error, isLoading }: DiagnosticsSectionProps) {
  const apiOnline = !error && !!status;

  const cards = [
    {
      icon: Wifi,
      title: "MQTT / AWS IoT",
      value: status?.mqtt_connected ? "Connected" : "Disconnected",
      connected: status?.mqtt_connected,
      extra: !status?.mqtt_connected ? <MqttDisconnectedState /> : null,
    },
    {
      icon: Cpu,
      title: "ML Models",
      value: status?.model_loaded ? "Loaded" : "Not loaded",
      connected: status?.model_loaded,
      extra: null,
    },
    {
      icon: Database,
      title: "Session",
      value: status?.session_id
        ? `ID: ${status.session_id.slice(-8)}`
        : "No active session",
      connected: !!status?.session_id,
      extra: status?.readings_count
        ? <p className="text-xs text-muted-foreground mt-1">{status.readings_count} readings · {relativeTime(status.last_updated)}</p>
        : null,
    },
    {
      icon: Server,
      title: "API Server",
      value: apiOnline ? "Online" : "Unreachable",
      connected: apiOnline,
      extra: null,
    },
  ];

  return (
    <section className="px-4 py-20 pb-32 max-w-5xl mx-auto w-full">
      <motion.div
        initial={{ opacity: 0, y: 12 }}
        whileInView={{ opacity: 1, y: 0 }}
        viewport={{ once: true }}
        transition={{ duration: 0.4 }}
        className="mb-8"
      >
        <h2 className="text-2xl font-bold tracking-tight">Diagnostics</h2>
        <p className="text-sm text-muted-foreground mt-1">System health and connection status</p>
      </motion.div>

      <motion.div
        className="grid grid-cols-1 sm:grid-cols-2 gap-4"
        variants={container}
        initial="hidden"
        whileInView="show"
        viewport={{ once: true }}
      >
        {cards.map(({ icon: Icon, title, value, connected, extra }) => (
          <motion.div key={title} variants={item}>
            <motion.div
              whileHover={{ y: -2 }}
              transition={{ type: "spring", stiffness: 400, damping: 25 }}
            >
              <Card className="border border-white/8 bg-white/3">
                <CardHeader className="pb-2 flex flex-row items-center gap-2">
                  <Icon className="w-4 h-4 text-muted-foreground flex-shrink-0" />
                  <CardTitle className="text-sm font-medium text-muted-foreground flex-1">
                    {title}
                  </CardTitle>
                  <ConnectionDot connected={isLoading ? undefined : connected} />
                </CardHeader>
                <CardContent className="pt-0">
                  {isLoading ? (
                    <Skeleton className="h-5 w-24" />
                  ) : (
                    <>
                      <p className={`text-sm font-medium ${connected ? "text-foreground" : "text-muted-foreground"}`}>
                        {value}
                      </p>
                      {extra && <div className="mt-2">{extra}</div>}
                    </>
                  )}
                </CardContent>
              </Card>
            </motion.div>
          </motion.div>
        ))}
      </motion.div>
    </section>
  );
}
