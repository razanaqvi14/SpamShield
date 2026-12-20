import { ConfusionMatrix } from "@/components/sections/performance/ConfusionMatrix";
import { ErrorExamples } from "@/components/sections/performance/ErrorExamples";
import { LegacyComparison } from "@/components/sections/performance/LegacyComparison";
import { MetricsGrid } from "@/components/sections/performance/MetricsGrid";
import { ModelComparison } from "@/components/sections/performance/ModelComparison";
import { ThresholdChart } from "@/components/sections/performance/ThresholdChart";
import { SectionHeading } from "@/components/ui/SectionHeading";
import { MODEL } from "@/lib/staticMetrics";
import { formatInteger } from "@/lib/utils";

/** §03: everything here is read from the Phase 2 evaluation artifacts at build time. */
export function ModelPerformance() {
  const test = MODEL.metrics.holdout_test_tuned;
  const atDefault = MODEL.metrics.holdout_test_default_0_5;
  const byName = (name: string) => MODEL.cv_leaderboard.find((r) => r.model === name);
  const winner = byName(MODEL.selected_model) ?? MODEL.cv_leaderboard[0];
  const runnerUp = byName("tfidf_word_char_lr");
  const denseRf = byName("lsa_rf_dense");
  const sameAtDefault =
    JSON.stringify(test.confusion_matrix) === JSON.stringify(atDefault.confusion_matrix);

  return (
    <section id="performance" aria-labelledby="performance-title" className="scroll-mt-16 py-14 sm:py-20">
      <div className="mx-auto max-w-6xl space-y-14 px-5 sm:px-8">
        <SectionHeading index="03" kicker="Performance" id="performance-title" title="Measured once, on messages it never saw">
          <p>
            {formatInteger(test.support_total)} messages ({formatInteger(test.support_spam)} spam,{" "}
            {formatInteger(test.support_ham)} legitimate) were set aside before any training,
            model selection or threshold tuning, then scored exactly once. Every figure below
            is read directly from the evaluation files produced by the training run.
          </p>
        </SectionHeading>

        <MetricsGrid m={test} />

        <div className="grid gap-12 lg:grid-cols-12">
          <div className="lg:col-span-5">
            <ConfusionMatrix cm={test.confusion_matrix} />
            <p className="mt-4 text-[13px] leading-relaxed text-ink-2">
              The model is tuned to be cautious: it would rather let {test.confusion_matrix.fn} spam
              messages through than block a real one.
              {sameAtDefault &&
                ` On this test set the tuned threshold (${test.threshold}) and the default (0.5) give identical predictions.`}
            </p>
          </div>
          <div className="lg:col-span-7">
            <ErrorExamples
              falsePositives={MODEL.falsePositives}
              falseNegatives={MODEL.falseNegatives}
              threshold={MODEL.decision_threshold}
            />
          </div>
        </div>

        <div className="border-t border-rule pt-10">
          <ThresholdChart data={MODEL.thresholdCurve} threshold={MODEL.decision_threshold} />
        </div>

        <div className="border-t border-rule pt-10">
          <ModelComparison rows={MODEL.cv_leaderboard} selected={MODEL.selected_model} />
        </div>

        <div className="grid gap-12 border-t border-rule pt-10 lg:grid-cols-12">
          <div className="space-y-3 lg:col-span-6">
            <p className="text-[15px] font-medium text-ink">Why this model</p>
            <p className="text-[14px] leading-relaxed text-ink-2">{MODEL.selection_reason}</p>
            {runnerUp && denseRf && (
              <p className="text-[14px] leading-relaxed text-ink-2">
                Logistic regression on the same features came within{" "}
                {(winner.cv_f1_spam_mean - runnerUp.cv_f1_spam_mean).toFixed(4)} spam F1, inside
                one standard deviation, so PR-AUC and calibration broke the tie. The dense
                embedding + random forest design closest to v1 scored{" "}
                {(winner.cv_f1_spam_mean - denseRf.cv_f1_spam_mean).toFixed(3)} lower and is{" "}
                {Math.round(denseRf.artifact_size_kb / winner.artifact_size_kb)}× larger.
              </p>
            )}
          </div>
          <div className="lg:col-span-6">
            {MODEL.legacy_v1_reported_metrics && (
              <LegacyComparison legacy={MODEL.legacy_v1_reported_metrics} current={test} />
            )}
          </div>
        </div>
      </div>
    </section>
  );
}
