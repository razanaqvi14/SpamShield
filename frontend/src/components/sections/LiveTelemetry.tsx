"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { ApiError, fetchStats } from "@/lib/api";
import { TELEMETRY_CHANGED_EVENT } from "@/lib/events";
import type { StatsResponse } from "@/lib/types";
import { formatDuration, formatInteger } from "@/lib/utils";

type State =
  | { phase: "waiting" }
  | { phase: "loading" }
  | { phase: "ready"; stats: StatsResponse }
  | { phase: "unavailable"; reason: string };

/**
 * Live usage counts from GET /api/stats, kept visibly separate from the evaluation results.
 * Only fetched once the panel scrolls into view, so casual visits don't wake the database.
 */
export function LiveTelemetry() {
  const ref = useRef<HTMLElement>(null);
  const [state, setState] = useState<State>({ phase: "waiting" });

  const load = useCallback(async () => {
    setState((s) => (s.phase === "ready" ? s : { phase: "loading" }));
    try {
      const stats = await fetchStats();
      setState({ phase: "ready", stats });
    } catch (err) {
      const reason =
        err instanceof ApiError && err.status === 503
          ? "Usage figures are unavailable because the database isn't connected right now."
          : "Usage figures couldn't be loaded from the API.";
      setState({ phase: "unavailable", reason });
    }
  }, []);

  useEffect(() => {
    const node = ref.current;
    if (!node) return;
    let started = false;
    const onChange = () => void load();
    const start = () => {
      if (started) return;
      started = true;
      void load();
      window.addEventListener(TELEMETRY_CHANGED_EVENT, onChange);
    };

    let cleanupObserver = () => {};
    if (typeof IntersectionObserver === "undefined") {
      const id = setTimeout(start, 0);
      cleanupObserver = () => clearTimeout(id);
    } else {
      const observer = new IntersectionObserver(
        (entries) => {
          if (entries.some((e) => e.isIntersecting)) {
            observer.disconnect();
            start();
          }
        },
        { rootMargin: "200px" },
      );
      observer.observe(node);
      cleanupObserver = () => observer.disconnect();
    }

    return () => {
      cleanupObserver();
      window.removeEventListener(TELEMETRY_CHANGED_EVENT, onChange);
    };
  }, [load]);

  return (
    <section ref={ref} aria-labelledby="usage-title" className="py-10">
      <div className="mx-auto max-w-6xl px-5 sm:px-8">
        <div className="grid gap-8 border-y border-rule py-8 md:grid-cols-12">
          <div className="md:col-span-4">
            <p className="eyebrow">Live usage</p>
            <h2 id="usage-title" className="mt-2 font-serif text-[1.5rem] leading-snug text-ink">
              How this site is being used
            </h2>
            <p className="mt-2 text-[13px] leading-relaxed text-ink-3">
              Counts of predictions and feedback made here. Visitors choose what to paste and
              feedback isn&apos;t verified, so these are <strong className="font-medium text-ink-2">not accuracy figures</strong>{" "}
              and are kept apart from the evaluation above.
            </p>
          </div>

          <div className="md:col-span-8" aria-live="polite" aria-busy={state.phase === "loading"}>
            {state.phase === "ready" ? (
              <UsageFigures stats={state.stats} onRefresh={load} />
            ) : state.phase === "unavailable" ? (
              <p className="text-[14px] text-ink-3">
                {state.reason}{" "}
                <button type="button" onClick={() => void load()} className="underline underline-offset-2 hover:text-ink">
                  Retry
                </button>
              </p>
            ) : (
              <p className="text-[14px] text-ink-3">Loading usage figures…</p>
            )}
          </div>
        </div>
      </div>
    </section>
  );
}

function UsageFigures({ stats, onRefresh }: { stats: StatsResponse; onRefresh: () => void }) {
  if (stats.total_predictions === 0) {
    return <p className="text-[14px] text-ink-3">No predictions recorded yet. Yours would be the first.</p>;
  }
  const fb = stats.feedback;
  const figures = [
    { label: "Predictions", value: formatInteger(stats.total_predictions) },
    { label: "Spam verdicts", value: formatInteger(stats.spam_predictions) },
    { label: "Feedback", value: formatInteger(fb.total_submitted) },
    {
      label: "Agreed",
      value: fb.user_agreement_rate === null ? "n/a" : `${formatInteger(fb.agreed_count)} of ${formatInteger(fb.total_submitted)}`,
    },
    { label: "Inference", value: formatDuration(stats.avg_processing_time_ms) },
  ];
  return (
    <div className="space-y-3">
      <dl className="grid grid-cols-2 gap-x-6 gap-y-5 sm:grid-cols-3 lg:grid-cols-5">
        {figures.map((f) => (
          <div key={f.label}>
            <dt className="eyebrow">{f.label}</dt>
            <dd className="mt-1 font-mono text-[18px] text-ink tnum">{f.value}</dd>
          </div>
        ))}
      </dl>
      <button type="button" onClick={onRefresh} className="text-[12px] text-ink-3 underline decoration-rule-strong underline-offset-2 hover:text-ink">
        Refresh
      </button>
    </div>
  );
}
