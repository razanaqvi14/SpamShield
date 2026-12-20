import type { BinaryMetrics } from "@/lib/types";
import { formatMetric } from "@/lib/utils";

/** Headline held-out metrics, each with a one-line plain-English reading. */
export function MetricsGrid({ m }: { m: BinaryMetrics }) {
  const items: Array<{ label: string; value: string; reading: string }> = [
    {
      label: "Spam precision",
      value: formatMetric(m.precision_spam),
      reading: `Of messages flagged as spam, ${(m.precision_spam * 100).toFixed(1)}% really were.`,
    },
    {
      label: "Spam recall",
      value: formatMetric(m.recall_spam),
      reading: `Of all spam, ${(m.recall_spam * 100).toFixed(1)}% was caught.`,
    },
    {
      label: "Spam F1",
      value: formatMetric(m.f1_spam),
      reading: "Balance of the two above; the main selection metric.",
    },
    {
      label: "False alarm rate",
      value: `${(m.ham_false_positive_rate * 100).toFixed(2)}%`,
      reading: "Share of legitimate messages wrongly flagged.",
    },
    {
      label: "PR-AUC",
      value: formatMetric(m.pr_auc),
      reading: "Ranking quality for spam across every threshold.",
    },
    {
      label: "ROC-AUC",
      value: formatMetric(m.roc_auc),
      reading: "Chance a random spam outscores a random legitimate message.",
    },
    {
      label: "Brier score",
      value: formatMetric(m.brier_score, 4),
      reading: "Calibration error of the probabilities; lower is better.",
    },
    {
      label: "Accuracy",
      value: formatMetric(m.accuracy),
      reading: `Flattering on imbalanced data: always guessing "legitimate" would score ${formatMetric(m.support_ham / m.support_total)}.`,
    },
  ];

  return (
    <dl className="grid grid-cols-1 gap-px border-y border-ink bg-rule sm:grid-cols-2 lg:grid-cols-4">
      {items.map((item) => (
        <div key={item.label} className="bg-paper px-0 py-5 sm:px-5">
          <dt className="eyebrow">{item.label}</dt>
          <dd className="mt-2 font-serif text-[2.25rem] leading-none text-ink tnum">{item.value}</dd>
          <dd className="mt-2 text-[13px] leading-snug text-ink-2">{item.reading}</dd>
        </div>
      ))}
    </dl>
  );
}
