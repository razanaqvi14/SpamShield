import { MODEL } from "@/lib/staticMetrics";
import { formatDuration, formatInteger, formatMetric } from "@/lib/utils";

/** Opening section. Every figure in the spec sheet is read from the Phase 2 artifacts. */
export function Hero() {
  const test = MODEL.metrics.holdout_test_tuned;
  const spec: Array<[string, React.ReactNode]> = [
    ["Model", "Calibrated linear SVM over word and character TF-IDF"],
    ["Decision threshold", <span key="t" className="font-mono tnum">{MODEL.decision_threshold}</span>],
    [
      "Spam F1, held-out test",
      <span key="f1" className="font-mono tnum">
        {formatMetric(test.f1_spam)}
      </span>,
    ],
    [
      "False alarms, held-out test",
      <span key="fp" className="font-mono tnum">
        {test.confusion_matrix.fp} of {formatInteger(test.support_ham)} legitimate
      </span>,
    ],
    [
      "Model size · median CPU latency",
      <span key="sz" className="font-mono tnum">
        {Math.round(MODEL.artifact.size_kb)} KB · {formatDuration(MODEL.latency_cpu.median_ms)}
      </span>,
    ],
  ];

  return (
    <section aria-labelledby="hero-title" className="pt-14 pb-12 sm:pt-20 sm:pb-16">
      <div className="mx-auto grid max-w-6xl gap-12 px-5 sm:px-8 lg:grid-cols-12 lg:gap-10">
        <div className="space-y-7 lg:col-span-7">
          <p className="eyebrow">SMS spam classifier · model {MODEL.model_version}</p>
          <h1
            id="hero-title"
            className="font-serif text-[2.75rem] leading-[1.02] font-medium tracking-[-0.025em] text-ink sm:text-[4rem]"
          >
            A spam filter that <em className="font-normal">shows its working.</em>
          </h1>
          <p className="max-w-xl text-[17px] leading-relaxed text-ink-2">
            Paste a text message. SpamShield scores it with a calibrated classifier, then tells
            you which words moved the score, how close the decision was, and exactly how the
            model performed on messages it never saw in training.
          </p>
          <div className="flex flex-wrap items-center gap-x-6 gap-y-3 pt-1">
            <a
              href="#detector"
              className="inline-flex h-11 items-center bg-ink px-5 text-[14px] font-medium text-paper transition-colors hover:bg-ink-2"
            >
              Analyse a message
            </a>
            <a
              href="#performance"
              className="text-[14px] text-ink-2 underline decoration-rule-strong underline-offset-4 hover:text-ink hover:decoration-ink"
            >
              Read the evaluation
            </a>
          </div>
        </div>

        <aside aria-label="Model specification" className="lg:col-span-5 lg:pt-2">
          <div className="border-t-2 border-ink">
            <p className="eyebrow py-3">Specification</p>
            <dl className="border-t border-rule text-[14px]">
              {spec.map(([term, value]) => (
                <div
                  key={term}
                  className="grid grid-cols-[minmax(0,1fr)_minmax(0,1.15fr)] gap-4 border-b border-rule py-3"
                >
                  <dt className="text-ink-3">{term}</dt>
                  <dd className="text-ink">{value}</dd>
                </div>
              ))}
            </dl>
            <p className="pt-3 text-[12px] leading-relaxed text-ink-3">
              Test set: {formatInteger(test.support_total)} messages held out before any training
              or tuning, scored once. Latency measured on an Intel Core i5 (3rd gen), single
              message, {MODEL.latency_cpu.runs} runs.
            </p>
          </div>
        </aside>
      </div>
    </section>
  );
}
