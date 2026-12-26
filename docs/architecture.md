# AI Document Analyst architecture

The purpose and diagrams are in [the README](../README.md); operational commands are in [operations](operations.md). This file records implementation boundaries and decisions.

## Services

- React/Vite is a static SPA with Supabase email sessions, protected chat routes, AI SDK streaming state, and source inspection.
- FastAPI verifies Supabase tokens and owns retrieval, model/tool execution, citation checks, persistence, and SSE.
- Supabase hosts Auth and Postgres. pgvector and full-text search share the same corpus tables.
- OpenAI supplies embeddings, the research model, and a separately prompted grounding pass.
- Conversion and ingestion are local commands, excluded from the deployed API image.

The declared stack remains Python/FastAPI, React/Vite/TypeScript, Supabase Postgres/Auth, OpenAI/PydanticAI, and Railway. No additional vector store, frontend server framework, billing, market/news feed, or trading execution is present.

## Data path

`data/downloads` → Docling HTML conversion → Markdown/structured JSON → SEC table previews → bounded narrative/table-row chunks → optional paid embedding upload → Supabase.

The retained corpus is five filings in the 2025 folder. Reporting date/fiscal year is independent of filing date. Original source hashes and stable document/chunk identities support safe reruns; existing citations prevent destructive removal of referenced chunks.

All generated artifacts are ignored. HTML has no fabricated printed page numbers. Complex table headers and footnotes are known extraction gaps, not silently certified financial data. Ambiguous multi-value rows are excluded from row-chunk generation.

## Research path

1. Verify the bearer token with Supabase Auth.
2. Check the thread owner and serialize a turn with a database row lock.
3. Use stored recent conversation context; ignore client-supplied historical assertions as persistence authority.
4. Let the bounded PydanticAI agent search, read, batch-read, and inspect neighbors.
5. Run vector and lexical searches in separate async sessions. Parameterized filters cover ticker, form, and reporting year; deterministic keyword selection keeps full-text queries concise. Fuse ranks in Python.
6. Register every exposed passage as turn-scoped evidence.
7. Validate typed output: marker/index agreement, retrieved IDs, nonblank exact excerpts, and a separate semantic grounding verdict.
8. Retry once on grounding rejection within the shared model-request budget and turn deadline.
9. Commit approved message pairs and citation records atomically; stream approved text and structured sources. Failed validation does not save an unsupported assistant answer.

The default limit is eight research-model requests across the grounding attempts, a 120-second turn deadline, and four active turns per API process. Provider retries and judge calls are separately bounded operations. These controls are not a global per-user quota or cost guarantee.

Progress events may stream while the agent works. Unverified draft text does not. Committed approved answers survive browser disconnection during delivery.

## Persistence and authorization

Tables: users, source_documents, document_chunks, document_tables, chat_threads, chat_messages, message_citations.

Supabase Auth is the identity authority. The initial migration references `auth.users` without treating Supabase-owned tables as application-managed metadata. A user profile is provisioned from verified identity when a thread is created.

Direct Postgres calls use backend credentials and explicit thread ownership checks. Database RLS separately protects browser-facing access. The service-role key, database URL, and OpenAI key never belong in frontend variables. Request-scoped user Supabase clients remain available where RLS-enforced SDK access is appropriate.

The API owns engine lifetime and disposes it on shutdown. User/assistant ordering, duplicate client message IDs, and per-thread row locking protect turn persistence. Citation records have foreign keys to both saved messages and source chunks.

## UI and delivery

The shared frontend API client injects session tokens. AI SDK transports consume FastAPI's SSE protocol; history includes persisted text and citation parts. The workspace supports thread creation/deletion, a composer, stopping delivery, retry, Markdown, citation chips, and a native modal source panel with adjacent passages and available table Markdown.

The frontend image is a Node build followed by Caddy; the API image contains runtime dependencies and migrations without ingestion extras. Both have health routes and Railway configuration. Production API docs are disabled. Migrations and paid corpus ingestion are explicit release steps.

## Validation boundaries

Backend regression checks, frontend build/lint, offline SQL generation, and corpus dry runs can run without hosted credentials. The evaluation runner is opt-in and records operational coverage/refusal checks rather than claiming an independently adjudicated accuracy score.

Live Supabase auth/RLS, schema application, embeddings, research answers, Docker image execution, and Railway release require real configured services and additional verification. Current code is a research application implementation, not a certification of production financial reliability.
