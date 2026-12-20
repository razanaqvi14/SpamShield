> **Historical document (Phase 2.5 plan).** It records the stack decision made before Phase 3. Some file names and details it mentions were changed during implementation. For the current system see [architecture.md](architecture.md), [api.md](api.md), [database.md](database.md) and [deployment-render.md](deployment-render.md).

# SpamShield — Architecture Specification (Phase 2.5 Update)

> **Status:** Authoritative architecture overriding Phase 1 frontend, database, API-path, and single-service deployment decisions.  
> **Scope Guard:** Phase 2 ML package (`src/spamshield/`), trained artifacts (`artifacts/`), dataset (`data/`), evaluation outputs (`docs/evaluation/`, `docs/figures/`), and ML tests (`tests/`) remain untouched and preserved.

---

## 1. Authoritative Technology Stack

| Layer | Technology | Hosting / Role |
| --- | --- | --- |
| **Frontend** | Next.js (App Router, `output: 'export'`), React, TypeScript, Tailwind CSS | **Render Static Site** (`publish: frontend/out`) — pure static client SPA; no API routes, Server Actions, or SSR. |
| **Backend API** | Python `3.12.10`, FastAPI, Uvicorn, Pydantic v2, `pydantic-settings` | **Render Free Web Service** (`512 MB RAM`, `0.1 vCPU`, single worker) — serves inference, API, CORS, and DB operations. |
| **ML Pipeline** | Existing Phase 2 `spamshield` package (`scikit-learn 1.10.0`, `joblib`, `numpy`, `scipy`) | Embedded in FastAPI backend; loads `artifacts/spamshield_pipeline.joblib` (`516.82 KB`) at startup. Zero NLTK/Gensim/GPU. |
| **Database** | **Neon PostgreSQL (Free)**, SQLAlchemy 2.x, Alembic, `psycopg[binary]` (v3) | Privacy-conscious metadata logging & optional user correction feedback (no raw SMS text stored). |

**Local Tooling Verified:** Python `3.12.10` (`.venv`), Node.js `v24.12.0`, npm `11.6.2`.

---

## 2. System Topology

```text
┌─────────────────────────────┐        HTTPS (JSON + CORS)        ┌─────────────────────────────────┐
│  Render Static Site         │ ────────────────────────────────► │  Render Free Web Service        │
│  Next.js Static Export      │ ◄──────────────────────────────── │  FastAPI + Uvicorn (1 worker)   │
│  (NEXT_PUBLIC_API_BASE_URL) │     prediction_id, score, etc.    │  • Loads 516 KB .joblib once    │
└─────────────────────────────┘                                   │  • Strictly scoped CORS         │
                                                                  └───────────────┬─────────────────┘
                                                                                  │ psycopg3 + SSL
                                                                                  │ (pool_pre_ping)
                                                                                  ▼
                                                                  ┌─────────────────────────────────┐
                                                                  │  Neon Free PostgreSQL           │
                                                                  │  • 1 GB storage, 100 CU-hr/mo   │
                                                                  │  • Auto-suspends after 5m idle  │
                                                                  │  • prediction_events            │
                                                                  │  • prediction_feedback          │
                                                                  └─────────────────────────────────┘
```

### Critical Free-Tier Operational Constraints (Verified Docs)
1. **Neon `100 CU-hours/month` vs. Health Checks:** Neon Free suspends computes after 5 minutes of inactivity. At `0.25 CU` minimum active compute, continuous DB polling (`SELECT 1` from Render's health probe) would consume **`~182.5 CU-hours/month`** and exhaust the free quota mid-month.
   - **Mitigation:** `GET /health` (Render probe) checks **ML model readiness only** and makes **zero DB queries**. Live DB connectivity is checked explicitly via **`GET /health/ready`** (on-demand / post-deploy / UI status check).
2. **Render Free `512 MB RAM`:** Combined FastAPI + SQLAlchemy + `psycopg[binary]` + scikit-learn + `516 KB` pipeline targets **`~130–200 MB` RSS** with `--workers 1`, leaving `> 300 MB` headroom.
3. **Render Python Default:** Render defaults new services to Python `3.14.10` (as of Nov 3, 2026); pin `PYTHON_VERSION=3.12.10` in `render.yaml` and `.python-version`.
4. **Cold Starts & Auto-Resume:** Render Free spins down after 15m idle (~1 min wake-up); Neon Free resumes in hundreds of milliseconds. Frontend must render friendly waking-up states and timeout handling.
5. **Migration Safety:** Do **not** run `alembic upgrade head && uvicorn ...` in Render's `startCommand` (a transient Neon outage would block the core spam detector from booting). Run Alembic migrations as an explicit deploy/CLI step (`alembic -c backend/alembic.ini upgrade head`), while FastAPI boots cleanly regardless of DB state.

---

## 3. Target Monorepo Structure (Zero Disruption to Phase 2)

Keeping `src/spamshield/` and `artifacts/` at the repository root avoids moving or breaking any verified Phase 2 file, path, or test.

```text
spamshield/
├── .gitignore
├── .python-version                     # 3.12.10
├── pyproject.toml                      # Phase 2 ML package metadata + Ruff/Pytest config
├── requirements.txt                    # Slim production backend deps (ML + FastAPI + SQLAlchemy + psycopg)
├── requirements-dev.txt                # Adds pandas, matplotlib, seaborn, pytest, httpx, ruff
├── render.yaml                         # Blueprint: Render Free Web Service + Render Static Site
├── README.md                           # Final recruiter-ready overview (Phase 4)
│
├── src/spamshield/                     # [PRESERVED Phase 2] Pure ML package (no FastAPI/DB imports)
├── artifacts/                          # [PRESERVED Phase 2] 516 KB pipeline + metadata + config
├── data/                               # [PRESERVED Phase 2] UCI SMSSpamCollection + legacy spam.csv
├── legacy/                             # [PRESERVED Phase 2] Original v1 Streamlit/notebook/models
├── docs/                               # Reports, architecture spec, evaluation JSONs, figures
├── tests/                              # [PRESERVED Phase 2] 32 ML unit/edge-case tests
│
├── backend/                            # [NEW Phase 3] FastAPI + Neon PostgreSQL layer
│   ├── .env.example                    # DATABASE_URL, FRONTEND_ORIGIN, etc. (no secrets)
│   ├── alembic.ini
│   ├── alembic/
│   │   ├── env.py                      # Reads DATABASE_URL_UNPOOLED / DATABASE_URL cleanly
│   │   └── versions/
│   │       └── 0001_initial_schema.py  # prediction_events & prediction_feedback
│   ├── app/
│   │   ├── __init__.py
│   │   ├── main.py                     # FastAPI app, lifespan ML load, strict CORS, error handlers
│   │   ├── settings.py                 # Pydantic BaseSettings env loader & URL normalization
│   │   ├── db.py                       # SQLAlchemy 2.x engine, pool_pre_ping, SessionLocal
│   │   ├── models.py                   # Declarative ORM models (prediction_events, feedback)
│   │   ├── schemas.py                  # Pydantic v2 request/response schemas
│   │   └── routers/
│   │       ├── health.py               # GET /, GET /health, GET /health/ready
│   │       ├── predict.py              # POST /api/predict, GET /api/model-info
│   │       └── feedback.py             # POST /api/feedback, GET /api/stats
│   └── tests/
│       ├── test_api.py                 # Contract, CORS, validation, DB-failure degradation tests
│       └── test_db.py                  # Schema constraints, unique feedback, stats aggregation (SQLite)
│
└── frontend/                           # [NEW Phase 3] Next.js App Router (Static Export)
    ├── .env.example                    # NEXT_PUBLIC_API_BASE_URL (no DB credentials ever)
    ├── next.config.ts                  # output: 'export', trailingSlash: true, images: { unoptimized: true }
    ├── package.json
    ├── tsconfig.json
    ├── postcss.config.mjs
    └── src/
        ├── app/
        │   ├── layout.tsx              # Fonts, metadata, theme shell
        │   ├── globals.css             # Tailwind CSS v4 + design tokens
        │   ├── page.tsx                # Main detector workspace + feedback + live stats
        │   └── model/page.tsx          # Dedicated model card, CV comparison, error analysis
        ├── components/                 # Custom UI components (Detector, ProbabilityGauge, SignalTags, etc.)
        └── lib/
            ├── api.ts                  # Typed HTTPS client calling NEXT_PUBLIC_API_BASE_URL
            └── types.ts                # Shared TS interfaces matching FastAPI Pydantic schemas
```

---

## 4. Database Schema (Neon PostgreSQL, Privacy-First)

**Privacy Guarantee:** Raw SMS content, normalized message text, extracted phone numbers/URLs/emails, IP addresses, user agents, and personal identifiers are **never persisted**.

### `prediction_events`
| Column | Type | Constraints / Notes |
| --- | --- | --- |
| `id` | `UUID` | `PRIMARY KEY` (server-generated `uuid4`; prevents sequential ID enumeration) |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT now()`, indexed |
| `predicted_label` | `VARCHAR(10)` | `NOT NULL`, `CHECK (predicted_label IN ('ham', 'spam'))` |
| `spam_score` | `DOUBLE PRECISION` | `NULL`, `CHECK (spam_score IS NULL OR (spam_score >= 0.0 AND spam_score <= 1.0))` |
| `decision_threshold` | `DOUBLE PRECISION` | `NULL` (threshold active at prediction time) |
| `confidence_tier` | `VARCHAR(16)` | `NULL` (`high` / `medium` / `low`) |
| `model_name` | `VARCHAR(100)` | `NOT NULL` |
| `model_version` | `VARCHAR(32)` | `NOT NULL`, indexed |
| `processing_time_ms` | `DOUBLE PRECISION` | `NOT NULL`, `CHECK (processing_time_ms >= 0.0)` |
| `message_length` | `INTEGER` | `NOT NULL`, `CHECK (message_length >= 0)` |
| `was_truncated` | `BOOLEAN` | `NOT NULL DEFAULT false` |

### `prediction_feedback`
| Column | Type | Constraints / Notes |
| --- | --- | --- |
| `id` | `UUID` | `PRIMARY KEY` |
| `prediction_id` | `UUID` | `NOT NULL UNIQUE REFERENCES prediction_events(id) ON DELETE CASCADE` (one feedback row per prediction) |
| `corrected_label` | `VARCHAR(10)` | `NOT NULL`, `CHECK (corrected_label IN ('ham', 'spam'))` |
| `agrees_with_prediction` | `BOOLEAN` | `NOT NULL` (computed server-side against `prediction_events.predicted_label`) |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT now()`, indexed |

**Evaluation Separation:** Production usage & feedback statistics returned by `GET /api/stats` are strictly labeled as **unverified user-submitted production telemetry**, completely separate from official Phase 2 CV/holdout metrics returned by `GET /api/model-info`.

### SQLAlchemy 2.x + Neon Driver Configuration
- Normalize incoming URL schemes safely in `backend/app/settings.py`:
  - `postgres://...` → `postgresql+psycopg://...`
  - `postgresql://...` → `postgresql+psycopg://...`
- Preserve Neon TLS query parameters (`sslmode=require`, `channel_binding=require`).
- Pool settings for serverless Postgres + 512 MB RAM: `pool_size=2`, `max_overflow=3`, `pool_pre_ping=True`, `pool_recycle=240`, `connect_timeout=5`.
- Alembic reads `DATABASE_URL_UNPOOLED` first (direct connection), falling back to `DATABASE_URL`.

---

## 5. API Contract

| Method | Path | Purpose | DB Failure Behavior |
| --- | --- | --- | --- |
| `GET` | `/` | Service banner, version, doc links | No DB call |
| `GET` | `/health` | Render liveness probe (ML model loaded status; **no DB query** to preserve Neon CU-hours) | `200` if model loaded, `503` if model missing |
| `GET` | `/health/ready` | Explicit DB + ML readiness check (`SELECT 1`, short timeout) | `503` with `database.reachable: false` |
| `GET` | `/api/model-info` | Official Phase 2 metadata, metrics, artifact info (from `model_metadata.json`) | No DB call |
| `POST` | `/api/predict` | Runs ML inference, logs metadata to `prediction_events`, returns `prediction_id` + `logged` | **Graceful degradation:** returns `200` with valid prediction, `prediction_id: null`, `logged: false` |
| `POST` | `/api/feedback` | Persists user correction linked to `prediction_id` (`404` unknown ID, `409` duplicate feedback) | Returns `503 Service Unavailable` with clear error JSON |
| `GET` | `/api/stats` | Aggregate non-PII production counts (total predictions, spam/ham split, avg latency, model breakdown, feedback agreement/disagreement counts) | Returns `503 Service Unavailable` with clear error JSON |

---

## 6. Environment Variables

### Backend (`backend/.env.example`)
- `DATABASE_URL` — Neon pooled/standard PostgreSQL URI (secret, backend only)
- `DATABASE_URL_UNPOOLED` — Optional direct Neon URI for Alembic migrations
- `FRONTEND_ORIGIN` — Comma-separated allowed CORS origins (e.g., `http://localhost:3000,https://spamshield-web.onrender.com`; never `*` in production)
- `SPAMSHIELD_ARTIFACTS_DIR` — Optional override (defaults to `<repo>/artifacts`)
- `DB_CONNECT_TIMEOUT_SECONDS` — Default `5`
- `LOG_LEVEL` — Default `INFO`

### Frontend (`frontend/.env.example`)
- `NEXT_PUBLIC_API_BASE_URL` — HTTPS URL of FastAPI backend (baked at static build time; e.g., `http://localhost:8000` locally, `https://spamshield-api.onrender.com` on Render)

> **Security Rule:** `DATABASE_URL` and database credentials must never appear in `frontend/`, `NEXT_PUBLIC_*`, Git commits, or client responses.

---

## 7. Dependency Delta

### Production Backend (`requirements.txt` additions in Phase 3)
Keep existing ML runtime deps (`scikit-learn`, `numpy`, `scipy`, `joblib`) and add:
- `fastapi>=0.115,<1.0`
- `uvicorn[standard]>=0.32,<1.0`
- `pydantic>=2.9,<3.0`
- `pydantic-settings>=2.6,<3.0`
- `sqlalchemy>=2.0.35,<2.1`
- `alembic>=1.14,<2.0`
- `psycopg[binary]>=3.2,<4.0`

*(Dev additions in `requirements-dev.txt`: `httpx>=0.27,<1.0` for FastAPI `TestClient`.)*

### Frontend (`frontend/package.json` in Phase 3)
- `next` (App Router, `output: 'export'`), `react`, `react-dom`, `typescript`, `tailwindcss`, `@tailwindcss/postcss`, `lucide-react` (lightweight crisp icons), `eslint`.

---

## 8. Conflicts Resolved vs. Earlier Plans

| Area | Phase 1 / 2 Draft | Phase 2.5 Authoritative Decision |
| --- | --- | --- |
| **Deployment Topology** | Single Render Web Service | **2 Render services** (Static Site + Free Web Service) + **Neon Free PostgreSQL** |
| **Frontend Stack** | Vanilla HTML/CSS/JS in `static/` | **Next.js (App Router, static export) + React + TypeScript + Tailwind CSS** in `frontend/` |
| **Database** | None | **Neon PostgreSQL + SQLAlchemy 2.x + Alembic + `psycopg[binary]`** |
| **API Endpoints** | `/api/v1/predict`, `/api/v1/model-info` | `/`, `/health`, `/health/ready`, `/api/model-info`, `/api/predict`, `/api/feedback`, `/api/stats` |
| **CORS** | Not needed (same-origin) | Strict allowlist via `FRONTEND_ORIGIN` |
| **Production Deps** | ML-only | ML + FastAPI + SQLAlchemy 2.x + Alembic + `psycopg[binary]` |

---

## 9. Revised Phase 3 Implementation Plan

1. **Cleanup & Config:** Remove empty `docs/evaluation/.probe`, update `requirements.txt` / `requirements-dev.txt`, add `backend/.env.example` and `frontend/.env.example`.
2. **Backend Core (`backend/app/`):** Implement `settings.py`, `db.py`, `models.py`, `schemas.py`, `main.py` (lifespan ML load + strict CORS + structured error handlers), and routers (`health.py`, `predict.py`, `feedback.py`).
3. **Alembic Migrations (`backend/alembic/`):** Configure `env.py` with URL normalization and create initial migration `0001_initial_schema.py` creating `prediction_events` and `prediction_feedback` with all check/unique/FK/index constraints.
4. **Backend Tests (`backend/tests/`):** Verify all endpoints, CORS headers, validation errors, graceful DB-failure degradation on `/api/predict`, `503` on `/api/feedback` & `/api/stats` when DB is unavailable, duplicate feedback `409`, unknown ID `404`, and `no raw message text` persistence.
5. **Frontend (`frontend/`):** Scaffold Next.js App Router (`output: 'export'`, `trailingSlash: true`, `images: { unoptimized: true }`), build polished detector UI, probability gauge, lexical/structural signal chips, feedback control (`prediction_id`-linked, disabled when `logged === false`), cold-start aware status UX, live aggregate stats panel (explicitly labeled as unverified telemetry), and dedicated `/model` page rendering official Phase 2 evaluation metrics.
6. **Verify Both Sides:** Run `pytest` (all 32 Phase 2 tests + new backend tests), `ruff check` / `ruff format`, `npm run lint`, `npm run build` (confirm static export generates `frontend/out/` cleanly with zero server routes).
7. **Deployment Blueprint (`render.yaml`):** Draft ready-to-deploy blueprint for Phase 4 (`spamshield-api` Web Service + `spamshield-web` Static Site).
