"use client";
import { useState } from "react";
import { useSWRConfig } from "swr";
import { BASE_URL } from "@/lib/constants";
import type { FabricType } from "@/types/api";

export function useFabricMutation() {
  const { mutate } = useSWRConfig();
  const [optimisticFabric, setOptimisticFabric] = useState<FabricType | null>(null);
  const [isUpdating, setIsUpdating] = useState(false);

  const setFabric = async (fabric: FabricType) => {
    setOptimisticFabric(fabric);
    setIsUpdating(true);
    try {
      await fetch(`${BASE_URL}/session/fabric`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ fabric_type: fabric }),
      });
      mutate("/prediction");
      mutate("/session/current");
    } catch {
      setOptimisticFabric(null);
    } finally {
      setIsUpdating(false);
    }
  };

  return { setFabric, optimisticFabric, isUpdating };
}
