/** Mirrors spamshield.config.MAX_INPUT_CHARS: longer input is accepted but truncated. */
export const MAX_INPUT_CHARS = 5000;
/** Hard request limit enforced by the API schema (MAX_INPUT_CHARS * 4). */
export const MAX_REQUEST_CHARS = MAX_INPUT_CHARS * 4;

export const GITHUB_REPO_URL = "https://github.com/razanaqvi14/SpamShield";
export const AUTHOR_NAME = "Ali Raza";
export const AUTHOR_GITHUB_URL = "https://github.com/razanaqvi14";
export const DATASET_URL = "https://archive.ics.uci.edu/dataset/228/sms+spam+collection";

export function cn(...classes: Array<string | false | null | undefined>): string {
  return classes.filter(Boolean).join(" ");
}

/** 0.94068 -> "94.1%" */
export function formatPercent(value: number, decimals = 1): string {
  return `${(value * 100).toFixed(decimals)}%`;
}

/** Fixed-decimal metric, e.g. 0.9407 -> "0.941" */
export function formatMetric(value: number, decimals = 3): string {
  return value.toFixed(decimals);
}

export function formatInteger(value: number): string {
  return value.toLocaleString("en-GB");
}

/** Milliseconds with sensible precision: 5.78 -> "5.8 ms", 1234 -> "1.23 s" */
export function formatDuration(ms: number): string {
  if (!Number.isFinite(ms) || ms < 0) return "n/a";
  if (ms >= 1000) return `${(ms / 1000).toFixed(2)} s`;
  if (ms >= 100) return `${Math.round(ms)} ms`;
  return `${ms.toFixed(1)} ms`;
}

/**
 * Spam probability shown with enough precision to be meaningful near 0 or 1
 * without implying false precision: 0.999982 -> "0.9999+", 0.0089 -> "0.009".
 */
export function formatProbability(p: number): string {
  if (p >= 0.9999) return ">0.9999";
  if (p <= 0.0001) return "<0.0001";
  if (p >= 0.99 || p <= 0.01) return p.toFixed(4);
  return p.toFixed(3);
}

export function clamp(value: number, min = 0, max = 1): number {
  return Math.min(max, Math.max(min, value));
}

/** Human-readable rendering of the model's normalisation tokens. */
const TOKEN_LABELS: Record<string, string> = {
  urltoken: "‹link›",
  emailtoken: "‹email›",
  moneytoken: "‹money›",
  phonetoken: "‹phone›",
  numtoken: "‹number›",
};

export function humaniseFeature(feature: string): string {
  return feature
    .split(" ")
    .map((part) => TOKEN_LABELS[part] ?? part)
    .join(" ");
}
