"use client";

import { useEffect, useState } from "react";
import { PredictionResult } from "@/components/results/PredictionResult";
import { Button } from "@/components/ui/Button";
import { describeError, type DetectorState } from "@/lib/hooks/useDetector";

interface ResultPanelProps {
  state: DetectorState;
  currentText: string;
  onRetry: () => void;
  onFeedbackSubmitted?: () => void;
}

/** Right-hand column of the detector: one of idle, loading, error or a result. */
export function ResultPanel({ state, currentText, onRetry, onFeedbackSubmitted }: ResultPanelProps) {
  return (
    <div aria-live="polite" aria-atomic="false" className="min-h-[22rem]">
      {state.phase === "idle" && <IdleState />}
      {state.phase === "loading" && <LoadingState slow={state.slow} startedAt={state.startedAt} />}
      {state.phase === "error" && <ErrorState error={state.error} onRetry={onRetry} />}
      {state.phase === "success" && (
        <PredictionResult
          prediction={state.prediction}
          roundTripMs={state.roundTripMs}
          stale={currentText !== state.analysedText}
          onFeedbackSubmitted={onFeedbackSubmitted}
        />
      )}
    </div>
  );
}

function IdleState() {
  return (
    <div className="flex h-full min-h-[22rem] flex-col justify-between border border-dashed border-rule-strong p-6">
      <div>
        <p className="eyebrow">Result</p>
        <p className="mt-3 max-w-sm font-serif text-[1.5rem] leading-snug text-ink-2">
          Nothing analysed yet. The verdict, score and evidence will appear here.
        </p>
      </div>
      <ol className="space-y-2 text-[13px] text-ink-3">
        <li>
          <span className="font-mono text-ink-2">1</span> A verdict: spam or not spam
        </li>
        <li>
          <span className="font-mono text-ink-2">2</span> Where the score sits against the 0.42 threshold
        </li>
        <li>
          <span className="font-mono text-ink-2">3</span> The words that pushed it either way
        </li>
      </ol>
    </div>
  );
}

function LoadingState({ slow, startedAt }: { slow: boolean; startedAt: number }) {
  const [elapsed, setElapsed] = useState(0);

  useEffect(() => {
    if (!slow) return;
    const id = setInterval(() => setElapsed(Math.round((Date.now() - startedAt) / 1000)), 1000);
    return () => clearInterval(id);
  }, [slow, startedAt]);

  return (
    <div role="status" className="space-y-5 border border-rule p-6">
      <p className="eyebrow">Result</p>
      <p className="font-serif text-[1.5rem] text-ink">Analysing…</p>
      <div className="h-px w-full overflow-hidden bg-rule" aria-hidden="true">
        <div className="h-px w-1/3 animate-[slide_1.1s_ease-in-out_infinite] bg-ink motion-reduce:w-full motion-reduce:animate-none" />
      </div>
      {slow && (
        <div className="border-l-2 border-thresh pl-4 text-[13px] leading-relaxed text-ink-2">
          <p className="font-medium text-ink">The API is starting up{elapsed > 0 ? ` (${elapsed}s)` : ""}.</p>
          <p>
            It runs on free hosting that sleeps when idle, so the first request can take up to a
            minute. Later requests take milliseconds.
          </p>
        </div>
      )}
    </div>
  );
}

function ErrorState({ error, onRetry }: { error: Parameters<typeof describeError>[0]; onRetry: () => void }) {
  const { title, body, retryable } = describeError(error);
  return (
    <div role="alert" className="space-y-4 border border-spam/40 bg-spam-wash/60 p-6">
      <p className="eyebrow text-spam-ink">Couldn&apos;t analyse</p>
      <p className="font-serif text-[1.5rem] leading-snug text-ink">{title}</p>
      <p className="text-[14px] leading-relaxed text-ink-2">{body}</p>
      {retryable && (
        <Button variant="secondary" size="sm" onClick={onRetry}>
          Try again
        </Button>
      )}
    </div>
  );
}
