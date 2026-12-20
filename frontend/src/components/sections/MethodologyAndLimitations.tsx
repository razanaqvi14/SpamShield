import { SectionHeading } from "@/components/ui/SectionHeading";
import { MODEL } from "@/lib/staticMetrics";
import { DATASET_URL, formatInteger } from "@/lib/utils";

/** §04: dataset provenance and the evaluation protocol. */
export function DataAndMethodology() {
  const tc = MODEL.training_config;
  const v = tc.dataset_validation;
  const removed = v.raw_rows - v.clean_rows;

  const funnel = [
    { n: v.raw_rows, label: "messages in the UCI SMS Spam Collection" },
    { n: v.clean_rows, label: `after removing ${formatInteger(removed)} exact and near duplicates` },
    { n: tc.train_rows, label: "training split: model selection and threshold tuning" },
    { n: tc.test_rows, label: "test split: held out and scored once" },
  ];

  const protocol = [
    {
      title: "Duplicates removed before splitting",
      body: "Identical or near-identical messages were dropped first, and an automated check confirms no normalised message appears in both splits. Splitting before de-duplicating would let the model see test messages during training.",
    },
    {
      title: "Stratified 80 / 20 split",
      body: `Both splits keep the ${v.imbalance_ratio_ham_to_spam}:1 ratio of legitimate to spam messages (random seed ${tc.random_seed}).`,
    },
    {
      title: `${tc.cv_folds}-fold cross-validation, training split only`,
      body: "All ten candidate pipelines were fitted and compared inside each fold, so every vectoriser learned its vocabulary without seeing the fold being scored.",
    },
    {
      title: "Threshold tuned out-of-fold",
      body: `The decision threshold was chosen from out-of-fold training predictions to maximise spam F1 with at most ${(tc.max_ham_fpr_constraint * 100).toFixed(1)}% false alarms on legitimate messages.`,
    },
    {
      title: "Test set used once",
      body: "Only after the model and threshold were fixed was the held-out split scored. Nothing was changed afterwards.",
    },
  ];

  return (
    <section id="data" aria-labelledby="data-title" className="scroll-mt-16 py-14 sm:py-20">
      <div className="mx-auto max-w-6xl space-y-12 px-5 sm:px-8">
        <SectionHeading index="04" kicker="Data & method" id="data-title" title="Where the numbers come from">
          <p>
            Trained on the{" "}
            <a href={DATASET_URL} target="_blank" rel="noreferrer" className="underline decoration-rule-strong underline-offset-4 hover:decoration-ink">
              UCI SMS Spam Collection
            </a>{" "}
            (Almeida, Gómez Hidalgo &amp; Yamakami, 2011; CC BY 4.0): English text messages,
            mostly from the UK and Singapore, published in 2011.
          </p>
        </SectionHeading>

        <div className="grid gap-12 lg:grid-cols-12">
          <ol className="lg:col-span-5" aria-label="Dataset preparation">
            {funnel.map((step, i) => (
              <li key={step.label} className="border-b border-rule py-4 first:border-t first:border-t-ink">
                <span className="flex items-baseline gap-4">
                  <span className="w-20 shrink-0 font-serif text-[1.75rem] leading-none text-ink tnum">
                    {formatInteger(step.n)}
                  </span>
                  <span className="text-[14px] text-ink-2">{step.label}</span>
                </span>
                {i === 1 && (
                  <span className="mt-3 ml-24 flex h-2 overflow-hidden" aria-label={`${formatInteger(v.ham_count)} legitimate and ${formatInteger(v.spam_count)} spam`}>
                    <span className="bg-ham" style={{ width: `${(v.ham_count / v.clean_rows) * 100}%` }} />
                    <span className="ml-0.5 bg-spam" style={{ width: `${(v.spam_count / v.clean_rows) * 100}%` }} />
                  </span>
                )}
                {i === 1 && (
                  <span className="mt-1.5 ml-24 block font-mono text-[11px] text-ink-3">
                    {formatInteger(v.ham_count)} legitimate · {formatInteger(v.spam_count)} spam ({(v.spam_ratio * 100).toFixed(1)}%)
                  </span>
                )}
              </li>
            ))}
          </ol>

          <ol className="space-y-6 lg:col-span-7" aria-label="Evaluation protocol">
            {protocol.map((p, i) => (
              <li key={p.title} className="grid grid-cols-[2rem_1fr] gap-2">
                <span className="font-mono text-[12px] text-ink-3">{String(i + 1).padStart(2, "0")}</span>
                <span>
                  <span className="block text-[15px] font-medium text-ink">{p.title}</span>
                  <span className="mt-1 block text-[14px] leading-relaxed text-ink-2">{p.body}</span>
                </span>
              </li>
            ))}
          </ol>
        </div>
      </div>
    </section>
  );
}

/** §05: what the model can't do, stated plainly. */
export function Limitations() {
  const items = [
    {
      title: "Its data is over a decade old",
      body: "The corpus was published in 2011 and predates most modern smishing: fake parcel fees, bank verification links, crypto and job scams. It catches many of them because they share old patterns, but not reliably.",
    },
    {
      title: "Legitimate automated texts can look like spam",
      body: "Appointment reminders, delivery notifications and one-time codes contain reply codes, numbers and links, exactly what 2011 spam looked like. Try the “Appointment reminder” example: it is legitimate and the model flags it.",
    },
    {
      title: "English SMS only",
      body: "Other languages, emails and long-form text are outside what it was trained on. Anything over 5,000 characters is truncated.",
    },
    {
      title: "Some labels are debatable",
      body: "A few “spam” messages in the original corpus are jokes or complaints. The test figures inherit those judgements.",
    },
    {
      title: "Feedback is not ground truth",
      body: "Corrections submitted here are stored as unverified signals. They are never mixed into the evaluation figures and are not used to retrain automatically.",
    },
    {
      title: "Explanations are partial",
      body: "The word list shows the strongest readable contributions. Character-level features also shape the score and aren't listed.",
    },
  ];

  return (
    <section id="limitations" aria-labelledby="limitations-title" className="scroll-mt-16 py-14 sm:py-20">
      <div className="mx-auto max-w-6xl space-y-12 px-5 sm:px-8">
        <SectionHeading index="05" kicker="Limitations" id="limitations-title" title="What it won’t do well">
          <p>
            A small, fast, transparent model has blind spots. These are the ones that matter
            most when reading a verdict.
          </p>
        </SectionHeading>

        <ul className="grid gap-x-10 gap-y-8 md:grid-cols-2 lg:grid-cols-3">
          {items.map((item) => (
            <li key={item.title} className="border-t border-rule pt-4">
              <h3 className="font-serif text-[1.25rem] leading-snug text-ink">{item.title}</h3>
              <p className="mt-2 text-[14px] leading-relaxed text-ink-2">{item.body}</p>
            </li>
          ))}
        </ul>

        <aside aria-label="Disclaimer" className="border-l-4 border-ink bg-sheet px-6 py-5">
          <p className="eyebrow">Disclaimer</p>
          <p className="mt-2 max-w-3xl text-[14px] leading-relaxed text-ink-2">
            SpamShield is a portfolio and research demonstration, not a security product. Don&apos;t
            rely on it to decide whether to click a link, call a number, or share personal or
            financial information. If a message asks for money, passwords or codes, contact the
            organisation through a channel you already trust. Avoid pasting messages that
            contain other people&apos;s personal details.
          </p>
        </aside>
      </div>
    </section>
  );
}
