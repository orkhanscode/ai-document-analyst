# AI Document Analyst frontend

React + TypeScript + Vite with Supabase email/password authentication.

## Run locally

Configure `.env` using `.env.example`. Only the Supabase public URL and anon/publishable key belong in the browser; keep service-role keys and database credentials in the backend.

```bash
pnpm install
pnpm dev
```

Start the backend separately from `backend/` with `uv run uvicorn app.main:app --reload`. Set `VITE_API_BASE_URL` to that backend, and allow the frontend origin in the backend's `ALLOWED_ORIGINS` setting.

The app opens at `/login`. Sign in with an existing Supabase Auth user to reach `/chats`, which shows your identity and calls the protected `GET /me` endpoint. Signing out returns to the login screen. `/signup` uses Supabase registration and shows a confirmation message when email verification is required; registration succeeds only if your Supabase project allows signups.

The account page is an authentication checkpoint. Chat and document retrieval will be built afterward.

## Verify

```bash
pnpm build
pnpm lint
```

Check a correct login, incorrect credentials, a page refresh, and sign-out in the browser. Open `/chats` while signed out to confirm the redirect to `/login`. A backend request to `/me` without a bearer token should return `401`.

## Local demo

Set `VITE_DEMO_MODE=true` in `.env` and run `pnpm dev` on localhost. Sign in with `demo@solomon.local` / `Demo123!`. This previews the UI without contacting Supabase or the backend. Sign-out clears the demo session. Set the option to `false` to restore real authentication. Production builds always use real authentication.
