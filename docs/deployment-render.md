# Deployment Guide: Render + Neon PostgreSQL

SpamShield deploys as **two free Render services** and **one free Neon PostgreSQL database**, using the [render.yaml](../render.yaml) Blueprint.

> **Status:** deployed. The site is at https://spamshield-web.onrender.com and the API at https://spamshield-api-gnc1.onrender.com (Render added the `-gnc1` suffix to the service name). Neon is migrated to `0001_initial_schema`. These steps are how it was set up, and how to deploy your own copy.

## Step 1: Provision Neon PostgreSQL

1. Create a Neon project (Postgres 17) in **AWS US West 2 (Oregon)**. `render.yaml` pins the API to Render's `oregon` region, and keeping the two together keeps database round trips short. Use the default `neondb` database or create `spamshield`.
2. Copy both connection strings from **Connect**:
   - the **pooled** URL (host contains `-pooler`). This becomes the API's `DATABASE_URL`.
   - the **direct** URL. This becomes `DATABASE_URL_UNPOOLED`, used only for migrations.
   Keep `sslmode=require&channel_binding=require` on both.
3. Optionally create a `dev` branch for the Postgres integration test. Never run tests against `main`.

## Step 2: Apply migrations (manual, one-time per schema change)

Render Free has no pre-deploy command, so run migrations from your machine before the API takes traffic:

```powershell
$env:DATABASE_URL_UNPOOLED = "postgresql://USER:PASSWORD@ep-xxx.region.aws.neon.tech/spamshield?sslmode=require&channel_binding=require"
alembic -c backend/alembic.ini upgrade head
alembic -c backend/alembic.ini current      # expect: 0001_initial_schema (head)
Remove-Item Env:DATABASE_URL_UNPOOLED
```

The API never creates tables itself. Until this step is done, predictions still work but are not logged, and `/health/ready`, feedback and stats report the database as unavailable.

## Step 3: Create the services from the Blueprint

Render deploys from GitHub, so the code must be pushed first. In Render, choose **New → Blueprint**, connect the `SpamShield` repository and branch, and Render reads `render.yaml`.

Render asks for the three `sync: false` values **only during this first Blueprint creation**. Later Blueprint syncs ignore them, so after that you change them under each service's **Environment** tab. Render URLs follow the service name (`https://<name>.onrender.com`). If a name is taken, Render adds a suffix. Enter the expected URLs now and correct them afterwards if needed:

| Prompted variable | Value |
| --- | --- |
| `DATABASE_URL` (spamshield-api) | Neon **pooled** connection string |
| `FRONTEND_ORIGIN` (spamshield-api) | `https://spamshield-web.onrender.com` |
| `NEXT_PUBLIC_API_BASE_URL` (spamshield-web) | `https://spamshield-api.onrender.com` |

### `spamshield-api` (Free Web Service)

| Setting | Value |
| --- | --- |
| Build | `pip install -r requirements.txt && pip install --no-deps .` |
| Start | `uvicorn backend.app.main:app --host 0.0.0.0 --port $PORT --workers 1` |
| Health check | `/health` (never queries the DB, so Neon can scale to zero) |
| `PYTHON_VERSION` | `3.12.10` |
| `ENVIRONMENT` | `production` (startup fails if CORS is `*`) |
| `OMP_NUM_THREADS`, `OPENBLAS_NUM_THREADS` | `1` (the instance has 0.1 CPU; extra threads only cost memory) |
| `DATABASE_URL` | Neon **pooled** URL (secret) |
| `FRONTEND_ORIGIN` | exact static-site origin, e.g. `https://spamshield-web.onrender.com` |

The second build step installs the local `spamshield` ML package, which the pickled pipeline needs at load time. The service reads the model from the repository's `artifacts/` directory, so no model download happens at runtime.

### `spamshield-web` (Static Site)

| Setting | Value |
| --- | --- |
| Root directory | `frontend` |
| Build | `npm ci && npm run build` |
| Publish directory | `out` |
| `NEXT_PUBLIC_API_BASE_URL` | the API's public URL, e.g. `https://spamshield-api.onrender.com` (no trailing slash) |

`NEXT_PUBLIC_API_BASE_URL` is compiled into the JavaScript at build time. If you change it, trigger **Manual Deploy → Clear build cache & deploy**. On Render the build **fails on purpose** if this variable is missing or not `https://`, so a misconfigured site never ships pointing at localhost. Do not put any secret in frontend variables.

If either service ended up with a different URL than you entered, fix `FRONTEND_ORIGIN` on the API (it restarts automatically) and `NEXT_PUBLIC_API_BASE_URL` on the static site (then rebuild).

## Step 4: Verify the deployment

```powershell
curl.exe -s https://<api>/health          # 200, model.loaded true, database.checked false
curl.exe -s https://<api>/health/ready    # 200, database.reachable true (wakes Neon)
curl.exe -s -X POST https://<api>/api/predict -H "Content-Type: application/json" -d '{\"message\": \"Free entry! Text WIN to 80086\"}'
```

Then open the static site:

1. The header shows **API online**. If it shows *Waking up*, the free API is cold-starting; this can take up to a minute.
2. Analyse an example. A verdict, score scale and evidence appear.
3. Submit feedback. You should see *Thanks, recorded.*
4. Scroll to *Live usage*. The counts include your prediction. They may lag by up to 30 s because of the stats cache.
5. In the browser dev tools, confirm requests go to the API origin and there are no CORS errors.

## Free-tier behaviour

- **Render Free Web Service:** 512 MB RAM and a shared CPU (the API measured about 155 MB after loading the model and serving 300 predictions locally). 750 free instance-hours per month per workspace; a sleeping service uses none. It spins down after 15 minutes idle, and the first request afterwards takes roughly 30–60 s. The frontend shows a *waking up* notice with elapsed time, and the predict request allows 75 s before timing out with a retry option. The model loads and runs one warm-up prediction at startup. Steady-state server inference is about 6 ms for the model plus a few ms for explanations.
- **Neon Free:** compute auto-suspends when idle. `/health` deliberately avoids the database, and `/api/stats` is cached for 30 s, so health checks and page views don't keep it awake. Don't point uptime monitors at `/health/ready`.
- No keep-alive pinger is used or recommended: the site is designed around free-tier sleep, and the static pages never depend on the API being awake.
- Free web services have no shell and no pre-deploy command, which is why migrations run from your machine (Step 2).
- If Neon is unreachable, predictions still return `200` with `logged: false`. Feedback and stats return `503` and the UI explains why.
