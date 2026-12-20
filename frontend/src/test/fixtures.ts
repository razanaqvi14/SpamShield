import type { PredictResponse } from "@/lib/types";

export function makePrediction(overrides: Partial<PredictResponse> = {}): PredictResponse {
  return {
    prediction_id: "8f14e45f-ceea-467a-9575-3a2d1f3c8e10",
    logged: true,
    label: "spam",
    display_label: "SPAM",
    is_spam: true,
    spam_probability: 0.998,
    ham_probability: 0.002,
    threshold: 0.42,
    confidence_tier: "high",
    probability_calibrated: true,
    processing_time_ms: 6.2,
    message_length: 120,
    truncated: false,
    model_name: "tfidf_word_char_linearsvc_cal",
    model_version: "2.0.0",
    signals: [{ signal: "phone_or_shortcode", label: "Contains phone number or shortcode" }],
    top_terms: [
      { feature: "phonetoken", direction: "spam", weight: 0.18 },
      { feature: "hey", direction: "ham", weight: -0.04 },
    ],
    ...overrides,
  };
}

export function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}
