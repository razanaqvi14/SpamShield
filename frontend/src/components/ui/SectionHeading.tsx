import { cn } from "@/lib/utils";

interface SectionHeadingProps {
  index: string;
  kicker: string;
  title: React.ReactNode;
  id: string;
  children?: React.ReactNode;
  className?: string;
}

/**
 * Document-style section header: a numbered mono index, a serif title and an optional
 * standfirst. The title carries the id that the section's aria-labelledby points to.
 */
export function SectionHeading({ index, kicker, title, id, children, className }: SectionHeadingProps) {
  return (
    <header className={cn("grid gap-6 border-t border-ink pt-5 md:grid-cols-12", className)}>
      <p className="eyebrow md:col-span-3">
        <span className="text-ink">§{index}</span>
        <span className="mx-2 text-rule-strong" aria-hidden="true">
          /
        </span>
        {kicker}
      </p>
      <div className="space-y-3 md:col-span-9">
        <h2
          id={id}
          className="max-w-3xl font-serif text-[2rem] leading-[1.1] font-medium tracking-[-0.015em] text-ink sm:text-[2.5rem]"
        >
          {title}
        </h2>
        {children && (
          <div className="max-w-2xl text-[15px] leading-relaxed text-ink-2">{children}</div>
        )}
      </div>
    </header>
  );
}
