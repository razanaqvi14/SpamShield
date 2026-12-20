"use client";

import { useState } from "react";
import { ApiError, submitFeedback } from "@/lib/api";
import type { LabelLiteral } from "@/lib/types";
import { Button } from "@/components/ui/Button";

interface FeedbackBarProps {
  predictionId: string | null;
  logged: boolean;
  predictedLabel: LabelLiteral;
  onSubmitted?: () => void;
}

type FeedbackState =
  | { phase: "ready" }
  | { phase: "sending"; label: LabelLiteral }
  | { phase: "done"; label: LabelLiteral; alreadyRecorded: boolean }
  | { phase: "error"; message: string };

const LABEL_TEXT: Record<LabelLiteral, string> = { spam: "spam", ham: "legitimate" };

/** "Was this prediction correct?" Sends the user's answer, linked by prediction ID. */
export function FeedbackBar({ predictionId, logged, predictedLabel, onSubmitted }: FeedbackBarProps) {
  const [state, setState] = useState<FeedbackState>({ phase: "ready" });
  const other: LabelLiteral = predictedLabel === "spam" ? "ham" : "spam";

  if (!logged || !predictionId) {
    return (
      <div className="border-t border-rule pt-4 text-[13px] leading-relaxed text-ink-3">
        Feedback isn&apos;t available for this result: the database couldn&apos;t be reached
        when it was made. The prediction itself is unaffected.
      </div>
    );
  }

  const send = async (label: LabelLiteral) => {
    setState({ phase: "sending", label });
    try {
      await submitFeedback(predictionId, label);
      setState({ phase: "done", label, alreadyRecorded: false });
      onSubmitted?.();
    } catch (err) {
      if (err instanceof ApiError && err.status === 409) {
        setState({ phase: "done", label, alreadyRecorded: true });
      } else if (err instanceof ApiError && err.status === 503) {
        setState({
          phase: "error",
          message: "Feedback couldn't be saved right now because the database is unavailable.",
        });
      } else if (err instanceof ApiError && err.status === 404) {
        setState({ phase: "error", message: "This prediction is no longer on record." });
      } else {
        setState({
          phase: "error",
          message: err instanceof Error ? err.message : "Feedback couldn't be sent.",
        });
      }
    }
  };

  if (state.phase === "done") {
    const agreed = state.label === predictedLabel;
    return (
      <div role="status" className="border-t border-rule pt-4 text-[13px] text-ink-2">
        {state.alreadyRecorded ? (
          "Feedback was already recorded for this prediction."
        ) : (
          <>
            <span className="font-medium text-ink">Thanks, recorded.</span>{" "}
            {agreed
              ? "You confirmed the prediction."
              : `You marked this message as ${LABEL_TEXT[state.label]}.`}{" "}
            <span className="text-ink-3">
              User feedback is stored as an unverified signal, separate from the evaluation results.
            </span>
          </>
        )}
      </div>
    );
  }

  const sending = state.phase === "sending";

  return (
    <div className="border-t border-rule pt-4">
      <div className="flex flex-wrap items-center justify-between gap-x-6 gap-y-3">
        <p id="feedback-question" className="text-[14px] text-ink">
          Was this prediction correct?
        </p>
        <div role="group" aria-labelledby="feedback-question" className="flex flex-wrap gap-2">
          <Button variant="secondary" size="sm" disabled={sending} onClick={() => send(predictedLabel)}>
            {sending && state.label === predictedLabel ? "Sending…" : "Yes"}
          </Button>
          <Button variant="secondary" size="sm" disabled={sending} onClick={() => send(other)}>
            {sending && state.label === other ? "Sending…" : `No, it's ${LABEL_TEXT[other]}`}
          </Button>
        </div>
      </div>
      {state.phase === "error" && (
        <p role="alert" className="mt-2 text-[13px] text-spam-ink">
          {state.message}{" "}
          <button
            type="button"
            className="underline underline-offset-2"
            onClick={() => setState({ phase: "ready" })}
          >
            Try again
          </button>
        </p>
      )}
    </div>
  );
}
