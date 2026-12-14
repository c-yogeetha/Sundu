# Sundu

Sundu is a goldfish-first, uploaded-video behaviour-observation platform.

## Current development mode: local-first in GitHub Codespaces

The active development setup runs the frontend, Spring Boot API, PostgreSQL and a Python queue daemon locally in a GitHub Codespace.

- **Frontend:** React + TypeScript + Vite (`5173`).
- **API:** Spring Boot 3.5 / Java 21 runtime (`8080`).
- **Database:** PostgreSQL 17, with Flyway applying migrations V1–V6 on startup.
- **Local worker:** Python PostgreSQL-polling daemon claims durable jobs from the database and returns MOCK_NO_MODEL until the trained model is integrated.
- **Local media:** shared Docker named volume mounted at /storage in the API and worker.
- **AI:** deliberately not connected yet. The worker returns `MOCK_NO_MODEL`, an empty fish list and explicit warnings.

Start with [backend/README.md](./backend/README.md). It contains the Codespaces setup, commands, API checks and test instructions.

## Target deployment architecture (deferred)

The earlier cloud deployment design remains documented, but is not the active development path while local implementation is being completed:

- Frontend: Cloudflare Pages and its same-origin `/api/*` proxy.
- API: Spring Boot container service.
- Worker: Python PostgreSQL-polling Daemon.
- Database: managed PostgreSQL.
- Media: private Cloudflare R2 bucket with presigned uploads.

See [ARCHITECTURE.md](./ARCHITECTURE.md), [documentation/README.md](./documentation/README.md), [backend/VERCEL_DEPLOYMENT.md](./backend/VERCEL_DEPLOYMENT.md), and [CLOUDFLARE_DEPLOY.md](./CLOUDFLARE_DEPLOY.md). External production services and credentials are not configured.

## Current implementation and verification status

### Implemented and locally exercised

- Auth registration, login, logout, JWT HttpOnly cookie and CSRF.
- Owner-scoped tank and fish management.
- PostgreSQL schema and Flyway migrations V1–V6.
- Local multipart video upload, ffprobe validation and PostgreSQL-backed worker queue submission.
- Analysis status/result, local original-video playback and HTTP byte-range responses.
- Track, event and notification read APIs (empty until real model output exists).
- Storage quota view, recycle-bin delete/restore and ownership checks.
- Frontend typed API client, including a development-only local multipart upload path; production builds retain the direct-to-R2 upload path.

### Latest Codespaces verification (12 December 2026)

- Spring Boot: **45 tests passed** (including fish lifecycle, ownership, upload validation/cleanup, quota and rate-limit checks).
- Python worker: **17 tests passed**.
- Frontend: app and Playwright TypeScript checks passed; Vite production build passed. Vite reports a non-blocking bundle-size warning for the BlobCursor chunk.
- Playwright: **4/4 Chromium browser journeys passed** — signup/session, tank setup, fish duplicate protection/rename/archive/name reuse/capacity, unsupported upload validation, video upload, mock result, original playback and recycle-bin restore. The suite cleans up only its own synthetic data.
- Docker Compose: API, PostgreSQL and the PostgreSQL-polling worker built and started successfully; Flyway applied all six migrations to PostgreSQL 17.
- HTTP smoke tests covered auth, tanks, fish, cross-user access, a synthetic MP4 upload, mock result retrieval, video playback/range requests, storage deletion/restore and quota accounting.

Python worker tests: **17 passed**. The local API, worker and PostgreSQL integration has been exercised; Vite app build and both frontend/E2E type checks passed.

This is local verification, not production deployment validation. R2, Vercel, Cloudflare API proxy and Playwright browser journeys against the deployed cloud stack remain unverified.

## Browser-level tests

Install the browser and its Linux dependencies once per Codespace with `sudo npx playwright install-deps chromium` and `npx playwright install chromium`, then run `npm run test:e2e`. The Playwright global setup builds/starts the local Compose stack and generates a short synthetic WebM fixture. Global teardown removes only accounts created by the E2E suite and their local media. `npm run typecheck:e2e` checks the Playwright files.

## AI and product limitations

Sundu analyses uploaded video clips only; it does not monitor a live camera and does not provide veterinary diagnosis. The model pipeline is intentionally left for the user to train and integrate. Until a validated model and inference pipeline are connected and evaluated, the worker must not create detections, tracks, stress scores, behaviour events, annotated videos or crops. `MOCK_NO_MODEL` is the truthful result.

## Hosted deployment (Render + Neon)

The production deployment definition is in `render.yaml`. It targets the
`backend/edge-hardening` branch and defines the static React frontend, Spring
API, and PostgreSQL-polling Python worker. Neon PostgreSQL and its private
`sundu-videos` object-storage bucket are managed separately in the Singapore
region; the application uses the existing S3-compatible storage adapter.

Required secrets are supplied through the Render Dashboard / Blueprint sync,
not committed to Git:
- API: `DATABASE_USER`, `DATABASE_PASSWORD`, `R2_ACCESS_KEY_ID`,
  `R2_SECRET_ACCESS_KEY`
- Worker: `DATABASE_URL`, `R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY`

The API uses `JDBC_DATABASE_URL`, Flyway migrations, secure cookies, and an
exact frontend CORS origin. The frontend build uses `VITE_API_ORIGIN` so
browser API requests go to the API service instead of assuming a same-origin
deployment. The worker requires a continuously running background-worker
instance; Render's smallest worker plan is paid. Do not approve the Blueprint
until its plan and monthly cost have been reviewed.
