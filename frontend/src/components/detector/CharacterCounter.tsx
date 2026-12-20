import { MAX_INPUT_CHARS, MAX_REQUEST_CHARS, cn, formatInteger } from "@/lib/utils";

export function CharacterCounter({ count, id }: { count: number; id: string }) {
  const overModel = count > MAX_INPUT_CHARS;
  const overRequest = count > MAX_REQUEST_CHARS;

  return (
    <p
      id={id}
      className={cn(
        "font-mono text-[12px] tnum",
        overRequest ? "text-spam" : overModel ? "text-thresh" : "text-ink-3",
      )}
      aria-live={overModel ? "polite" : "off"}
    >
      {formatInteger(count)} / {formatInteger(MAX_INPUT_CHARS)}
      {overRequest
        ? " · too long to send"
        : overModel
          ? " · only the first 5,000 characters are analysed"
          : ""}
    </p>
  );
}
