# Backend setup

This project uses a separate Python + FastAPI backend because the server is responsible for AI and document-processing work, not just basic web CRUD. Python gives us the strongest ecosystem for ingestion, chunking, embeddings, retrieval, evaluation, and LLM workflows. Keeping this logic behind a dedicated API also keeps the frontend focused on the user experience while the backend owns data access, orchestration, and grounding.

## Init (from empty `backend/`)

```bash
cd backend
uv sync
uv add fastapi uvicorn pydantic pydantic-settings httpx structlog openai supabase pydantic-ai sqlalchemy alembic "psycopg[binary]" pgvector
uv add --dev pytest ruff
```

## Database migrations

Alembic owns database schema changes for this project. SQLAlchemy models describe the app tables, and Alembic migrations apply those changes to Supabase Postgres.

Alembic is already initialized in `backend/alembic/`; do not run `alembic init` again. Its environment imports all application models and reads `settings.sqlalchemy_database_url`, which selects the installed psycopg v3 driver. Use the direct/session Supabase database connection in `backend/.env`, not the transaction pooler URL.

The initial migration creates all seven application tables, the Supabase Auth user foreign key, the vector extension, the generated full-text search column, HNSW/GIN indexes, and RLS policies. `document_tables` is included now so the schema matches the models, even though extraction comes later in the course. It was rendered from model metadata without inspecting a live database; review it against the target before applying it if that database already contains application tables.

Authenticated users can read the shared corpus and their own user/chat records, and manage their own threads. Messages, citations, corpus ingestion, and user provisioning are written by the backend service role. A public user row must be provisioned with the existing Supabase Auth ID before creating a thread; this migration does not add a signup trigger.

Create a migration after changing SQLAlchemy models:

```bash
uv run alembic revision --autogenerate -m "add document tables"
```

Always review the generated migration. Add explicit operations for Supabase/Postgres features that autogenerate cannot reliably infer:

- `create extension if not exists vector`
- `vector(1536)` columns
- generated `tsvector` columns
- HNSW and GIN indexes
- RLS enablement and policies

Apply migrations:

```bash
uv run alembic upgrade head
uv run alembic current
uv run alembic check
```

Preview the SQL without connecting to the database:

```bash
uv run alembic upgrade head --sql
```

Alembic autogeneration is limited to application-owned tables so Supabase-managed tables are not proposed for deletion. Keep embedding dimensions at 1536 for this initial migration; changing the setting later requires a reviewed migration and re-embedding existing chunks.

## Run

```bash
cd backend
uv sync
uv run alembic upgrade head
uv run uvicorn app.main:app --reload
```

## Imports (`from app...`)

`backend/app` is installed as an editable package by `uv sync`, so `from app...` imports work from uvicorn, direct Python execution, tests, and Jupyter kernels that use the backend venv.

The `[build-system]` and `[tool.hatch.build.targets.wheel]` sections in `backend/pyproject.toml` tell uv how to install the local `app/` package. Without that package install, imports depend on the current working directory or a manually configured `PYTHONPATH`, which is fragile in notebooks and IDE run buttons.

Preferred API server command:

```bash
cd backend
uv run uvicorn app.main:app --reload
```

Direct file execution also works:

```bash
cd backend
uv run python app/main.py
```

For Jupyter, install and select the backend kernel:

```bash
cd backend
uv run python -m ipykernel install --user --name ai-document-analyst-backend --display-name "AI Document Analyst Backend"
```

Then notebooks can import backend modules:

```python
from app.config import settings
```

## Sample SEC data

From the repo root (stdlib-only script, no backend env needed):

```bash
uv run data/download.py
```
