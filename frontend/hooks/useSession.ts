"use client";
import useSWR from "swr";
import { fetcher } from "@/lib/api";
import { POLL_INTERVAL } from "@/lib/constants";
import type { SessionResponse } from "@/types/api";

export function useSession() {
  const { data, error, isLoading } = useSWR<SessionResponse>(
    "/session/current",
    fetcher,
    { refreshInterval: POLL_INTERVAL, revalidateOnFocus: true }
  );
  return { session: data, error, isLoading };
}
