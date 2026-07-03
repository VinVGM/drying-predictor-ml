"use client";
import { useStatus } from "@/hooks/useStatus";
import { usePrediction } from "@/hooks/usePrediction";
import { useSession } from "@/hooks/useSession";
import { useFabricMutation } from "@/hooks/useFabricMutation";
import { NavBar } from "@/components/layout/NavBar";
import { HeroSection } from "@/components/sections/HeroSection";
import { PredictionSection } from "@/components/sections/PredictionSection";
import { SensorChartSection } from "@/components/sections/SensorChartSection";
import { SessionInfoSection } from "@/components/sections/SessionInfoSection";
import { DiagnosticsSection } from "@/components/sections/DiagnosticsSection";
import type { FabricType } from "@/types/api";

export default function DashboardPage() {
  const { status, error: statusError, isLoading: statusLoading } = useStatus();
  const { prediction, isLoading: predLoading } = usePrediction();
  const { session, isLoading: sessionLoading } = useSession();
  const { setFabric, optimisticFabric, isUpdating } = useFabricMutation();

  const effectiveFabric: FabricType =
    optimisticFabric ?? session?.fabric_type ?? "handkerchief";

  return (
    <main className="min-h-screen pb-28">
      <section id="hero">
        <HeroSection
          status={status}
          prediction={prediction}
          session={session}
          effectiveFabric={effectiveFabric}
          onFabricChange={setFabric}
          isUpdating={isUpdating}
        />
      </section>

      <section id="prediction">
        <PredictionSection prediction={prediction} isLoading={predLoading} />
      </section>

      <section id="charts">
        <SensorChartSection session={session} isLoading={sessionLoading} />
      </section>

      <section id="session">
        <SessionInfoSection session={session} isLoading={sessionLoading} />
      </section>

      <section id="diagnostics">
        <DiagnosticsSection
          status={status}
          error={statusError}
          isLoading={statusLoading}
        />
      </section>

      <NavBar />
    </main>
  );
}
