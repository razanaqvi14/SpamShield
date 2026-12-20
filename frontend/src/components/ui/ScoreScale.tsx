import { clamp, cn, formatProbability } from "@/lib/utils";

interface ScoreScaleProps {
  /** Calibrated P(spam) in [0, 1]. */
  score: number;
  threshold: number;
  isSpam: boolean;
  className?: string;
}

const TICKS = Array.from({ length: 11 }, (_, i) => i / 10);

/**
 * SpamShield's signature element: a 0–1 ruler showing where a message's calibrated spam
 * score lands relative to the decision threshold. Score label sits above the track and the
 * threshold label below, so the two never collide even when the values are close.
 */
export function ScoreScale({ score, threshold, isSpam, className }: ScoreScaleProps) {
  const s = clamp(score) * 100;
  const t = clamp(threshold) * 100;
  // Keep edge labels inside the box.
  const labelAlign = s > 88 ? "-translate-x-full" : s < 12 ? "translate-x-0" : "-translate-x-1/2";

  return (
    <figure
      className={cn("select-none", className)}
      role="img"
      aria-label={`Spam score ${formatProbability(score)} on a scale from 0 to 1. Messages at or above the threshold of ${threshold} are classified as spam.`}
    >
      <div className="relative h-7">
        <div
          className={cn(
            "absolute bottom-1 font-mono text-[12px] font-medium whitespace-nowrap tnum",
            labelAlign,
            isSpam ? "text-spam-ink" : "text-ham-ink",
          )}
          style={{ left: `${s}%` }}
        >
          {formatProbability(score)}
        </div>
      </div>

      <div className="relative h-9">
        {/* Decision regions */}
        <div className="absolute inset-y-2 left-0 bg-ham-wash" style={{ width: `${t}%` }} />
        <div className="absolute inset-y-2 right-0 bg-spam-wash" style={{ width: `${100 - t}%` }} />
        <div className="absolute inset-x-0 inset-y-2 border-y border-rule-strong" />

        {/* Ticks */}
        {TICKS.map((tick) => (
          <div
            key={tick}
            className={cn(
              "absolute bottom-2 w-px bg-rule-strong",
              tick === 0 || tick === 1 || tick === 0.5 ? "h-3" : "h-1.5",
            )}
            style={{ left: `${tick * 100}%` }}
            aria-hidden="true"
          />
        ))}

        {/* Threshold */}
        <div className="absolute inset-y-0 w-0.5 -translate-x-1/2 bg-thresh" style={{ left: `${t}%` }} />

        {/* Score marker */}
        <div
          className="absolute inset-y-0 -translate-x-1/2 transition-[left] duration-300 ease-out motion-reduce:transition-none"
          style={{ left: `${s}%` }}
        >
          <div className={cn("mx-auto h-full w-[3px]", isSpam ? "bg-spam" : "bg-ham")} />
        </div>
      </div>

      <div className="relative mt-1 h-5 font-mono text-[11px] text-ink-3 tnum">
        <span className="absolute left-0">0</span>
        <span className="absolute right-0">1</span>
        <span
          className="absolute top-0 -translate-x-1/2 bg-paper px-1 text-thresh"
          style={{ left: `${t}%` }}
        >
          threshold {threshold}
        </span>
      </div>
    </figure>
  );
}
