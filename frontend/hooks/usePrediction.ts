"use client";
import useSWR from "swr";
import { fetcher } from "@/lib/api";
import { POLL_INTERVAL } from "@/lib/constants";
import type { PredictionResponse } from "@/types/api";

export function usePrediction() {
  const { data, error, isLoading } = useSWR<PredictionResponse>(
    "/prediction",
    fetcher,
    { refreshInterval: POLL_INTERVAL, revalidateOnFocus: true }
  );
  return { prediction: data, error, isLoading };
}
