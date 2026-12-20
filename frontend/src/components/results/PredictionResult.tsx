import { FeedbackBar } from "@/components/results/FeedbackBar";
import { SignalList, TermContributions } from "@/components/results/Evidence";
import { ScoreScale } from "@/components/ui/ScoreScale";
import type { ConfidenceTier, PredictResponse } from "@/lib/types";
import { cn, formatDuration, formatInteger, formatProbability } from "@/lib/utils";

interface PredictionResultProps {
  prediction: PredictResponse;
  roundTripMs: number;
  /** True when the textarea no longer matches the text that produced this result. */
  stale: boolean;
  onFeedbackSubmitted?: () => void;
}

const MARGIN_COPY: Record<ConfidenceTier, string> = {
  high: "Clear decision",
  medium: "Moderate margin",
  low: "Close call",
};

const MARGIN_HELP: Record<ConfidenceTier, string> = {
  high: "The score is far from the threshold.",
  medium: "The score is some distance from the threshold.",
  low: "The score is near the threshold; small wording changes could flip it.",
};

export function PredictionResult({ prediction, roundTripMs, stale, onFeedbackSubmitted }: PredictionResultProps) {
  const spam = prediction.is_spam;
  const hasScore = prediction.probability_calibrated && prediction.spam_probability !== null;

  return (
    <article aria-labelledby="verdict-heading" className="animate-reveal space-y-7">
      <header className={cn("border-l-4 pl-5", spam ? "border-spam" : "border-ham")}>
        <p className="eyebrow">Verdict</p>
        <h3
          id="verdict-heading"
          className={cn(
            "mt-1 font-serif text-[3rem] leading-none font-semibold tracking-[-0.02em]",
            spam ? "text-spam" : "text-ham",
          )}
        >
          {spam ? "Spam" : "Not spam"}
        </h3>
        <p className="mt-3 text-[14px] text-ink-2">
          {spam
            ? "This reads like unsolicited marketing or a scam."
            : "This reads like an ordinary, legitimate message."}{" "}
          <span className="text-ink">{MARGIN_COPY[prediction.confidence_tier]}.</span>{" "}
          <span className="text-ink-3">{MARGIN_HELP[prediction.confidence_tier]}</span>
        </p>
        {stale && (
          <p className="mt-2 font-mono text-[11px] text-thresh">
            The message has been edited since this result. Analyse again to update it.
          </p>
        )}
      </header>

      {hasScore ? (
        <ScoreScale
          score={prediction.spam_probability as number}
          threshold={prediction.threshold}
          isSpam={spam}
        />
      ) : (
        <p className="text-[13px] text-ink-3">
          This model version doesn&apos;t produce calibrated probabilities, so no score is shown.
        </p>
      )}

      <dl className="grid grid-cols-2 border-t border-rule sm:grid-cols-4">
        {[
          {
            term: "Spam probability",
            value: hasScore ? formatProbability(prediction.spam_probability as number) : "n/a",
            hint: "calibrated",
          },
          {
            term: "Inference",
            value: formatDuration(prediction.processing_time_ms),
            hint: "on the server",
          },
          { term: "Round trip", value: formatDuration(roundTripMs), hint: "in your browser" },
          {
            term: "Length",
            value: `${formatInteger(prediction.message_length)} chars`,
            hint: prediction.truncated ? "first 5,000 analysed" : "analysed in full",
          },
        ].map((item, i) => (
          <div
            key={item.term}
            className={cn(
              "border-b border-rule py-3 pr-3",
              i % 2 === 1 && "pl-4 sm:pl-0",
              i > 0 && "sm:border-l sm:border-rule sm:pl-4",
            )}
          >
            <dt className="eyebrow">{item.term}</dt>
            <dd className="mt-1 font-mono text-[16px] text-ink tnum">{item.value}</dd>
            <dd className="text-[11px] text-ink-3">{item.hint}</dd>
          </div>
        ))}
      </dl>

      <section aria-labelledby="evidence-heading" className="grid gap-7 md:grid-cols-5">
        <div className="md:col-span-3">
          <h4 id="evidence-heading" className="text-[14px] font-medium text-ink">
            Words that moved the score
          </h4>
          <p className="mt-1 mb-4 text-[12px] leading-relaxed text-ink-3">
            Strongest word-level contributions. Character patterns also count but aren&apos;t
            listed. ‹phone›, ‹money› and ‹link› are placeholders the model uses for any number,
            amount or URL.
          </p>
          <TermContributions terms={prediction.top_terms} />
        </div>
        <div className="md:col-span-2">
          <h4 className="text-[14px] font-medium text-ink">Patterns in the text</h4>
          <p className="mt-1 mb-4 text-[12px] leading-relaxed text-ink-3">
            Shown for context. These checks don&apos;t decide the verdict on their own.
          </p>
          <SignalList signals={prediction.signals} />
        </div>
      </section>

      <FeedbackBar
        key={prediction.prediction_id ?? "unlogged"}
        predictionId={prediction.prediction_id}
        logged={prediction.logged}
        predictedLabel={prediction.label}
        onSubmitted={onFeedbackSubmitted}
      />

      <p className="font-mono text-[11px] text-ink-3">
        {prediction.model_name} · v{prediction.model_version}
        {prediction.prediction_id ? ` · id ${prediction.prediction_id.slice(0, 8)}` : ""}
      </p>
    </article>
  );
}
