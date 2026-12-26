# Operations

## Configuration

Copy `backend/.env.example` and `frontend/.env.example` to their corresponding `.env` files only if absent. Real files are ignored by Git and Docker build contexts.

| Backend variable | Purpose |
| --- | --- |
| `SUPABASE_URL`, `SUPABASE_ANON_KEY` | Project identity and public client access. |
| `SUPABASE_SERVICE_ROLE_KEY` | Backend-only admin access; never expose in frontend settings. |
| `DATABASE_URL` | Direct/session Postgres connection used by SQLAlchemy and Alembic; not transaction pooler port 6543. URL-encode password characters. |
| `OPENAI_API_KEY` | Backend-only embeddings, research, and grounding calls. |
| `ALLOWED_ORIGINS` | Comma-separated browser origins; `http://localhost:5173` for Vite. |
| `ENVIRONMENT` | `development` locally, `production` on deployed services. Production rejects known placeholders and hides API docs. |

Optional settings in `app/config.py`: answering and grounding models, request budget, timeout, and retrieval sizes. The current migrations require 1,536-dimensional embeddings; changing dimensions requires a reviewed migration and re-embedding.

Frontend variables are `VITE_API_BASE_URL`, `VITE_SUPABASE_URL`, and `VITE_SUPABASE_ANON_KEY`. They are public build-time values. Set `VITE_DEMO_MODE=false` for the research workspace. The earlier localhost preview is not backend authentication.

In Supabase, enable email auth, create/invite a test user, configure confirmation and redirect URLs, and disable public signup for an invite-only firm. Confirm credentials refer to the same project for auth, database, and ingestion.

## Migrations

From `backend/`:

```bash
uv sync --frozen
uv run alembic upgrade head --sql  # Review SQL without a database connection.
uv run alembic upgrade head
uv run alembic current
uv run alembic check
```

Migration 0001 creates tables, vector/full-text support, indexes, and RLS policies. Migration 0002 adds reporting date/year and source hash. Never reinitialize Alembic. Future model changes use `alembic revision --autogenerate`; review generated SQL and database-specific operations before applying it.

## Local corpus preparation

Keep the original HTML, manifests, converted JSON/Markdown, table previews, chunks, and evaluation results out of commits.

The downloader defaults to reporting year `2025`, one filing per company, and retaining existing files. Change `TARGET_YEARS` and `FILINGS_PER_COMPANY` deliberately; enabling `CLEAR_OUTPUT_DIR` deletes the raw download folder. Current manifests match the five retained filings in `2025/`.

From the repository root:

```bash
uv sync --project backend --extra ingest
uv run --project backend --extra ingest data/convert_to_markdown.py --all
```

From `backend/`:

```bash
uv run --extra ingest python -m ingest.extract_tables
uv run --extra ingest python -m ingest.chunk_and_embed --all --dry-run
```

Inspect `data/markdown/`, `data/tables/`, and `data/chunks/` against the HTML. The HTML-only Docling dependency does not install PDF/OCR models. Table normalization preserves available year/date columns, units, source positions, and inline XBRL attributes; unsupported layouts are not a guarantee of coverage.

After review, this command makes paid OpenAI calls and writes Supabase:

```bash
uv run --extra ingest python -m ingest.chunk_and_embed --all --upload
```

Use `--accession <number>` and optionally `--limit 1` to constrain a run. Embeddings are batched, dimensions checked, and each document is committed transactionally. Unchanged previously ingested documents are skipped. Changed chunks require `--replace`; cited chunks are protected by foreign keys, so replacing a cited corpus may require a separate versioning/retention decision.

## Checks and evaluations

From the root:

```bash
uv run --project backend ruff check backend/app backend/ingest backend/evals
uv run --project backend pytest -q backend/tests
pnpm --dir frontend build
pnpm --dir frontend lint
```

From `backend/`, `uv run python -m evals.run` lists the curated cases without API calls. `uv run python -m evals.run --run --case apple-total` enables a live paid run. Without `--case`, `--run` executes all ten cases. Reports go to ignored `data/eval-results/`. Coverage/refusal checks and the model judge do not constitute independently measured financial accuracy.

## Containers

With Docker running and real credentials configured, from the root:

```bash
docker compose --env-file frontend/.env config --quiet
docker compose --env-file frontend/.env build
docker compose --env-file frontend/.env up -d
docker compose logs --tail=100
docker compose down
```

Frontend: `http://localhost:3000`; backend liveness: `http://localhost:8000/health`. Compose sets CORS to the frontend's local origin. Migrations are explicit, not automatic container-startup operations. Ingestion and evaluation run locally, outside the images.

## Railway

Create two services connected only to this repository:

| Service | Root | Health |
| --- | --- | --- |
| API | `/backend` | `/health` |
| Frontend | `/frontend` | `/health` |

Each service includes its own Dockerfile and `railway.toml`. Railway supplies `PORT`. Set backend secrets, `ENVIRONMENT=production`, and `ALLOWED_ORIGINS=https://your-frontend-domain`. Set the three frontend `VITE_*` build variables to the deployed API and the same Supabase project; rebuild when they change. Do not manually set a fixed Railway port.

Apply reviewed migrations to the deployment database and upload the corpus. A Railway pre-deploy command `alembic upgrade head` can be configured after reviewing the target; it is intentionally not automatic in the supplied container command. Set production Supabase Site/redirect URLs and choose a region near the database.

Release verification: health, real sign-in/sign-out, saved history after refresh, another user's thread denied, a cited answer with its source panel, missing-evidence refusal, two-user RLS review, and sample evaluation results. Review financial tables and model usage before relying on output.

No production deployment, paid ingestion, or live evaluation is implied by these configuration files.
