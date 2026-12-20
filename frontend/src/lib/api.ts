import type {
  ApiErrorBody,
  FeedbackResponse,
  HealthResponse,
  LabelLiteral,
  ModelInfoResponse,
  PredictResponse,
  StatsResponse,
} from "./types";

/**
 * Centralised, typed client for the SpamShield FastAPI backend.
 *
 * NEXT_PUBLIC_API_BASE_URL is inlined at BUILD time (static export), so changing it on
 * Render requires a rebuild of the static site.
 */
const RAW_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";
export const API_BASE_URL = RAW_BASE_URL.replace(/\/+$/, "");

export type ApiErrorKind = "network" | "timeout" | "http" | "invalid_response";

export class ApiError extends Error {
  readonly kind: ApiErrorKind;
  readonly status: number;
  readonly code: string;

  constructor(message: string, kind: ApiErrorKind, status = 0, code = "API_ERROR") {
    super(message);
    this.name = "ApiError";
    this.kind = kind;
    this.status = status;
    this.code = code;
  }

  /** Server-side outage of the database layer (feedback/stats) rather than the model. */
  get isServiceUnavailable(): boolean {
    return this.status === 503;
  }
}

export interface RequestOptions {
  method?: "GET" | "POST";
  body?: unknown;
  /** Abort after this many ms. Generous defaults absorb Render Free cold starts (~30-60 s). */
  timeoutMs?: number;
  /** Called once if the request is still pending after `slowAfterMs`. */
  onSlow?: () => void;
  slowAfterMs?: number;
  signal?: AbortSignal;
}

const TIMEOUT_MESSAGE =
  "The API did not respond in time. The free server may still be starting. Please try again in a moment.";
const NETWORK_MESSAGE =
  "Couldn't reach the SpamShield API. Check your connection, or try again shortly.";

export async function requestJson<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const { method = "GET", body, timeoutMs = 75_000, onSlow, slowAfterMs = 3_500 } = options;

  const controller = new AbortController();
  const onExternalAbort = () => controller.abort();
  options.signal?.addEventListener("abort", onExternalAbort);

  let timedOut = false;
  const timeoutId = setTimeout(() => {
    timedOut = true;
    controller.abort();
  }, timeoutMs);
  const slowId = onSlow ? setTimeout(onSlow, slowAfterMs) : undefined;

  try {
    let response: Response;
    try {
      response = await fetch(`${API_BASE_URL}${path}`, {
        method,
        headers: {
          Accept: "application/json",
          ...(body !== undefined ? { "Content-Type": "application/json" } : {}),
        },
        body: body !== undefined ? JSON.stringify(body) : undefined,
        signal: controller.signal,
        // The API is cross-origin and uses no cookies.
        credentials: "omit",
        cache: "no-store",
      });
    } catch {
      if (timedOut) throw new ApiError(TIMEOUT_MESSAGE, "timeout", 0, "TIMEOUT");
      throw new ApiError(NETWORK_MESSAGE, "network", 0, "NETWORK_ERROR");
    }

    const isJson = (response.headers.get("content-type") ?? "").includes("application/json");
    let payload: unknown = null;
    if (isJson) {
      try {
        payload = await response.json();
      } catch {
        payload = null;
      }
    }

    if (!response.ok) {
      const errBody = (payload ?? {}) as Partial<ApiErrorBody>;
      throw new ApiError(
        typeof errBody.detail === "string" && errBody.detail
          ? errBody.detail
          : `The API returned an error (HTTP ${response.status}).`,
        "http",
        response.status,
        errBody.error_code ?? `HTTP_${response.status}`,
      );
    }

    if (payload === null || typeof payload !== "object") {
      throw new ApiError(
        "The API returned an unexpected response.",
        "invalid_response",
        response.status,
        "INVALID_RESPONSE",
      );
    }
    return payload as T;
  } finally {
    clearTimeout(timeoutId);
    if (slowId !== undefined) clearTimeout(slowId);
    options.signal?.removeEventListener("abort", onExternalAbort);
  }
}

export function fetchHealth(timeoutMs = 75_000): Promise<HealthResponse> {
  return requestJson<HealthResponse>("/health", { timeoutMs });
}

export function fetchModelInfo(): Promise<ModelInfoResponse> {
  return requestJson<ModelInfoResponse>("/api/model-info", { timeoutMs: 20_000 });
}

export interface TimedPrediction {
  prediction: PredictResponse;
  /** Browser-measured round trip, including network and any cold start. */
  roundTripMs: number;
}

export async function predictMessage(
  message: string,
  options: Pick<RequestOptions, "onSlow" | "signal"> = {},
): Promise<TimedPrediction> {
  const started = performance.now();
  const prediction = await requestJson<PredictResponse>("/api/predict", {
    method: "POST",
    body: { message },
    timeoutMs: 75_000,
    slowAfterMs: 3_500,
    ...options,
  });
  return { prediction, roundTripMs: performance.now() - started };
}

export function submitFeedback(
  predictionId: string,
  correctedLabel: LabelLiteral,
): Promise<FeedbackResponse> {
  return requestJson<FeedbackResponse>("/api/feedback", {
    method: "POST",
    body: { prediction_id: predictionId, corrected_label: correctedLabel },
    timeoutMs: 20_000,
  });
}

export function fetchStats(): Promise<StatsResponse> {
  return requestJson<StatsResponse>("/api/stats", { timeoutMs: 20_000 });
}
