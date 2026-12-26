# AI Document Analyst

**Ask about the filing. Inspect the evidence. Keep the research traceable.**

An equity-research workspace for **Solomon Capital**, a fictional investment research firm. Ask about SEC filings, read a cited answer, and open the passages behind it.

![Python](https://img.shields.io/badge/Python-DCEAF7?style=flat&logo=python&logoColor=3776AB) ![FastAPI](https://img.shields.io/badge/FastAPI-DDF3ED?style=flat&logo=fastapi&logoColor=009688) ![PydanticAI](https://img.shields.io/badge/PydanticAI-F3E2EF?style=flat&logo=pydantic&logoColor=A94C85) ![Docling](https://img.shields.io/badge/Docling-FBE8D5?style=flat) ![OpenAI](https://img.shields.io/badge/OpenAI-E4EEE9?style=flat&logo=openai&logoColor=3F6B59) ![Supabase Postgres](https://img.shields.io/badge/Supabase_Postgres-DEF1E5?style=flat&logo=supabase&logoColor=3E8061) ![pgvector](https://img.shields.io/badge/pgvector-E5E8F7?style=flat&logo=postgresql&logoColor=586C9C) ![React](https://img.shields.io/badge/React-DDF0F7?style=flat&logo=react&logoColor=397E98) ![TypeScript](https://img.shields.io/badge/TypeScript-E0EAF9?style=flat&logo=typescript&logoColor=3178C6) ![Docker](https://img.shields.io/badge/Docker-E0EFF8?style=flat&logo=docker&logoColor=2496ED)

Maintained by [Orkhan Suleymanov](https://github.com/orkhanscode).

I built this to make the path from a research question to its evidence visible.

[Explore the architecture](#architecture-at-a-glance) · [Follow the documents](#docling-and-rag) · [Understand the agent](#the-llm-harness-and-research-loop) · [Explore evaluations](#evaluation-strategy) · [Run it](#run-it-locally)

## Inside the workspace

![AI Document Analyst workspace showing saved conversations, a cited answer, and a financial table](docs/assets/frontend-preview.png)

*Illustrative captures using the actual React UI, sample conversation data, and local filing excerpts. No live Supabase session or model run.*

<details>
<summary><strong>Open the source-inspection preview</strong></summary>

![Source panel showing the original filing link, cited excerpt, and normalized financial table](docs/assets/source-preview.png)

</details>

## The research workflow

| Ask | Review | Verify |
| :---: | :---: | :---: |
| Choose a company, period, or financial topic. | Follow progress and read the approved answer. | Open citations, surrounding passages, and tables. |

| Local sample | Prepared passages | Embedding size |
| :---: | :---: | :---: |
| **5 filings** · AAPL, MSFT, NVDA, AMZN, GOOGL | **2,086 chunks** · up to 512 tokens | **1,536 dimensions** |

<details>
<summary><strong><img src="docs/assets/marks/sky.svg" width="14" height="14" alt=""> About the sample</strong></summary>

The retained files are in `data/downloads/2025/`. Reporting periods and filing dates are separate: some 2025 reports were filed in 2026. Earlier years are not loaded. The chunk count is from local preparation, not a retrieval benchmark.

</details>

## Architecture at a glance

```mermaid
flowchart LR
    Analyst["Analyst"] --> UI["React workspace"]
    UI -->|"Sign in"| Auth["Supabase Auth"]
    UI -->|"Question + JWT"| API["FastAPI"]
    API -->|"Verify identity"| Auth
    API --> Agent["PydanticAI research agent"]
    Agent --> OpenAI["OpenAI"]
    Agent --> DB[("Supabase Postgres")]
    Agent --> Gate["Evidence checks"]
    Gate -->|"Approved answer + citations"| UI
    API -->|"Save conversations"| DB
    classDef blue fill:#E5EEFB,stroke:#9DB5D5,color:#243B53,stroke-width:1.5px;
    classDef purple fill:#EEE6F7,stroke:#B39ACB,color:#443454,stroke-width:1.5px;
    classDef green fill:#E3F1E7,stroke:#99BDA4,color:#315440,stroke-width:1.5px;
    classDef peach fill:#FBE8D5,stroke:#D8B28C,color:#624B34,stroke-width:1.5px;
    class Analyst,UI,API blue;
    class Agent,OpenAI purple;
    class Auth,DB green;
    class Gate peach;
```

The browser handles interaction. The backend owns research, authorization, validation, and writes. Document preparation runs separately.

<details>
<summary><strong><img src="docs/assets/marks/lavender.svg" width="14" height="14" alt=""> Open the toolbox</strong></summary>

| Tool | Job |
| --- | --- |
| FastAPI + Pydantic | Authenticated API, validation, streaming. |
| PydanticAI | Typed tools, structured answers, request budgets. |
| OpenAI | Embeddings; configurable answering and grounding models, both defaulting to `gpt-4.1-mini`. |
| Supabase + SQLAlchemy + Alembic | Identity, persistence, transactions, schema changes. |
| pgvector + Postgres full-text | Semantic and lexical search. |
| Docling + SEC table parser + tiktoken | Structured documents, financial rows, bounded chunks. |
| React + AI SDK + Tailwind + shadcn/ui | Chat, streaming state, Markdown, source inspection. |
| Docker + Caddy + Railway | Separate API and static frontend services. |

</details>

## Docling and RAG

**Good answers start before the model sees a question.** Docling turns SEC HTML into readable Markdown and structured document JSON. The custom pipeline turns that structure into searchable evidence.

```mermaid
flowchart LR
    HTML["SEC HTML"] --> Docling["Docling"]
    Docling --> MD["Markdown<br/>Inspect the conversion"]
    Docling --> JSONDoc["Structured JSON<br/>Text, headings, tables"]
    HTML --> Tables["SEC table parser<br/>Periods, units, XBRL attributes"]
    JSONDoc --> Chunks["Narrative + table-row chunks"]
    Tables --> Chunks
    Chunks --> Embeddings["OpenAI embeddings"]
    Embeddings --> Store[("Searchable corpus")]
    classDef peach fill:#FBE8D5,stroke:#D8B28C,color:#624B34,stroke-width:1.5px;
    classDef purple fill:#EEE6F7,stroke:#B39ACB,color:#443454,stroke-width:1.5px;
    classDef green fill:#E3F1E7,stroke:#99BDA4,color:#315440,stroke-width:1.5px;
    class HTML,Docling peach;
    class MD,JSONDoc purple;
    class Tables,Chunks,Embeddings,Store green;
```

| Search by meaning | Search exact terms | Combine the evidence |
| --- | --- | --- |
| Vector similarity finds related wording. | Full-text search finds financial terms. | Rank fusion merges results; tools can read neighboring passages. |

<details>
<summary><strong><img src="docs/assets/marks/peach.svg" width="14" height="14" alt=""> Follow one filing through the code</strong></summary>

[Convert with Docling](data/convert_to_markdown.py) → [normalize tables](backend/ingest/sec_tables.py) → [chunk](backend/ingest/chunking.py) → [embed/upload](backend/ingest/chunk_and_embed.py) → [retrieve](backend/app/retrieval/retriever.py).

Docling supplies document structure; the custom chunker and OpenAI handle chunking and embeddings. The HTML-only installation needs no PDF/OCR models. Conversion is resumable, corpus artifacts stay out of Git, and embedding upload is an explicit paid operation. Table coverage remains conservative.

</details>

## The LLM harness and research loop

The **harness** is the Python code controlling tools, context, budgets, validation, and persistence.

```mermaid
flowchart TD
    Q["Question + stored context"] --> A["Research agent"]
    A --> T["Search / read / batch read / neighbors"]
    T --> R["Turn-scoped evidence registry"]
    R --> A
    A --> Draft["Typed answer + citations"]
    Draft --> Check["Citation and excerpt checks"]
    Check --> Judge["Semantic grounding pass"]
    Check -->|"Invalid"| Retry{"One retry available?"}
    Judge -->|"Unsupported"| Retry
    Retry -->|"Within shared budget"| A
    Retry -->|"No"| Stop["Controlled failure<br/>No unsupported answer saved"]
    Judge -->|"Supported"| Save["Save answer + citations"]
    Save --> Stream["Stream approved text + sources"]
    classDef blue fill:#E5EEFB,stroke:#9DB5D5,color:#243B53,stroke-width:1.5px;
    classDef purple fill:#EEE6F7,stroke:#B39ACB,color:#443454,stroke-width:1.5px;
    classDef green fill:#E3F1E7,stroke:#99BDA4,color:#315440,stroke-width:1.5px;
    classDef yellow fill:#FFF0DB,stroke:#D7B580,color:#6B512E,stroke-width:1.5px;
    classDef rose fill:#F8E5E8,stroke:#D2A0AA,color:#6B3944,stroke-width:1.5px;
    class Q blue;
    class A,T,Draft purple;
    class R,Save,Stream green;
    class Check,Judge,Retry yellow;
    class Stop rose;
```

| Research requests | Turn deadline | Concurrent turns |
| :---: | :---: | :---: |
| **8** shared across up to 2 attempts | **120 seconds** | **4 per API process** |

> Progress streams during research. Answer text streams after approval.

<details>
<summary><strong><img src="docs/assets/marks/sage.svg" width="14" height="14" alt=""> What earns an answer its citations?</strong></summary>

- Citation markers match unique, contiguous indices.
- Every cited passage was retrieved during this turn.
- Nonblank quoted excerpts occur in the source text.
- A separate model pass checks factual support, periods, units, arithmetic, and causation.

Failed verification vetoes the answer. Insufficient evidence produces a controlled refusal. Provider retries and judge calls are separately bounded; the request budget is not a dollar-cost guarantee. Analysts should verify important figures in the original filing.

</details>

## Evaluation strategy

**Can it find evidence, cite it correctly, and stop when evidence is missing?**

| Curated questions | Companies | Research targets | Refusal targets |
| :---: | :---: | :---: | :---: |
| **10** | **5** | **8** | **2** |

```mermaid
flowchart LR
    Cases["Curated questions"] --> Run["Research + retrieval"]
    Run --> Gate["Grounding gate"]
    Gate --> Checks["Company coverage + refusal checks"]
    Checks --> Report["Answer / result / elapsed time"]
    classDef blue fill:#E5EEFB,stroke:#9DB5D5,color:#243B53,stroke-width:1.5px;
    classDef purple fill:#EEE6F7,stroke:#B39ACB,color:#443454,stroke-width:1.5px;
    classDef yellow fill:#FFF0DB,stroke:#D7B580,color:#6B512E,stroke-width:1.5px;
    classDef green fill:#E3F1E7,stroke:#99BDA4,color:#315440,stroke-width:1.5px;
    class Cases blue;
    class Run purple;
    class Gate,Checks yellow;
    class Report green;
```

| Checked now | Next to measure |
| --- | --- |
| Authentication, ownership, persistence, streaming, citation integrity. | Human-verified amounts, units, calculations, and source support. |
| Expected companies and refusal behavior in live cases. | Retrieval relevance, model comparisons, cost, and judge calibration. |

<details>
<summary><strong><img src="docs/assets/marks/butter.svg" width="14" height="14" alt=""> Explore the cases or run an evaluation</strong></summary>

[Open the questions](backend/evals/cases.json) · [Read the runner](backend/evals/run.py) · [Inspect the grounding gate](backend/app/grounding/validator.py)

```bash
# From backend/: list cases without API calls.
uv run python -m evals.run

# Opt in to a paid live-service run.
uv run python -m evals.run --run --case apple-total
```

Reports retain answers, cited companies, results, errors, and elapsed time. GitHub Actions runs regression checks and frontend build/lint without live API keys. No live accuracy score is claimed; these checks are not an independent financial-accuracy benchmark.

</details>

## Understand the repository

**Pick a trail.** Each opens the files behind one part of the application.

<details>
<summary><strong><img src="docs/assets/marks/sky.svg" width="14" height="14" alt=""> Identity and conversations</strong></summary>

[Verify users](backend/app/auth/dependencies.py) → [receive requests](backend/app/api/chat.py) → [store conversations](backend/app/database/chats.py).

Ownership checks, transactions, row locks, and message IDs protect saved conversations and retries.

</details>

<details>
<summary><strong><img src="docs/assets/marks/lavender.svg" width="14" height="14" alt=""> Research and evidence</strong></summary>

[Agent/tools](backend/app/assistant/agent.py) → [retrieval](backend/app/retrieval/retriever.py) → [grounding](backend/app/grounding/validator.py) → [turn coordinator](backend/app/chat/orchestrator.py).

The backend owns the research and release decision. The model cannot write arbitrary database records.

</details>

<details>
<summary><strong><img src="docs/assets/marks/sage.svg" width="14" height="14" alt=""> Documents and storage</strong></summary>

[Docling conversion](data/convert_to_markdown.py) · [financial tables](backend/ingest/sec_tables.py) · [chunking](backend/ingest/chunking.py) · [database models](backend/app/database/models/).

Seven tables preserve users, documents, chunks, tables, threads, messages, and citations.

</details>

<details>
<summary><strong><img src="docs/assets/marks/peach.svg" width="14" height="14" alt=""> Interface and delivery</strong></summary>

[Workspace](frontend/src/pages/ChatWorkspace.tsx) · [conversation](frontend/src/components/chat/Conversation.tsx) · [source panel](frontend/src/components/chat/SourcePanel.tsx) · [Compose](docker-compose.yml) · [operations](docs/operations.md).

The UI renders Markdown, progress, source chips, and passage/table context. The backend keeps privileged credentials.

</details>

## Run it locally

Requires Python 3.12+, uv, Node 22+, pnpm, and configured Supabase/OpenAI services. Copy each `.env.example` only if the service's `.env` is absent; fill in credentials and set `VITE_DEMO_MODE=false` for the research workspace.

| Terminal 1 · backend | Terminal 2 · frontend |
| --- | --- |
| `cd backend` | `cd frontend` |
| `uv sync --frozen` | `pnpm install --frozen-lockfile` |
| `uv run alembic upgrade head` | `pnpm dev` |
| `uv run uvicorn app.main:app --reload` | Open `http://localhost:5173` |

Create/invite a Supabase Auth user and prepare the corpus before asking research questions. [Configuration and ingestion steps →](docs/operations.md)

## Docker and Railway

```bash
docker compose --env-file frontend/.env up --build -d
```

```mermaid
flowchart LR
    Browser["Browser"] --> Web["Frontend container<br/>React + Caddy"]
    Browser --> API["Backend container<br/>FastAPI"]
    API --> Supabase[("Supabase<br/>Auth + Postgres")]
    API --> OpenAI["OpenAI"]
    classDef blue fill:#E5EEFB,stroke:#9DB5D5,color:#243B53,stroke-width:1.5px;
    classDef green fill:#E3F1E7,stroke:#99BDA4,color:#315440,stroke-width:1.5px;
    classDef purple fill:#EEE6F7,stroke:#B39ACB,color:#443454,stroke-width:1.5px;
    class Browser,Web,API blue;
    class Supabase green;
    class OpenAI purple;
```

| | Docker Compose | Railway |
| --- | --- | --- |
| **Frontend** | `localhost:3000` | Service root `/frontend` |
| **API** | `localhost:8000` | Service root `/backend` |
| **Setup** | Configured `.env` files + Docker | Runtime secrets + frontend build variables |

[Deployment checklist →](docs/operations.md#railway)

**Status:** local code checks and chunk preparation passed. Docker image builds, hosted integrations, and public deployment remain unverified.

## Future work

```mermaid
flowchart LR
    Next["Next iterations"] --> Evidence["Trust the evidence<br/>Gold answers + table audits"]
    Next --> Research["Improve research<br/>More filings + better retrieval"]
    Next --> Operations["Support more analysts<br/>Cost, monitoring + recovery"]
    classDef peach fill:#FBE8D5,stroke:#D8B28C,color:#624B34,stroke-width:1.5px;
    classDef green fill:#E3F1E7,stroke:#99BDA4,color:#315440,stroke-width:1.5px;
    classDef purple fill:#EEE6F7,stroke:#B39ACB,color:#443454,stroke-width:1.5px;
    classDef blue fill:#E5EEFB,stroke:#9DB5D5,color:#243B53,stroke-width:1.5px;
    class Next peach;
    class Evidence green;
    class Research purple;
    class Operations blue;
```

<details>
<summary><strong><img src="docs/assets/marks/sage.svg" width="14" height="14" alt=""> Open the next steps</strong></summary>

- **Evidence:** review live answers, calibrate the judge, refine complex headers and footnotes.
- **Research:** add years/10-Qs, preserve citation history, benchmark retrieval and follow-ups.
- **Operations:** measure cost/latency, add shared quotas, monitoring, and recovery checks.

These are planned improvements. Financial reliability still needs reviewed data and live evaluation.

</details>
