# SpamShield Architecture

The project is a monorepo with three parts: a static frontend, a stateless API and a serverless database. It is built for free hosting on **Render** and **Neon**, with CPU-only inference.

```text
Next.js static export (Render Static Site, frontend/out)
   │  bundled: verified evaluation snapshots (frontend/src/data/*.json)
   │  HTTPS JSON, credentials omitted, strict CORS (FRONTEND_ORIGIN)
   ▼
FastAPI + Uvicorn (Render Free Web Service, 1 worker)
   ├── backend/app/ml/adapter.py ── src/spamshield (model loaded + warmed once at startup)
   └── backend/app/database/     ── SQLAlchemy 2.x + psycopg3, SSL, small pool
            │
            ▼
Neon PostgreSQL (scales to zero when idle)
   ├── prediction_events     (metadata only, never message text)
   └── prediction_feedback   (one optional correction per prediction)
```

## Request flow: `POST /api/predict`

1. The browser posts `{ message }`. The frontend caps input at 5,000 characters; the API accepts up to 20,000 and truncates to 5,000 before inference.
2. The adapter calls `SpamShieldPredictor.predict`. This runs normalisation, the TF-IDF FeatureUnion and calibrated LinearSVC, then thresholds at 0.42 and computes explanations.
3. The route tries to insert a `prediction_events` row. On any database error it rolls back, logs the exception class (never the text) and returns the prediction with `logged: false`.
4. The message text exists only in request memory. It is not logged, stored or echoed back.

## Layers

### ML package: `src/spamshield/`

- `preprocessing.py` holds the single normalisation path shared by training and inference: mojibake repair, HTML unescape, and `urltoken`, `phonetoken` and similar placeholders. It also produces the structural *signals* shown in the UI, which are informational only.
- `inference.py` is `SpamShieldPredictor`. Explanations are TF-IDF value × linear coefficient for word features (averaged over the calibration folds). The feature names and coefficients are resolved once per process.
- `serialization.py` verifies the artifact SHA-256 against `model_metadata.json` before unpickling.
- Training code lives in `training/`. It never runs in the API.

### API: `backend/app/`

| Module | Role |
| --- | --- |
| `main.py` | app factory, lifespan (model load + warm-up, DB engine, stats cache), CORS, uniform error JSON |
| `config.py` | `pydantic-settings`; Neon URL normalisation to `postgresql+psycopg://`; refuses `*` CORS in production |
| `ml/adapter.py` | wraps the ML package; reports load errors as `503` instead of crashing |
| `api/routes/` | `health`, `model_info`, `prediction`, `feedback`, `stats` |
| `api/schemas/` | Pydantic request/response models with length and label validation |
| `database/` | engine/session management, ORM models, repositories, 30 s TTL cache for `/api/stats` |

- **Liveness and readiness are separate.** `/health` checks only the model, so Render's health checks never wake Neon. `/health/ready` runs `SELECT 1`.
- **Neon specifics.** Pool size 2 plus overflow 3, `pool_pre_ping`, 240 s recycle, 5 s connect timeout, and `prepare_threshold=None` (required behind Neon's PgBouncer transaction pooler).
- **Errors.** Every error is `{ "detail": str, "error_code": str }`. Unhandled exceptions become a generic `500` with no internals.

### Frontend: `frontend/`

- Uses Next.js App Router with `output: 'export'`. It has no API routes, Server Actions, middleware, cookies or SSR.
- **Static evaluation content.** Every metric, chart and model description renders from JSON snapshots of the Phase 2 outputs bundled at build time. The page is complete and accurate while the free API is still waking up. `dataIntegrity.test.ts` fails if the snapshots drift from `artifacts/` and `docs/evaluation/`.
- **Live calls go through `src/lib/api.ts`:**
  - `/health` on load drives the status indicator (*checking*, *waking up*, *online*, *degraded*, *offline*);
  - `/api/predict`;
  - `/api/feedback`;
  - `/api/stats`, loaded lazily when the *Live usage* panel scrolls into view.
  `/api/model-info` exists for API consumers but the site doesn't need it.
- **Client behaviour.** Timeouts are handled with AbortController. A *slow* callback after 3.5 s drives the cold-start notice. Errors are typed (`network`, `timeout`, `http`, `invalid_response`), and requests can be cancelled.
- **Structure:**
  - `components/layout` (header, footer, status);
  - `detector` (form, examples, counter);
  - `results` (verdict, score scale, evidence, feedback);
  - `sections` (how it works, pipeline, performance charts, data, limitations, live usage);
  - `ui` (primitives).
- **Design.** "Paper and ink" editorial style: Newsreader serif headings, IBM Plex Sans and Mono, hairline rules, square corners. Red and green are reserved for spam and legitimate, and ochre only for the decision threshold. Chart series colours are validated for colour-vision deficiency.
- **Accessibility.**
  - A skip link and labelled form controls.
  - `aria-live` regions for results and the status indicator.
  - Keyboard-explorable threshold chart with a table alternative.
  - Visible focus rings and a `prefers-reduced-motion` handling.

## Privacy

Only these fields are stored: verdict, score, threshold, confidence tier, model name and version, processing time, message length, truncation flag and timestamp. The optional feedback label and agreement are also stored. No message text, IP addresses, user agents, cookies or accounts are stored. Tests assert that the message text never appears in the database or in logs.
