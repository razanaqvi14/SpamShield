"use client";

import { useApiStatus, type ApiStatus } from "@/components/providers/ApiStatusProvider";
import { cn } from "@/lib/utils";

const COPY: Record<ApiStatus, { label: string; title: string; dot: string }> = {
  checking: { label: "Connecting", title: "Checking the API…", dot: "bg-rule-strong" },
  waking: {
    label: "API starting",
    title: "The free-tier API sleeps when idle and takes up to a minute to start.",
    dot: "bg-thresh animate-pulse",
  },
  online: { label: "API online", title: "The model API is responding.", dot: "bg-ham" },
  degraded: {
    label: "API degraded",
    title: "The API responded but reported a problem loading the model.",
    dot: "bg-thresh",
  },
  offline: { label: "API offline", title: "The API could not be reached.", dot: "bg-spam" },
};

export function ApiStatusIndicator({ className }: { className?: string }) {
  const { status, recheck } = useApiStatus();
  const copy = COPY[status];
  const canRetry = status === "offline" || status === "degraded";

  return (
    <div className={cn("flex items-center gap-2 font-mono text-[11px] text-ink-2", className)}>
      <span className={cn("h-1.5 w-1.5 rounded-full", copy.dot)} aria-hidden="true" />
      <span role="status" aria-live="polite" title={copy.title}>
        {copy.label}
      </span>
      {canRetry && (
        <button
          type="button"
          onClick={recheck}
          className="underline decoration-rule-strong underline-offset-2 hover:text-ink"
        >
          retry
        </button>
      )}
    </div>
  );
}
