# Sundu

Sundu is a goldfish-first, uploaded-video behaviour-observation platform.

## Current development mode: local-first in GitHub Codespaces

The active development setup runs the frontend, Spring Boot API, PostgreSQL and a mock Python worker locally in a GitHub Codespace.

- **Frontend:** React + TypeScript + Vite (`5173`).
- **API:** Spring Boot 3.5 / Java 21 runtime (`8080`).
- **Database:** PostgreSQL 17, with Flyway applying migrations V1–V5 on startup.
- **Local worker:** FastAPI HTTP mock on the internal Docker network (`worker-mock:8001`).
- **Local media:** shared Docker named volume mounted at `/storage` in the API and mock worker.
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
- PostgreSQL schema and Flyway migrations V1–V5.
- Local multipart video upload, ffprobe validation and mock-worker job submission.
- Analysis status/result, local original-video playback and HTTP byte-range responses.
- Track, event and notification read APIs (empty until real model output exists).
- Storage quota view, recycle-bin delete/restore and ownership checks.
- Frontend typed API client, including a development-only local multipart upload path; production builds retain the direct-to-R2 upload path.

### Latest Codespaces verification (11 December 2026)

- Spring Boot: **31 tests passed** (including local upload validation, rejected-video cleanup and local playback ownership/path checks).
- Python worker: **11 tests passed**.
- Frontend: app and Playwright TypeScript checks passed; Vite production build passed. Vite reports a non-blocking bundle-size warning for the BlobCursor chunk.
- Playwright: **2/2 Chromium browser journeys passed** — new-account signup through tank creation, upload, mock result, video viewing and recycle-bin restore; duplicate registration rejection. The suite cleans up only its own synthetic data.
- Docker Compose: API, PostgreSQL and mock worker built and started successfully; Flyway applied all five migrations to PostgreSQL 17.
- HTTP smoke tests covered auth, tanks, fish, cross-user access, a synthetic MP4 upload, mock result retrieval, video playback/range requests, storage deletion/restore and quota accounting.

This is local verification, not production deployment validation. R2, Vercel, Cloudflare API proxy and Playwright browser journeys against the deployed cloud stack remain unverified.

## Browser-level tests

Install the browser and its Linux dependencies once per Codespace with `sudo npx playwright install-deps chromium` and `npx playwright install chromium`, then run `npm run test:e2e`. The Playwright global setup builds/starts the local Compose stack and generates a short synthetic WebM fixture. Global teardown removes only accounts created by the E2E suite and their local media. `npm run typecheck:e2e` checks the Playwright files.

## AI and product limitations

Sundu analyses uploaded video clips only; it does not monitor a live camera and does not provide veterinary diagnosis. The model pipeline is intentionally left for the user to train and integrate. Until a validated model and inference pipeline are connected and evaluated, the worker must not create detections, tracks, stress scores, behaviour events, annotated videos or crops. `MOCK_NO_MODEL` is the truthful result.
