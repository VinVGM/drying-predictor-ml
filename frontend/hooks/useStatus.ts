"use client";
import useSWR from "swr";
import { fetcher } from "@/lib/api";
import { POLL_INTERVAL } from "@/lib/constants";
import type { StatusResponse } from "@/types/api";

export function useStatus() {
  const { data, error, isLoading } = useSWR<StatusResponse>(
    "/status",
    fetcher,
    { refreshInterval: POLL_INTERVAL, revalidateOnFocus: true }
  );
  return { status: data, error, isLoading };
}
