import { MessageDetector } from "@/components/detector/MessageDetector";
import { SiteFooter } from "@/components/layout/SiteFooter";
import { SiteHeader } from "@/components/layout/SiteHeader";
import { Hero } from "@/components/sections/Hero";
import { HowItWorks } from "@/components/sections/HowItWorks";
import { LiveTelemetry } from "@/components/sections/LiveTelemetry";
import { DataAndMethodology, Limitations } from "@/components/sections/MethodologyAndLimitations";
import { ModelPerformance } from "@/components/sections/ModelPerformance";
import { MODEL } from "@/lib/staticMetrics";

/**
 * Page composition. Static sections render at build time from the bundled evaluation
 * snapshot; only the detector, header status and usage panel run client-side.
 */
export function SpamShieldApp() {
  return (
    <div id="top">
      <SiteHeader modelVersion={MODEL.model_version} />
      <main id="main" tabIndex={-1} className="focus:outline-none">
        <Hero />
        <MessageDetector />
        <HowItWorks />
        <ModelPerformance />
        <DataAndMethodology />
        <Limitations />
        <LiveTelemetry />
      </main>
      <SiteFooter />
    </div>
  );
}
