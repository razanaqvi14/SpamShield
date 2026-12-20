import { afterEach, describe, expect, it, vi } from "vitest";
import { API_BASE_URL, ApiError, predictMessage, requestJson, submitFeedback } from "@/lib/api";
import { jsonResponse, makePrediction } from "@/test/fixtures";

function mockFetch(impl: (input: RequestInfo | URL, init?: RequestInit) => Promise<Response>) {
  return vi.spyOn(globalThis, "fetch").mockImplementation(impl);
}

afterEach(() => vi.restoreAllMocks());

describe("API client", () => {
  it("uses the build-time base URL without a trailing slash", () => {
    expect(API_BASE_URL).toBe("http://api.test");
  });

  it("posts the message as JSON and returns the typed prediction with round-trip time", async () => {
    const fetchSpy = mockFetch(async () => jsonResponse(makePrediction()));
    const { prediction, roundTripMs } = await predictMessage("hello");

    expect(prediction.display_label).toBe("SPAM");
    expect(roundTripMs).toBeGreaterThanOrEqual(0);
    const [url, init] = fetchSpy.mock.calls[0];
    expect(url).toBe("http://api.test/api/predict");
    expect(init?.method).toBe("POST");
    expect(JSON.parse(String(init?.body))).toEqual({ message: "hello" });
    expect(init?.credentials).toBe("omit");
  });

  it("surfaces the API's error detail and status for non-2xx responses", async () => {
    mockFetch(async () =>
      jsonResponse({ detail: "Message must not be empty.", error_code: "VALIDATION_ERROR" }, 422),
    );
    const err = await requestJson("/api/predict").catch((e: unknown) => e);
    expect(err).toBeInstanceOf(ApiError);
    expect(err).toMatchObject({ kind: "http", status: 422, code: "VALIDATION_ERROR" });
    expect((err as ApiError).message).toBe("Message must not be empty.");
  });

  it("falls back to a generic message when the error body is not JSON", async () => {
    mockFetch(async () => new Response("<html>Bad gateway</html>", { status: 502 }));
    const err = (await requestJson("/health").catch((e: unknown) => e)) as ApiError;
    expect(err.kind).toBe("http");
    expect(err.status).toBe(502);
    expect(err.message).toMatch(/HTTP 502/);
  });

  it("classifies connection failures as network errors", async () => {
    mockFetch(async () => {
      throw new TypeError("Failed to fetch");
    });
    const err = (await requestJson("/health").catch((e: unknown) => e)) as ApiError;
    expect(err.kind).toBe("network");
  });

  it("rejects a 200 response that is not JSON", async () => {
    mockFetch(async () => new Response("ok", { status: 200 }));
    const err = (await requestJson("/health").catch((e: unknown) => e)) as ApiError;
    expect(err.kind).toBe("invalid_response");
  });

  it("times out, reports a timeout and calls onSlow first", async () => {
    vi.useFakeTimers();
    mockFetch(
      (_input, init) =>
        new Promise((_resolve, reject) => {
          init?.signal?.addEventListener("abort", () =>
            reject(new DOMException("aborted", "AbortError")),
          );
        }),
    );
    const onSlow = vi.fn();
    const pending = requestJson("/api/predict", { timeoutMs: 10_000, onSlow, slowAfterMs: 3_000 }).catch(
      (e: unknown) => e,
    );

    await vi.advanceTimersByTimeAsync(3_100);
    expect(onSlow).toHaveBeenCalledTimes(1);
    await vi.advanceTimersByTimeAsync(7_000);
    const err = (await pending) as ApiError;
    expect(err.kind).toBe("timeout");
    expect(err.message).toMatch(/starting/);
  });

  it("sends feedback linked to the prediction id", async () => {
    const fetchSpy = mockFetch(async () =>
      jsonResponse({ feedback_id: "f", prediction_id: "p", corrected_label: "ham" }, 201),
    );
    await submitFeedback("p", "ham");
    const [url, init] = fetchSpy.mock.calls[0];
    expect(url).toBe("http://api.test/api/feedback");
    expect(JSON.parse(String(init?.body))).toEqual({ prediction_id: "p", corrected_label: "ham" });
  });
});
