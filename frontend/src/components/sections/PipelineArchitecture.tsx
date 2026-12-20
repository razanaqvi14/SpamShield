import { MODEL } from "@/lib/staticMetrics";
import { cn } from "@/lib/utils";

/*
 * Parameters below were read from the fitted pipeline in artifacts/spamshield_pipeline.joblib
 * (vocabulary sizes, n-gram ranges, min_df, C, calibration method/folds) and match the
 * `description` field of artifacts/model_metadata.json. Update them if the model is retrained.
 */
const NORMALISE = [
  "repair mis-encoded characters (Â£ → £)",
  "unescape HTML entities",
  "replace links, emails, phone numbers, money and other numbers with tokens",
  "lower-case",
];

const BRANCHES = [
  {
    name: "Word TF-IDF",
    detail: "unigrams + bigrams",
    params: "8,000 terms · min_df 2",
    example: "“call ‹phone›”, “won”",
  },
  {
    name: "Character TF-IDF",
    detail: "3–5 character n-grams within words",
    params: "12,000 n-grams · min_df 3",
    example: "“fre”, “ree ”, “txt”",
  },
];

function Stage({
  step,
  title,
  children,
  tone = "default",
}: {
  step: string;
  title: string;
  children: React.ReactNode;
  tone?: "default" | "emphasis";
}) {
  return (
    <div className={cn("border px-5 py-4", tone === "emphasis" ? "border-ink bg-ink text-paper" : "border-ink bg-sheet")}>
      <p className={cn("font-mono text-[11px]", tone === "emphasis" ? "text-paper/60" : "text-ink-3")}>{step}</p>
      <p className="mt-1 text-[15px] font-medium">{title}</p>
      <div className={cn("mt-1.5 text-[13px] leading-relaxed", tone === "emphasis" ? "text-paper/80" : "text-ink-2")}>
        {children}
      </div>
    </div>
  );
}

function Connector({ label }: { label?: string }) {
  return (
    <div className="flex items-center gap-3 pl-6" aria-hidden="true">
      <span className="h-7 w-px bg-ink" />
      {label && <span className="font-mono text-[11px] text-ink-3">{label}</span>}
    </div>
  );
}

export function PipelineArchitecture() {
  return (
    <figure aria-labelledby="pipeline-caption" className="grid gap-10 lg:grid-cols-12">
      <div className="space-y-4 lg:col-span-4">
        <figcaption id="pipeline-caption">
          <p className="eyebrow">Model architecture</p>
          <p className="mt-3 font-serif text-[1.625rem] leading-snug text-ink">
            A single scikit-learn pipeline, {Math.round(MODEL.artifact.size_kb)} KB on disk.
          </p>
        </figcaption>
        <p className="text-[14px] leading-relaxed text-ink-2">
          Two views of the same text feed one linear classifier. Word features catch phrases
          like “call now”; character features catch SMS abbreviations and misspellings such
          as “txt” or “wkly”. A sigmoid calibration step turns the SVM&apos;s raw
          margin into a probability you can reason about.
        </p>
        <p className="text-[14px] leading-relaxed text-ink-2">
          It was chosen from ten candidates, including a dense-embedding + random forest
          stand-in for the original Word2Vec design, on cross-validated spam F1, PR-AUC,
          calibration and size.
        </p>
      </div>

      <div className="lg:col-span-8">
        <Stage step="in" title="Raw message text">
          Up to 5,000 characters, exactly as received.
        </Stage>
        <Connector />
        <Stage step="1 · normalise" title="TextNormalizer">
          <ul className="list-inside list-[square] marker:text-rule-strong">
            {NORMALISE.map((n) => (
              <li key={n}>{n}</li>
            ))}
          </ul>
        </Stage>
        <Connector label="same text, two feature views" />
        <div className="grid gap-3 sm:grid-cols-2">
          {BRANCHES.map((b, i) => (
            <Stage key={b.name} step={`2${i === 0 ? "a" : "b"} · vectorise`} title={b.name}>
              <p>{b.detail}</p>
              <p className="font-mono text-[12px] text-ink-3">{b.params}</p>
              <p className="text-[12px] text-ink-3">e.g. {b.example}</p>
            </Stage>
          ))}
        </div>
        <Connector label="concatenated: 20,000 sparse features" />
        <Stage step="3 · classify" title="Linear SVM">
          LinearSVC, C = 0.5, class weights balanced for the 7.3 : 1 ham-to-spam ratio.
        </Stage>
        <Connector />
        <Stage step="4 · calibrate" title="Sigmoid calibration">
          3-fold CalibratedClassifierCV maps the SVM margin to P(spam).
        </Stage>
        <Connector />
        <Stage step="out" title={`P(spam) ≥ ${MODEL.decision_threshold} → Spam`} tone="emphasis">
          The threshold was tuned on out-of-fold training predictions to maximise spam F1
          while keeping false alarms on legitimate messages at or below{" "}
          {(MODEL.training_config.max_ham_fpr_constraint * 100).toFixed(1)}%.
        </Stage>
      </div>
    </figure>
  );
}
