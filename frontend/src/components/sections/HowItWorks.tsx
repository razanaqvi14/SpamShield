import { PipelineArchitecture } from "@/components/sections/PipelineArchitecture";
import { SectionHeading } from "@/components/ui/SectionHeading";
import { MODEL } from "@/lib/staticMetrics";
import { formatDuration } from "@/lib/utils";

const STEPS = [
  {
    where: "Your browser",
    title: "You send the text",
    body: "This page is a static site. When you press Analyse it sends one HTTPS request, POST /api/predict, straight to the API. No cookies, no account.",
  },
  {
    where: "FastAPI",
    title: "The API checks it",
    body: "Empty or malformed input is rejected with a clear error. Very long text is cut to its first 5,000 characters. The model is loaded once at startup, never retrained.",
  },
  {
    where: "Model",
    title: "The model scores it",
    body: `The message is normalised, turned into word and character features, and scored by a calibrated SVM. Median time on a modest CPU: ${formatDuration(MODEL.latency_cpu.median_ms)}.`,
  },
  {
    where: "Neon PostgreSQL",
    title: "Only metadata is kept",
    body: "The verdict, score, length, timing and model version are saved under a random ID so you can give feedback. The message itself is never written anywhere. If the database is down, you still get your result.",
  },
];

const SYSTEM = [
  { name: "Static site", host: "Next.js on Render", note: "HTML, CSS and JS only" },
  { name: "Inference API", host: "FastAPI on Render", note: "Model in memory, CPU only" },
  { name: "Database", host: "Neon PostgreSQL", note: "Metadata and feedback" },
];

const LINKS = ["JSON over HTTPS", "SQL over TLS"];

export function HowItWorks() {
  return (
    <section id="how-it-works" aria-labelledby="how-title" className="scroll-mt-16 py-14 sm:py-20">
      <div className="mx-auto max-w-6xl space-y-12 px-5 sm:px-8">
        <SectionHeading index="02" kicker="How it works" id="how-title" title="One request, four steps, nothing kept">
          <p>
            What happens between pressing <em>Analyse</em> and seeing a verdict, and what is
            (and isn&apos;t) recorded along the way.
          </p>
        </SectionHeading>

        <ol className="grid border-t border-rule sm:grid-cols-2 lg:grid-cols-4">
          {STEPS.map((step, i) => (
            <li
              key={step.title}
              className="border-b border-rule py-6 sm:pr-6 sm:odd:border-r lg:border-r lg:pl-6 lg:first:pl-0 lg:last:border-r-0 sm:even:pl-6"
            >
              <p className="font-mono text-[11px] text-ink-3">
                <span className="text-ink">{String(i + 1).padStart(2, "0")}</span> · {step.where}
              </p>
              <h3 className="mt-3 font-serif text-[1.375rem] leading-snug text-ink">{step.title}</h3>
              <p className="mt-2 text-[14px] leading-relaxed text-ink-2">{step.body}</p>
            </li>
          ))}
        </ol>

        <figure aria-labelledby="system-caption" className="space-y-4">
          <figcaption id="system-caption" className="eyebrow">
            Deployment topology
          </figcaption>
          <div className="flex flex-col items-stretch lg:flex-row lg:items-center">
            {SYSTEM.map((node, i) => (
              <div key={node.name} className="contents">
                <div className="flex-1 border border-ink bg-sheet px-5 py-4">
                  <p className="text-[15px] font-medium text-ink">{node.name}</p>
                  <p className="font-mono text-[12px] text-ink-2">{node.host}</p>
                  <p className="mt-1 text-[12px] text-ink-3">{node.note}</p>
                </div>
                {i < LINKS.length && (
                  <div className="flex items-center justify-center py-2 lg:w-36 lg:flex-col lg:py-0" aria-hidden="true">
                    <span className="h-6 w-px bg-ink lg:h-px lg:w-full" />
                    <span className="ml-3 font-mono text-[11px] text-ink-3 lg:mt-1.5 lg:ml-0">{LINKS[i]}</span>
                  </div>
                )}
              </div>
            ))}
          </div>
          <p className="sr-only">
            The static site calls the inference API with JSON over HTTPS. The API writes
            metadata to Neon PostgreSQL over TLS. The browser never talks to the database.
          </p>
        </figure>

        <div className="border-t border-rule pt-12">
          <PipelineArchitecture />
        </div>
      </div>
    </section>
  );
}
