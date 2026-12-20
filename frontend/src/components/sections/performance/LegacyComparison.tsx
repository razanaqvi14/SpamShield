import type { BinaryMetrics, LegacyMetrics } from "@/lib/types";
import { formatMetric } from "@/lib/utils";

/** v1 (as originally reported) vs v2 (clean held-out test), with the caveat up front. */
export function LegacyComparison({ legacy, current }: { legacy: LegacyMetrics; current: BinaryMetrics }) {
  const rows: Array<[string, number, number]> = [
    ["Spam precision", legacy.precision_spam, current.precision_spam],
    ["Spam recall", legacy.recall_spam, current.recall_spam],
    ["Spam F1", legacy.f1_spam, current.f1_spam],
    ["Macro F1", legacy.macro_f1, current.macro_f1],
    ["Accuracy", legacy.accuracy, current.accuracy],
  ];

  return (
    <figure className="space-y-3">
      <figcaption className="space-y-1">
        <p className="text-[15px] font-medium text-ink">Against the original version</p>
        <p className="text-[13px] leading-relaxed text-ink-3">
          v1 (Word2Vec + random forest) figures are as originally reported. Its embeddings were
          fit before the train/test split, which leaks test information and flatters the
          result, and it used a different split. Read this as a direction, not a precise gain.
        </p>
      </figcaption>
      <table className="w-full border-collapse text-[13px]">
        <thead>
          <tr className="border-b border-ink text-left text-ink-3">
            <th scope="col" className="py-2 font-normal">Metric</th>
            <th scope="col" className="py-2 text-right font-normal">v1 reported</th>
            <th scope="col" className="py-2 text-right font-normal">v2 test</th>
          </tr>
        </thead>
        <tbody>
          {rows.map(([name, v1, v2]) => (
            <tr key={name} className="border-b border-rule">
              <th scope="row" className="py-2 text-left font-normal text-ink-2">{name}</th>
              <td className="py-2 text-right font-mono text-ink-3 tnum">{formatMetric(v1)}</td>
              <td className="py-2 text-right font-mono text-ink tnum">{formatMetric(v2)}</td>
            </tr>
          ))}
          <tr className="border-b border-rule">
            <th scope="row" className="py-2 text-left font-normal text-ink-2">False alarms</th>
            <td className="py-2 text-right font-mono text-ink-3 tnum">
              {legacy.confusion_matrix.fp} / {legacy.confusion_matrix.fp + legacy.confusion_matrix.tn}
            </td>
            <td className="py-2 text-right font-mono text-ink tnum">
              {current.confusion_matrix.fp} / {current.support_ham}
            </td>
          </tr>
        </tbody>
      </table>
    </figure>
  );
}
