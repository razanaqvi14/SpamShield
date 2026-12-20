import { Mark } from "@/components/ui/Mark";
import { MODEL } from "@/lib/staticMetrics";
import { AUTHOR_GITHUB_URL, AUTHOR_NAME, DATASET_URL, GITHUB_REPO_URL } from "@/lib/utils";

export function SiteFooter() {
  const year = new Date(MODEL.created_at_utc).getUTCFullYear();

  return (
    <footer className="mt-24 border-t border-ink bg-ink text-paper">
      <div className="mx-auto grid max-w-6xl gap-10 px-5 py-14 sm:px-8 md:grid-cols-12">
        <div className="space-y-4 md:col-span-5">
          <div className="flex items-center gap-2.5">
            <Mark className="h-[18px] w-[18px]" />
            <span className="font-serif text-[22px] font-semibold">SpamShield</span>
          </div>
          <p className="max-w-sm text-[14px] leading-relaxed text-paper/70">
            An open-source SMS spam classifier, built to show its evidence and say plainly
            what it gets wrong. Designed and built by{" "}
            <a href={AUTHOR_GITHUB_URL} target="_blank" rel="noreferrer" className="text-paper underline decoration-paper/40 underline-offset-4 hover:decoration-paper">
              {AUTHOR_NAME}
            </a>
            .
          </p>
        </div>

        <dl className="grid grid-cols-2 gap-x-8 gap-y-6 text-[13px] md:col-span-7 md:grid-cols-3">
          <div className="space-y-2">
            <dt className="font-mono text-[10px] tracking-[0.08em] text-paper/50 uppercase">Project</dt>
            <dd>
              <a href={GITHUB_REPO_URL} target="_blank" rel="noreferrer" className="hover:underline">
                Source on GitHub ↗
              </a>
            </dd>
            <dd>
              <a href={AUTHOR_GITHUB_URL} target="_blank" rel="noreferrer" className="hover:underline">
                @razanaqvi14 ↗
              </a>
            </dd>
          </div>
          <div className="space-y-2">
            <dt className="font-mono text-[10px] tracking-[0.08em] text-paper/50 uppercase">Model</dt>
            <dd className="font-mono text-[12px] text-paper/80">v{MODEL.model_version}</dd>
            <dd className="font-mono text-[12px] text-paper/80">sha256 {MODEL.artifact.sha256_prefix}…</dd>
          </div>
          <div className="space-y-2">
            <dt className="font-mono text-[10px] tracking-[0.08em] text-paper/50 uppercase">Data</dt>
            <dd>
              <a href={DATASET_URL} target="_blank" rel="noreferrer" className="hover:underline">
                UCI SMS Spam Collection ↗
              </a>
            </dd>
            <dd className="text-paper/60">Almeida et al. 2011, CC BY 4.0</dd>
          </div>
        </dl>
      </div>
      <div className="border-t border-paper/15">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3 px-5 py-5 font-mono text-[11px] text-paper/50 sm:px-8">
          <span>
            © {year} {AUTHOR_NAME}
          </span>
          <span>Next.js static site · FastAPI · Neon PostgreSQL</span>
        </div>
      </div>
    </footer>
  );
}
