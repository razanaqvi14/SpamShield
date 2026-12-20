# SpamShield API Reference

Base URL: `http://localhost:8000` (local) or your Render Web Service HTTPS URL. Interactive OpenAPI docs are served at `/docs`.

All error responses share one shape:

```json
{ "detail": "Human-readable reason, never internals.", "error_code": "VALIDATION_ERROR" }
```

`error_code` is `VALIDATION_ERROR` (422), `HTTP_<status>` (404, 409, 503 …) or `INTERNAL_ERROR` (500).

## Endpoints

### `GET /`
Lightweight service banner (no database query).

### `GET /health`
Render liveness probe checking ML model readiness only. **Does not query PostgreSQL** so Neon Free computes can scale to zero.
- `200 OK`: model loaded (`status: "ok"`).
- `503 Service Unavailable`: model artifacts failed to load (`status: "unavailable"`).

### `GET /health/ready`
Explicit readiness check verifying both ML model loading and live PostgreSQL connectivity (`SELECT 1`, short timeout).
- `200 OK`: model loaded and DB reachable (`status: "ok"`).
- `503 Service Unavailable`: DB unreachable (`status: "degraded"`) or model missing (`status: "unavailable"`).

### `GET /api/model-info`
Returns verified offline Phase 2 metadata, decision threshold, holdout metrics, CV leaderboard, legacy v1 reported baseline, dependency versions, and error counts. No DB query. (The website bundles the same data at build time and does not call this endpoint.)

### `POST /api/predict`
Classifies a text message and logs non-sensitive metadata (if DB is configured and reachable). **Raw message text is never logged or persisted.**

**Request:**
```json
{ "message": "URGENT! Call 08001234567 to claim your £1000 FREE prize!" }
```
**Response (`200 OK`):**
```json
{
  "prediction_id": "550e8400-e29b-41d4-a716-446655440000",
  "logged": true,
  "label": "spam",
  "display_label": "SPAM",
  "is_spam": true,
  "spam_probability": 0.999984,
  "ham_probability": 0.000016,
  "threshold": 0.42,
  "confidence_tier": "high",
  "probability_calibrated": true,
  "processing_time_ms": 5.8,
  "message_length": 58,
  "truncated": false,
  "model_name": "tfidf_word_char_linearsvc_cal",
  "model_version": "2.0.0",
  "signals": [{ "signal": "currency_detected", "label": "Mentions currency or pricing" }],
  "top_terms": [{ "feature": "moneytoken", "direction": "spam", "weight": 0.42 }]
}
```
- **Graceful DB degradation:** If DB logging fails, still returns `200 OK` with `prediction_id: null` and `logged: false`.
- **Validation error (`422`):** missing or empty `message`, whitespace-only input, or more than 20,000 characters.
- **Truncation:** inputs longer than 5,000 characters are scored on the first 5,000 (`truncated: true`; `message_length` is the original length).
- **`top_terms`:** up to five word-level contributions (TF-IDF value × averaged LinearSVC coefficient). Positive weights push towards spam. Character n-grams also affect the score but are not listed.
- **`signals`:** structural flags (link, email, phone/shortcode, currency, repeated exclamation marks, heavy capitals or digits) shown for context only; they do not decide the verdict.
- `503` if the model artifacts failed to load.

### `POST /api/feedback`
Submits optional user correction linked to a logged `prediction_id`.
- **Request:** `{ "prediction_id": "<uuid>", "corrected_label": "ham" | "spam" }`
- `201 Created`: feedback stored with server-computed `agrees_with_prediction`.
- `404 Not Found`: unknown `prediction_id`.
- `409 Conflict`: feedback already exists for that `prediction_id`.
- `503 Service Unavailable`: database unconfigured or temporarily unreachable.
- Responses are cached in memory for `STATS_CACHE_TTL_SECONDS` (default 30 s) and invalidated after each logged prediction or feedback, so page views don't keep Neon awake.

### `GET /api/stats`
Returns non-PII aggregate telemetry (total/spam/ham counts, average latency/length, model version breakdown, feedback agreement counts) with an explicit `data_disclaimer` separating unverified production signals from offline test metrics.
- `503 Service Unavailable`: database unconfigured or temporarily unreachable.
- Responses are cached in memory for `STATS_CACHE_TTL_SECONDS` (default 30 s) and invalidated after each logged prediction or feedback, so page views don't keep Neon awake.
