"use client";

import { useId, useState, type FormEvent, type KeyboardEvent } from "react";
import { CharacterCounter } from "@/components/detector/CharacterCounter";
import { ExampleMessages } from "@/components/detector/ExampleMessages";
import { Button } from "@/components/ui/Button";
import type { ExampleMessage } from "@/lib/examples";
import { MAX_REQUEST_CHARS, cn } from "@/lib/utils";

interface MessageFormProps {
  message: string;
  onMessageChange: (value: string) => void;
  onAnalyse: () => void;
  onClear: () => void;
  onCancel: () => void;
  loading: boolean;
}

export function MessageForm({
  message,
  onMessageChange,
  onAnalyse,
  onClear,
  onCancel,
  loading,
}: MessageFormProps) {
  const ids = { input: useId(), help: useId(), counter: useId(), error: useId() };
  const [activeExample, setActiveExample] = useState<string | null>(null);
  const [localError, setLocalError] = useState<string | null>(null);

  const isEmpty = message.trim().length === 0;
  const tooLong = message.length > MAX_REQUEST_CHARS;

  const submit = () => {
    if (loading) return;
    if (isEmpty) {
      setLocalError("Enter or paste a message first.");
      return;
    }
    if (tooLong) {
      setLocalError("That message is too long to send. Shorten it and try again.");
      return;
    }
    setLocalError(null);
    onAnalyse();
  };

  const handleSubmit = (event: FormEvent) => {
    event.preventDefault();
    submit();
  };

  const handleKeyDown = (event: KeyboardEvent<HTMLTextAreaElement>) => {
    if ((event.ctrlKey || event.metaKey) && event.key === "Enter") {
      event.preventDefault();
      submit();
    }
  };

  const selectExample = (example: ExampleMessage) => {
    setActiveExample(example.id);
    setLocalError(null);
    onMessageChange(example.text);
  };

  return (
    <form onSubmit={handleSubmit} noValidate className="space-y-5" aria-busy={loading}>
      <div>
        <div className="mb-2 flex items-baseline justify-between gap-4">
          <label htmlFor={ids.input} className="text-[14px] font-medium text-ink">
            Message
          </label>
          <CharacterCounter count={message.length} id={ids.counter} />
        </div>
        <textarea
          id={ids.input}
          name="message"
          value={message}
          onChange={(e) => {
            setActiveExample(null);
            if (localError) setLocalError(null);
            onMessageChange(e.target.value);
          }}
          onKeyDown={handleKeyDown}
          rows={7}
          spellCheck={false}
          placeholder="Paste a text message here…"
          aria-invalid={Boolean(localError)}
          aria-describedby={cn(ids.help, ids.counter, localError ? ids.error : undefined) || undefined}
          className={cn(
            "block w-full resize-y rounded-[2px] border bg-sheet px-4 py-3.5 text-[15px] leading-relaxed text-ink placeholder:text-ink-3",
            "transition-colors focus:border-ink focus:outline-none focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ink",
            localError ? "border-spam" : "border-rule-strong",
          )}
        />
        <p id={ids.help} className="mt-2 text-[12px] leading-relaxed text-ink-3">
          Your message is analysed in memory and never stored. Only the verdict, score, length
          and timing are logged.{" "}
          <span className="hidden sm:inline">
            <kbd className="font-mono text-[11px]">Ctrl</kbd> +{" "}
            <kbd className="font-mono text-[11px]">Enter</kbd> to analyse.
          </span>
        </p>
        {localError && (
          <p id={ids.error} role="alert" className="mt-2 text-[13px] font-medium text-spam-ink">
            {localError}
          </p>
        )}
      </div>

      <ExampleMessages onSelect={selectExample} disabled={loading} activeId={activeExample} />

      <div className="flex flex-wrap items-center justify-between gap-3 border-t border-rule pt-5">
        <Button
          variant="quiet"
          size="sm"
          className="px-0"
          onClick={() => {
            setActiveExample(null);
            setLocalError(null);
            onClear();
          }}
          disabled={loading || message.length === 0}
        >
          Clear
        </Button>
        <div className="flex items-center gap-3">
          {loading && (
            <Button variant="secondary" onClick={onCancel}>
              Cancel
            </Button>
          )}
          <Button type="submit" disabled={loading || isEmpty} className="min-w-36">
            {loading ? (
              <>
                <span
                  className="h-3.5 w-3.5 animate-spin rounded-full border-[1.5px] border-paper/40 border-t-paper"
                  aria-hidden="true"
                />
                Analysing…
              </>
            ) : (
              "Analyse message"
            )}
          </Button>
        </div>
      </div>
    </form>
  );
}
