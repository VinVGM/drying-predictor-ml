"use client";
import { useState } from "react";
import { motion } from "framer-motion";
import { Copy, Check } from "lucide-react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import {
  Table,
  TableBody,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { Badge } from "@/components/ui/badge";
import { Skeleton } from "@/components/ui/skeleton";
import { ReadingRow } from "@/components/cards/ReadingRow";
import { NoSessionState } from "@/components/empty-states/NoSessionState";
import type { SessionResponse } from "@/types/api";

interface SessionInfoSectionProps {
  session: SessionResponse | undefined;
  isLoading: boolean;
}

export function SessionInfoSection({ session, isLoading }: SessionInfoSectionProps) {
  const [copied, setCopied] = useState(false);

  const copyId = () => {
    if (session?.session_id) {
      navigator.clipboard.writeText(session.session_id);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    }
  };

  return (
    <section className="px-4 py-20 max-w-5xl mx-auto w-full">
      <motion.div
        initial={{ opacity: 0, y: 12 }}
        whileInView={{ opacity: 1, y: 0 }}
        viewport={{ once: true }}
        transition={{ duration: 0.4 }}
        className="mb-8"
      >
        <h2 className="text-2xl font-bold tracking-tight">Session</h2>
        <p className="text-sm text-muted-foreground mt-1">Current session data and readings</p>
      </motion.div>

      {/* Metadata row */}
      <motion.div
        initial={{ opacity: 0, y: 12 }}
        whileInView={{ opacity: 1, y: 0 }}
        viewport={{ once: true }}
        transition={{ duration: 0.4 }}
        className="flex flex-wrap items-center gap-3 mb-6"
      >
        {session?.session_id ? (
          <>
            <div className="flex items-center gap-1.5 rounded-lg border border-white/8 bg-white/3 px-3 py-1.5">
              <span className="font-mono text-xs text-muted-foreground">ID:</span>
              <span className="font-mono text-xs text-foreground truncate max-w-[140px]">
                {session.session_id}
              </span>
              <button
                onClick={copyId}
                className="text-muted-foreground hover:text-foreground transition-colors"
                aria-label="Copy session ID"
              >
                {copied ? (
                  <Check className="w-3 h-3 text-green-400" />
                ) : (
                  <Copy className="w-3 h-3" />
                )}
              </button>
            </div>
            <Badge variant="outline" className="capitalize text-xs">
              {session.fabric_type === "tshirt" ? "T-Shirt" : "Handkerchief"}
            </Badge>
            <Badge variant="outline" className="text-xs">
              {session.readings_count} readings
            </Badge>
          </>
        ) : (
          isLoading ? (
            <div className="flex gap-2">
              <Skeleton className="h-8 w-40" />
              <Skeleton className="h-8 w-20" />
            </div>
          ) : null
        )}
      </motion.div>

      {/* Readings table */}
      <motion.div
        initial={{ opacity: 0, y: 16 }}
        whileInView={{ opacity: 1, y: 0 }}
        viewport={{ once: true }}
        transition={{ duration: 0.4, delay: 0.1 }}
      >
        <Card className="border border-white/8 bg-white/3">
          <CardHeader className="pb-2">
            <CardTitle className="text-sm font-medium text-muted-foreground">
              Latest Readings
            </CardTitle>
          </CardHeader>
          <CardContent className="overflow-x-auto p-0">
            {isLoading ? (
              <div className="p-6 space-y-3">
                {[...Array(4)].map((_, i) => (
                  <Skeleton key={i} className="h-8 w-full" />
                ))}
              </div>
            ) : !session?.session_id ? (
              <div className="p-6">
                <NoSessionState />
              </div>
            ) : session.latest_readings.length === 0 ? (
              <div className="p-6 text-center text-sm text-muted-foreground">
                No readings yet
              </div>
            ) : (
              <Table>
                <TableHeader>
                  <TableRow className="border-white/8">
                    <TableHead className="text-xs">Min</TableHead>
                    <TableHead className="text-xs">Wetness</TableHead>
                    <TableHead className="text-xs">Temp °C</TableHead>
                    <TableHead className="text-xs">Humidity %</TableHead>
                    <TableHead className="text-xs">State</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {session.latest_readings.map((reading, i) => (
                    <ReadingRow
                      key={`${reading.elapsed_min}-${i}`}
                      reading={reading}
                      isLatest={i === session.latest_readings.length - 1}
                      index={i}
                    />
                  ))}
                </TableBody>
              </Table>
            )}
          </CardContent>
        </Card>
      </motion.div>
    </section>
  );
}
