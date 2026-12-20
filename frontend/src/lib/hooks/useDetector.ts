"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { ApiError, predictMessage } from "@/lib/api";
import type { PredictResponse } from "@/lib/types";

export type DetectorState =
  | { phase: "idle" }
  | { phase: "loading"; slow: boolean; startedAt: number }
  | { phase: "success"; prediction: PredictResponse; roundTripMs: number; analysedText: string }
  | { phase: "error"; error: ApiError };

export interface UseDetector {
  state: DetectorState;
  analyse: (message: string) => void;
  cancel: () => void;
  reset: () => void;
}

/** Owns one prediction request at a time: loading, slow cold start, cancellation, errors. */
export function useDetector(
  onSuccess?: () => void,
  onError?: (error: ApiError) => void,
): UseDetector {
  const [state, setState] = useState<DetectorState>({ phase: "idle" });
  const controllerRef = useRef<AbortController | null>(null);
  const onSuccessRef = useRef(onSuccess);
  const onErrorRef = useRef(onError);

  useEffect(() => {
    onSuccessRef.current = onSuccess;
    onErrorRef.current = onError;
  }, [onSuccess, onError]);

  useEffect(() => () => controllerRef.current?.abort(), []);

  const analyse = useCallback((message: string) => {
    controllerRef.current?.abort();
    const controller = new AbortController();
    controllerRef.current = controller;

    setState({ phase: "loading", slow: false, startedAt: Date.now() });

    predictMessage(message, {
      signal: controller.signal,
      onSlow: () =>
        setState((s) => (s.phase === "loading" && controllerRef.current === controller ? { ...s, slow: true } : s)),
    })
      .then(({ prediction, roundTripMs }) => {
        if (controller.signal.aborted) return;
        setState({ phase: "success", prediction, roundTripMs, analysedText: message });
        onSuccessRef.current?.();
      })
      .catch((err: unknown) => {
        if (controller.signal.aborted) return;
        const error =
          err instanceof ApiError
            ? err
            : new ApiError("Something went wrong while analysing the message.", "invalid_response");
        setState({ phase: "error", error });
        onErrorRef.current?.(error);
      });
  }, []);

  const cancel = useCallback(() => {
    controllerRef.current?.abort();
    controllerRef.current = null;
    setState({ phase: "idle" });
  }, []);

  const reset = useCallback(() => {
    controllerRef.current?.abort();
    controllerRef.current = null;
    setState({ phase: "idle" });
  }, []);

  return { state, analyse, cancel, reset };
}

/** Plain-language error text for each failure mode. */
export function describeError(error: ApiError): { title: string; body: string; retryable: boolean } {
  if (error.kind === "timeout") {
    return { title: "The API took too long to respond", body: error.message, retryable: true };
  }
  if (error.kind === "network") {
    return { title: "Couldn't reach the API", body: error.message, retryable: true };
  }
  if (error.status === 422) {
    return { title: "That message can't be analysed", body: error.message, retryable: false };
  }
  if (error.status === 503) {
    return {
      title: "The model is temporarily unavailable",
      body: "The API is running but the model isn't loaded right now. Please try again shortly.",
      retryable: true,
    };
  }
  return {
    title: "Something went wrong",
    body: "The API returned an unexpected error. Please try again.",
    retryable: true,
  };
}
