import type { CvLeaderboardRow } from "@/lib/types";
import { cn, formatMetric } from "@/lib/utils";

/*
 * Ten candidate pipelines compared with 5-fold stratified CV on the training split
 * (docs/evaluation/cv_results.json). Each row shows mean spam F1 as a dot with a ±1 std
 * interval on a shared axis; exact values sit in the adjacent columns, so nothing is
 * hover-gated.
 */
const AXIS_MIN = 0.9;
const AXIS_MAX = 0.97;
const AXIS_TICKS = [0.9, 0.92, 0.94, 0.96];

const FRIENDLY: Record<string, string> = {
  tfidf_word_char_linearsvc_cal: "Word + char TF-IDF · calibrated linear SVM",
  tfidf_word_char_lr: "Word + char TF-IDF · logistic regression",
  tfidf_word_linearsvc_cal: "Word TF-IDF · calibrated linear SVM",
  tfidf_word_lr: "Word TF-IDF · logistic regression",
  hybrid_lr: "TF-IDF + structural · logistic regression",
  hybrid_linearsvc_cal: "TF-IDF + structural · calibrated linear SVM",
  lsa_rf_dense: "Dense SVD embedding · random forest",
  hybrid_cnb: "TF-IDF + structural · complement naive Bayes",
  tfidf_word_mnb: "Word TF-IDF · multinomial naive Bayes",
  tfidf_word_cnb: "Word TF-IDF · complement naive Bayes",
};

const pct = (v: number) => ((Math.min(Math.max(v, AXIS_MIN), AXIS_MAX) - AXIS_MIN) / (AXIS_MAX - AXIS_MIN)) * 100;

export function ModelComparison({ rows, selected }: { rows: CvLeaderboardRow[]; selected: string }) {
  const sorted = [...rows].sort((a, b) => b.cv_f1_spam_mean - a.cv_f1_spam_mean);

  return (
    <figure className="space-y-4">
      <figcaption className="space-y-1">
        <p className="text-[15px] font-medium text-ink">Ten candidates, one winner</p>
        <p className="max-w-2xl text-[13px] text-ink-3">
          5-fold cross-validation on the training split only. Dot = mean spam F1, line = ±1
          standard deviation across folds. The dense embedding + random forest row stands in for
          the original v1 Word2Vec design.
        </p>
      </figcaption>

      <div className="overflow-x-auto">
        <table className="w-full min-w-[46rem] border-collapse text-left text-[13px]">
          <thead>
            <tr className="border-b border-ink whitespace-nowrap text-ink-3">
              <th scope="col" className="py-2 pr-4 font-normal">Pipeline</th>
              <th scope="col" className="w-[34%] py-2 pr-4 font-normal">
                <span className="sr-only">Spam F1 interval</span>
                <span aria-hidden="true" className="relative block h-4 font-mono text-[10px]">
                  {AXIS_TICKS.map((t) => (
                    <span key={t} className="absolute -translate-x-1/2" style={{ left: `${pct(t)}%` }}>
                      {t.toFixed(2)}
                    </span>
                  ))}
                </span>
              </th>
              <th scope="col" className="py-2 pr-4 text-right font-normal">Spam F1</th>
              <th scope="col" className="py-2 pr-4 text-right font-normal">PR-AUC</th>
              <th scope="col" className="py-2 pr-4 text-right font-normal">False alarms</th>
              <th scope="col" className="py-2 text-right font-normal">Size</th>
            </tr>
          </thead>
          <tbody>
            {sorted.map((r) => {
              const isSelected = r.model === selected;
              const lo = r.cv_f1_spam_mean - r.cv_f1_spam_std;
              const hi = r.cv_f1_spam_mean + r.cv_f1_spam_std;
              return (
                <tr key={r.model} className={cn("border-b border-rule hover:bg-well/60", isSelected && "bg-sheet")}>
                  <th scope="row" className="py-2.5 pr-4 font-normal">
                    <span className={cn("block", isSelected ? "font-medium text-ink" : "text-ink-2")}>
                      {FRIENDLY[r.model] ?? r.model}
                    </span>
                    {isSelected && <span className="font-mono text-[10px] tracking-wide text-ink-3 uppercase">selected</span>}
                  </th>
                  <td className="py-2.5 pr-4" aria-hidden="true">
                    <span className="relative block h-4">
                      {AXIS_TICKS.map((t) => (
                        <span key={t} className="absolute inset-y-0 w-px bg-rule" style={{ left: `${pct(t)}%` }} />
                      ))}
                      <span
                        className="absolute top-1/2 h-0.5 -translate-y-1/2 bg-ink-3"
                        style={{ left: `${pct(lo)}%`, width: `${pct(hi) - pct(lo)}%` }}
                      />
                      <span
                        className={cn(
                          "absolute top-1/2 h-3 w-3 -translate-x-1/2 -translate-y-1/2 rounded-full ring-2 ring-paper",
                          isSelected ? "bg-ink" : "bg-ink-3",
                        )}
                        style={{ left: `${pct(r.cv_f1_spam_mean)}%` }}
                      />
                    </span>
                  </td>
                  <td className="py-2.5 pr-4 text-right font-mono text-ink tnum">
                    {formatMetric(r.cv_f1_spam_mean)}
                    <span className="text-ink-3"> ±{formatMetric(r.cv_f1_spam_std)}</span>
                  </td>
                  <td className="py-2.5 pr-4 text-right font-mono text-ink-2 tnum">{formatMetric(r.cv_pr_auc_mean)}</td>
                  <td className="py-2.5 pr-4 text-right font-mono text-ink-2 tnum">
                    {(r.cv_ham_false_positive_rate_mean * 100).toFixed(2)}%
                  </td>
                  <td className="py-2.5 text-right font-mono text-ink-2 tnum">
                    {r.artifact_size_kb >= 1000 ? `${(r.artifact_size_kb / 1024).toFixed(1)} MB` : `${Math.round(r.artifact_size_kb)} KB`}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </figure>
  );
}
