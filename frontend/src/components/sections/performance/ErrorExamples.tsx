import type { ErrorExample } from "@/lib/staticMetrics";
import { formatProbability } from "@/lib/utils";

/**
 * Real misclassified messages from the UCI test split (CC BY 4.0), with their spam scores,
 * quoted exactly as stored in docs/evaluation/test_evaluation.json.
 */
export function ErrorExamples({
  falsePositives,
  falseNegatives,
  threshold,
}: {
  falsePositives: ErrorExample[];
  falseNegatives: ErrorExample[];
  threshold: number;
}) {
  // Show the closest misses (most informative) rather than the most absurd ones.
  const nearMisses = [...falseNegatives].sort((a, b) => b.spam_probability - a.spam_probability).slice(0, 3);
  const furthest = [...falseNegatives].sort((a, b) => a.spam_probability - b.spam_probability)[0];

  return (
    <div className="space-y-6">
      <div>
        <p className="text-[15px] font-medium text-ink">What the errors look like</p>
        <p className="mt-1 text-[13px] text-ink-3">
          Real messages from the test set, quoted as they appear in the dataset.
        </p>
      </div>

      <ErrorGroup title={`False alarm (${falsePositives.length})`} items={falsePositives} threshold={threshold} />
      <ErrorGroup
        title={`Missed spam (${falseNegatives.length}): the three closest calls`}
        items={nearMisses}
        threshold={threshold}
      />
      {furthest && (
        <p className="border-l-2 border-rule-strong pl-4 text-[13px] leading-relaxed text-ink-2">
          The most confident miss scored {formatProbability(furthest.spam_probability)}: a
          conversational joke labelled as spam in the original corpus. Some &ldquo;errors&rdquo; are
          really debatable labels.
        </p>
      )}
    </div>
  );
}

function ErrorGroup({ title, items, threshold }: { title: string; items: ErrorExample[]; threshold: number }) {
  return (
    <div>
      <p className="eyebrow mb-2">{title}</p>
      <ul className="divide-y divide-rule border-y border-rule">
        {items.map((item) => (
          <li key={item.message} className="grid grid-cols-[1fr_auto] gap-4 py-3">
            <q className="text-[14px] leading-relaxed text-ink [quotes:none] break-words">{item.message}</q>
            <span className="text-right font-mono text-[12px] text-ink-2 tnum">
              {formatProbability(item.spam_probability)}
              <span className="block text-[10px] text-ink-3">
                {item.spam_probability >= threshold ? "above" : "below"} {threshold}
              </span>
            </span>
          </li>
        ))}
      </ul>
    </div>
  );
}
