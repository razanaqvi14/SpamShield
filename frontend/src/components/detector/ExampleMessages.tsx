import { EXAMPLE_MESSAGES, type ExampleMessage } from "@/lib/examples";
import { cn } from "@/lib/utils";

interface ExampleMessagesProps {
  onSelect: (example: ExampleMessage) => void;
  disabled?: boolean;
  activeId?: string | null;
}

export function ExampleMessages({ onSelect, disabled, activeId }: ExampleMessagesProps) {
  return (
    <fieldset className="min-w-0">
      <legend className="eyebrow mb-2.5">Try an example</legend>
      <div className="flex flex-wrap gap-2">
        {EXAMPLE_MESSAGES.map((example) => (
          <button
            key={example.id}
            type="button"
            disabled={disabled}
            onClick={() => onSelect(example)}
            aria-pressed={activeId === example.id}
            className={cn(
              "group inline-flex h-8 items-center gap-2 rounded-[2px] border px-3 text-[13px] transition-colors disabled:opacity-50",
              activeId === example.id
                ? "border-ink bg-sheet text-ink"
                : "border-rule bg-transparent text-ink-2 hover:border-rule-strong hover:text-ink",
            )}
          >
            <span
              aria-hidden="true"
              className={cn(
                "h-2 w-2",
                example.intent === "spam" ? "bg-spam" : "border border-ham bg-ham-wash",
              )}
            />
            {example.label}
            <span className="sr-only">
              {" "}
              (written as {example.intent === "spam" ? "spam" : "a legitimate message"}
              {example.note ? `, ${example.note.toLowerCase()}` : ""})
            </span>
            {example.note && (
              <span aria-hidden="true" className="font-mono text-[10px] text-thresh">
                hard case
              </span>
            )}
          </button>
        ))}
      </div>
      <p className="mt-2 text-[12px] text-ink-3">
        <span className="mr-1.5 inline-block h-2 w-2 bg-spam align-middle" aria-hidden="true" />
        written as spam
        <span className="mr-1.5 ml-4 inline-block h-2 w-2 border border-ham bg-ham-wash align-middle" aria-hidden="true" />
        written as legitimate. Labels describe intent, not the model&apos;s answer.
      </p>
    </fieldset>
  );
}
