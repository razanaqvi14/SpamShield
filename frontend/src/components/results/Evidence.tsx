import type { SignalFlag, TermAttribution } from "@/lib/types";
import { cn, humaniseFeature } from "@/lib/utils";

/**
 * Word-level contributions returned by the API (TF-IDF value × averaged linear coefficient).
 * Character n-gram features also contribute to the score but are not listed, because they
 * are not human-readable.
 */
export function TermContributions({ terms }: { terms: TermAttribution[] }) {
  if (terms.length === 0) {
    return (
      <p className="text-[13px] text-ink-3">
        No individual words stood out; the score came mostly from character patterns.
      </p>
    );
  }
  const max = Math.max(...terms.map((t) => Math.abs(t.weight)));

  return (
    <ol className="space-y-2.5">
      {terms.map((term) => {
        const width = max > 0 ? (Math.abs(term.weight) / max) * 100 : 0;
        const spam = term.direction === "spam";
        return (
          <li key={`${term.feature}-${term.direction}`} className="grid grid-cols-[minmax(0,7.5rem)_1fr] items-center gap-3 sm:grid-cols-[minmax(0,8.5rem)_1fr]">
            <span className="truncate font-mono text-[13px] text-ink" title={term.feature}>
              {humaniseFeature(term.feature)}
            </span>
            <span className="flex items-center gap-2">
              <span className="relative h-2 flex-1 bg-well" aria-hidden="true">
                <span
                  className={cn("absolute inset-y-0 left-0", spam ? "bg-spam" : "bg-ham")}
                  style={{ width: `${Math.max(width, 3)}%` }}
                />
              </span>
              <span className={cn("w-[4.5rem] text-right font-mono text-[11px]", spam ? "text-spam-ink" : "text-ham-ink")}>
                {spam ? "→ spam" : "→ legit."}
              </span>
            </span>
          </li>
        );
      })}
    </ol>
  );
}

export function SignalList({ signals }: { signals: SignalFlag[] }) {
  if (signals.length === 0) {
    return <p className="text-[13px] text-ink-3">No links, numbers, money amounts or shouting.</p>;
  }
  return (
    <ul className="flex flex-wrap gap-1.5">
      {signals.map((signal) => (
        <li
          key={signal.signal}
          className="rounded-[2px] border border-rule-strong px-2 py-1 text-[12px] text-ink-2"
        >
          {signal.label}
        </li>
      ))}
    </ul>
  );
}
