import { describe, expect, it } from "vitest";
import { describeError } from "@/lib/hooks/useDetector";
import { ApiError } from "@/lib/api";
import { formatDuration, formatProbability, humaniseFeature } from "@/lib/utils";

describe("formatting", () => {
  it("formats probabilities without false precision at the extremes", () => {
    expect(formatProbability(0.999982)).toBe(">0.9999");
    expect(formatProbability(0.00001)).toBe("<0.0001");
    expect(formatProbability(0.9953)).toBe("0.9953");
    expect(formatProbability(0.4194)).toBe("0.419");
  });

  it("formats durations", () => {
    expect(formatDuration(5.779)).toBe("5.8 ms");
    expect(formatDuration(276.4)).toBe("276 ms");
    expect(formatDuration(1534)).toBe("1.53 s");
    expect(formatDuration(-1)).toBe("n/a");
  });

  it("renders the model's normalisation tokens readably", () => {
    expect(humaniseFeature("call phonetoken")).toBe("call ‹phone›");
    expect(humaniseFeature("moneytoken")).toBe("‹money›");
    expect(humaniseFeature("hello")).toBe("hello");
  });
});

describe("describeError", () => {
  it("maps each failure mode to plain language and a retry policy", () => {
    expect(describeError(new ApiError("x", "timeout")).retryable).toBe(true);
    expect(describeError(new ApiError("x", "network")).title).toMatch(/reach/);
    const invalid = describeError(new ApiError("Message must not be empty.", "http", 422));
    expect(invalid.retryable).toBe(false);
    expect(invalid.body).toBe("Message must not be empty.");
    expect(describeError(new ApiError("x", "http", 503)).title).toMatch(/unavailable/);
  });
});
