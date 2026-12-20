# SpamShield

A full-stack, privacy-first SMS spam classification application built with a calibrated scikit-learn ML pipeline, **FastAPI**, **Neon PostgreSQL**, and a statically exported **Next.js** frontend.

**Live demo: [spamshield-web.onrender.com](https://spamshield-web.onrender.com)** · API: [spamshield-api-gnc1.onrender.com/health](https://spamshield-api-gnc1.onrender.com/health)

> Runs on free tiers: after about 15 idle minutes the API sleeps, so the first analysis can take up to a minute while it wakes. The rest of the page works immediately.

![SpamShield analysing a message: verdict, calibrated score against the 0.42 threshold, and the words that moved it](docs/screenshots/prediction-result.png)

<table>
  <tr>
    <td width="68%"><img src="docs/screenshots/model-performance.png" alt="Held-out test metrics, confusion matrix and real misclassified messages"></td>
    <td><img src="docs/screenshots/home-mobile.png" alt="SpamShield on a phone"></td>
  </tr>
</table>

*Screenshots of the production static build running against the local API.*

## Highlights

- **Leak-free ML redevelopment (v1 → v2):** Replaced a legacy Colab Word2Vec + Random Forest prototype (`0.8392` Spam F1, `9.51 MB` artifacts, pre-split data leakage, sklearn `1.2.2` pickle incompatibility) with a **calibrated word + character TF-IDF LinearSVC** pipeline (`516.8 KB`, **18.8× smaller**, CPU-only).
- **Privacy-first telemetry:** Logs only non-sensitive metadata (`prediction_id`, timestamp, label, calibrated score, latency, message length, model version) and optional user correction feedback to **Neon PostgreSQL**. **Raw message text, URLs, phones, emails, and IP addresses are never stored or logged.**
- **Zero-disruption static deployment:** Next.js App Router compiles to a pure static bundle (`output: 'export'`) hosted on **Render Static Site**, talking over strictly CORS-scoped HTTPS to **FastAPI** on **Render Free Web Service** (`512 MB RAM`, `0.1 vCPU`).
- **A site that shows its working:** paste a message to get a verdict, a calibrated score on a scale against the 0.42 threshold, the words that pushed it either way, and a one-click "was this right?" correction. Every metric on the page comes from the real held-out evaluation, including the errors and the cases the model gets wrong.
- **Graceful DB degradation:** If Neon PostgreSQL is temporarily unavailable or unconfigured, `POST /api/predict` still returns a valid spam classification (`logged: false, prediction_id: null`), while `/health` intentionally skips DB queries so Neon Free scales to zero and preserves its `100 CU-hours/month` quota.

## Verified Holdout Test Results (`n = 1,028`, Threshold `0.420`)

| Metric | Legacy v1 *(reported, leaked)* | SpamShield v2 *(untouched test)* |
| --- | ---: | ---: |
| **Accuracy** | `0.9597` | **`0.9864`** |
| **Spam Precision** | `0.8770` | **`0.9911`** (`1` FP out of `904` ham) |
| **Spam Recall** | `0.8045` | **`0.8952`** (`111 / 124` spam caught) |
| **Spam F1** | `0.8392` | **`0.9407`** |
| **Macro F1** | `0.9081` | **`0.9665`** |
| **PR-AUC / ROC-AUC** | *Not reported* | **`0.9817` / `0.9928`** |
| **Brier Score (calibration)** | *Not reported* | **`0.0101`** |
| **Artifact Size** | `9.51 MB` | **`516.8 KB`** |
| **Local CPU Latency (i5 3rd Gen)** | *Not reported* | **`5.78 ms` median / `6.93 ms` p95** (model only; ~9 ms per API call with explanations) |

## Repository Structure

```text
spamshield/
├── src/spamshield/       # Modular ML package (preprocessing, data, training, inference)
├── artifacts/            # Production pipeline (516.8 KB joblib) + metadata + SHA-256
├── data/                 # Clean UTF-8 UCI SMSSpamCollection + preserved legacy spam.csv
├── backend/              # FastAPI API, SQLAlchemy 2.x ORM, Alembic migrations, API/DB/failure tests
├── frontend/             # Next.js App Router + React + TypeScript + Tailwind (static export) + Vitest
├── tests/                # ML unit, edge-case and real-inference tests
├── docs/                 # Architecture, model card, API, DB, dev & Render deployment docs
├── legacy/               # Preserved v1 Streamlit app, notebook, and model artifacts
└── render.yaml           # Render Blueprint (Web Service + Static Site)
```

## Quick Start (Local)

### Backend + ML (Python 3.12)
```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
pip install -e . --no-deps
Copy-Item backend\.env.example backend\.env   # then set DATABASE_URL=sqlite:///./local-dev.db
alembic -c backend/alembic.ini upgrade head
uvicorn backend.app.main:app --reload --port 8000
```

### Frontend (Node 20.9+)
```powershell
cd frontend
Copy-Item .env.example .env.local
npm install
npm run dev
```

Open `http://localhost:3000`.

### Checks
```powershell
pytest                       # ML, API, DB and failure-mode tests (Postgres test is opt-in)
ruff check src tests backend
cd frontend; npm run check   # typecheck, lint, Vitest, static export build
```

See [docs/development.md](docs/development.md) for database modes, testing the real static export, and the optional Postgres test.

## Deployment

| Part | Where | How |
| --- | --- | --- |
| Frontend | Render Static Site | `npm ci && npm run build` → publishes `frontend/out` |
| API | Render Free Web Service (Python 3.12.10, Oregon) | `pip install -r requirements.txt && pip install --no-deps .`, then Uvicorn on `$PORT` |
| Database | Neon PostgreSQL (free, AWS us-west-2) | pooled URL for the API, direct URL for Alembic migrations |

Both services are defined in [`render.yaml`](render.yaml) and redeploy automatically when relevant files change on `master`. The production database is migrated to `0001_initial_schema`. To deploy your own copy, follow [docs/deployment-render.md](docs/deployment-render.md).

## Documentation

- [Architecture](docs/architecture.md)
- [Model Card & Error Analysis](docs/model-card.md)
- [API Reference](docs/api.md)
- [Database Schema & Migrations](docs/database.md)
- [Local Development Guide](docs/development.md)
- [Render + Neon Deployment Guide](docs/deployment-render.md)
- [Phase 2 ML Redevelopment Report](docs/phase2_ml_report.md)

## Dataset Attribution

Uses the **UCI SMS Spam Collection** — Almeida, T. A., Gómez Hidalgo, J. M., & Yamakami, A. (2011), *Contributions to the study of SMS spam filtering: new collection and results*, DocEng '11. Licensed under **CC BY 4.0**.

## Author

Built by [Ali Raza](https://github.com/razanaqvi14).
