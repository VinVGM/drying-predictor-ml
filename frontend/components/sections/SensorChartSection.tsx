"use client";
import { motion } from "framer-motion";
import { WetnessChart } from "@/components/charts/WetnessChart";
import { EnvironmentChart } from "@/components/charts/EnvironmentChart";
import { NoSessionState } from "@/components/empty-states/NoSessionState";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import type { SessionResponse } from "@/types/api";

interface SensorChartSectionProps {
  session: SessionResponse | undefined;
  isLoading: boolean;
}

export function SensorChartSection({ session, isLoading }: SensorChartSectionProps) {
  const readings = session?.latest_readings ?? [];

  return (
    <section className="px-4 py-20 max-w-5xl mx-auto w-full">
      <motion.div
        initial={{ opacity: 0, y: 12 }}
        whileInView={{ opacity: 1, y: 0 }}
        viewport={{ once: true }}
        transition={{ duration: 0.4 }}
        className="mb-8"
      >
        <h2 className="text-2xl font-bold tracking-tight">Sensor Data</h2>
        <p className="text-sm text-muted-foreground mt-1">
          Live readings from the ESP32 sensor
        </p>
      </motion.div>

      <div className="space-y-4">
        {/* Wetness chart */}
        <motion.div
          initial={{ opacity: 0, y: 16 }}
          whileInView={{ opacity: 1, y: 0 }}
          viewport={{ once: true }}
          transition={{ duration: 0.4 }}
        >
          <Card className="border border-white/8 bg-white/3">
            <CardHeader className="pb-2">
              <CardTitle className="text-sm font-medium text-muted-foreground">
                Wetness (ADC)
                <span className="ml-2 text-xs font-normal">Higher = Drier</span>
              </CardTitle>
            </CardHeader>
            <CardContent>
              {isLoading ? (
                <Skeleton className="w-full h-64 rounded-lg" />
              ) : readings.length === 0 ? (
                <>
                  <NoSessionState />
                  {/* S-curve illustration */}
                  <svg viewBox="0 0 200 80" className="w-full h-16 opacity-10 mt-2">
                    <defs>
                      <linearGradient id="sCurveGrad" x1="0" y1="0" x2="1" y2="0">
                        <stop offset="0%" stopColor="#3b82f6" />
                        <stop offset="50%" stopColor="#14b8a6" />
                        <stop offset="100%" stopColor="#f59e0b" />
                      </linearGradient>
                    </defs>
                    <path
                      d="M10,70 C50,70 60,65 80,60 C100,55 110,20 130,10 C150,4 160,4 190,4"
                      fill="none"
                      stroke="url(#sCurveGrad)"
                      strokeWidth="3"
                      strokeLinecap="round"
                    />
                  </svg>
                </>
              ) : (
                <WetnessChart readings={readings} />
              )}
            </CardContent>
          </Card>
        </motion.div>

        {/* Environment chart */}
        {readings.length > 0 && (
          <motion.div
            initial={{ opacity: 0, y: 16 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true }}
            transition={{ duration: 0.4, delay: 0.1 }}
          >
            <Card className="border border-white/8 bg-white/3">
              <CardHeader className="pb-2">
                <CardTitle className="text-sm font-medium text-muted-foreground">
                  Temperature & Humidity
                </CardTitle>
              </CardHeader>
              <CardContent>
                <EnvironmentChart readings={readings} />
              </CardContent>
            </Card>
          </motion.div>
        )}

        {readings.length > 0 && (
          <p className="text-xs text-muted-foreground text-center">
            Showing last {readings.length} readings · Full history requires session persistence
          </p>
        )}
      </div>
    </section>
  );
}
