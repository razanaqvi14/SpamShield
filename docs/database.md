# Database Design (Neon PostgreSQL + SQLAlchemy 2.x + Alembic)

## Privacy Policy
By design, **no raw SMS text, normalized text, URLs, emails, phone numbers, IP addresses, user agents, or account identifiers are stored**.

## Tables (`backend/alembic/versions/0001_initial_schema.py`)

### `prediction_events`
| Column | Type | Constraints |
| --- | --- | --- |
| `id` | `UUID` | Primary Key (`uuid4`) |
| `created_at` | `TIMESTAMPTZ` | Not Null, Indexed |
| `predicted_label` | `VARCHAR(10)` | Not Null, Indexed, `IN ('ham', 'spam')` |
| `spam_score` | `DOUBLE PRECISION` | Nullable, `[0.0, 1.0]` |
| `decision_threshold` | `DOUBLE PRECISION` | Nullable, `(0.0, 1.0)` |
| `confidence_tier` | `VARCHAR(16)` | Nullable |
| `model_name` | `VARCHAR(100)` | Not Null |
| `model_version` | `VARCHAR(32)` | Not Null, Indexed |
| `processing_time_ms` | `DOUBLE PRECISION` | Not Null, `>= 0.0` |
| `message_length` | `INTEGER` | Not Null, `>= 0` |
| `was_truncated` | `BOOLEAN` | Not Null, Default `false` |

### `prediction_feedback`
| Column | Type | Constraints |
| --- | --- | --- |
| `id` | `UUID` | Primary Key (`uuid4`) |
| `prediction_id` | `UUID` | Not Null, **UNIQUE**, FK → `prediction_events.id` (`ON DELETE CASCADE`) |
| `corrected_label` | `VARCHAR(10)` | Not Null, `IN ('ham', 'spam')` |
| `agrees_with_prediction` | `BOOLEAN` | Not Null (computed server-side) |
| `created_at` | `TIMESTAMPTZ` | Not Null, Indexed |

## Connection Pooling & Neon SSL
- `backend/app/config.py` rewrites `postgres://` and `postgresql://` to `postgresql+psycopg://` while keeping `sslmode=require` and `channel_binding=require`.
- Pool tuned for Render Free (`512 MB RAM`) + Neon Free: `pool_size=2`, `max_overflow=3`, `pool_pre_ping=True`, `pool_recycle=240`, `connect_timeout=5`.
- `prepare_threshold=None` disables psycopg server-side prepared statements, which Neon's PgBouncer pooler (transaction mode) does not support.
- The `prediction_feedback.prediction_id` uniqueness is enforced by the unique index `ix_prediction_feedback_prediction_id` (one feedback per prediction; duplicates return `409`).
- Local development can use SQLite (`DATABASE_URL=sqlite:///./local-dev.db`); the same migration runs on both. The test suite runs `alembic upgrade`, `downgrade` and `alembic check` (model/migration drift) on a temporary SQLite file, and optionally against a disposable Postgres database (`SPAMSHIELD_TEST_DATABASE_URL`).
- Alembic prefers `DATABASE_URL_UNPOOLED` (direct connection) and falls back to `DATABASE_URL`.

## Running Migrations
```bash
# Set DATABASE_URL_UNPOOLED or DATABASE_URL first (never commit .env!)
alembic -c backend/alembic.ini upgrade head
alembic -c backend/alembic.ini current
```

> **Status:** production Neon database migrated to `0001_initial_schema`, and verified live through `/health/ready`, a logged prediction and stored feedback. The API never creates tables at startup. Run `alembic -c backend/alembic.ini upgrade head` with `DATABASE_URL_UNPOOLED` set before the first deploy (see [deployment-render.md](deployment-render.md)).
