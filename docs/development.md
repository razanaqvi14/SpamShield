# Local Development Guide

Everything runs on a CPU-only Windows laptop. No GPU, Docker or cloud account is needed for day-to-day work.

## Prerequisites

- Python `3.12` (production pins `3.12.10`)
- Node.js `20.9+` and npm (developed on Node 24)
- Optional: a Neon PostgreSQL **branch** for Postgres-specific testing. Local development uses SQLite by default.

## 1. Backend

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
pip install -e . --no-deps          # makes `import spamshield` work from anywhere
Copy-Item backend\.env.example backend\.env
```

Pick a database mode in `backend/.env`:

| Mode | `DATABASE_URL` | Behaviour |
| --- | --- | --- |
| Inference only | *(blank)* | Predictions work (`logged: false`); feedback and stats return `503`. |
| Local SQLite (recommended) | `sqlite:///./local-dev.db` | Full app. The file is gitignored. |
| Neon branch | pooled Neon URL | Production-like. Use a dev branch, never the production database. |

Apply migrations (SQLite or Postgres):

```powershell
alembic -c backend/alembic.ini upgrade head
```

Start the API:

```powershell
uvicorn backend.app.main:app --reload --port 8000
```

`http://localhost:8000/docs` serves the OpenAPI UI.

## 2. Frontend

```powershell
cd frontend
Copy-Item .env.example .env.local     # NEXT_PUBLIC_API_BASE_URL=http://localhost:8000
npm install
npm run dev
```

Open `http://localhost:3000`. CORS allows `localhost:3000` and `127.0.0.1:3000` by default (`FRONTEND_ORIGIN`).

### Testing the real static export

`npm run dev` is not what ships. To check the production bundle:

```powershell
cd frontend
$env:NEXT_PUBLIC_API_BASE_URL = "http://localhost:8000"; npm run build
python -m http.server 3000 --bind 127.0.0.1 --directory out
```

`.claude/launch.json` defines the same two processes (`api` with a SQLite database, `web-static` serving `frontend/out`) for the Claude desktop preview.

## 3. Tests and checks

```powershell
# ML + API + DB + Alembic (isolated temporary SQLite, never touches Neon)
pytest
ruff check src tests backend
ruff format --check src tests backend

# Frontend: typecheck, lint, unit/component tests (Vitest + Testing Library), static build
cd frontend
npm run check
```

| Suite | Location | Covers |
| --- | --- | --- |
| ML | `tests/` | data hygiene, preprocessing, artifact checksum, real inference, explanations |
| API | `backend/tests/test_api.py` | endpoint contracts, privacy (no message text in DB) |
| Failure modes | `backend/tests/test_api_failures.py` | validation, DB outage, commit failure, missing model, 500s, log privacy, CORS config, stats cache |
| Database | `backend/tests/test_db.py` | constraints, cascade, Alembic upgrade/downgrade, `alembic check` drift detection |
| Postgres (optional) | `backend/tests/test_postgres_integration.py` | real Postgres round trip; skipped unless `SPAMSHIELD_TEST_DATABASE_URL` is set |
| Frontend | `frontend/src/**/__tests__/` | API client errors/timeouts, detector flow, feedback, cold start, charts, metric snapshots vs. artifacts |

### Optional Postgres integration test

Point it at a **disposable** database. A separate Neon branch is ideal. The test migrates up and down, and it refuses to run if the URL matches `DATABASE_URL` or `DATABASE_URL_UNPOOLED`.

```powershell
$env:SPAMSHIELD_TEST_DATABASE_URL = "postgresql://...neon-dev-branch.../spamshield?sslmode=require"
pytest backend/tests/test_postgres_integration.py
```

## 4. Updating the model

If you retrain (see `docs/phase2_ml_report.md`), copy the new evaluation files into `frontend/src/data/`. `dataIntegrity.test.ts` fails until the snapshots match `artifacts/model_metadata.json` and `docs/evaluation/*.json` again.

```powershell
Copy-Item artifacts\model_metadata.json frontend\src\data\
Copy-Item docs\evaluation\cv_results.json, docs\evaluation\test_evaluation.json, docs\evaluation\threshold_curve.json frontend\src\data\
```
