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

This is the original target design and is superseded by the zero-cost Render + Neon arrangement below:

- Frontend: Cloudflare Pages and its same-origin `/api/*` proxy.
- API: Spring Boot container service.
- Worker: Python PostgreSQL-polling Daemon.
- Database: managed PostgreSQL.
- Media: private Cloudflare R2 bucket with presigned uploads.

See [ARCHITECTURE.md](./ARCHITECTURE.md), [documentation/README.md](./documentation/README.md), [backend/VERCEL_DEPLOYMENT.md](./backend/VERCEL_DEPLOYMENT.md), and [CLOUDFLARE_DEPLOY.md](./CLOUDFLARE_DEPLOY.md). The current hosting and storage setup is described in the zero-cost deployment section below.

## Current implementation and verification status

### Implemented and locally exercised

- Auth registration, login, logout, JWT HttpOnly cookie and CSRF.
- Owner-scoped tank and fish management.
- PostgreSQL schema and Flyway migrations V1–V6.
- Local multipart video upload, ffprobe validation and PostgreSQL-backed worker queue submission.
- Analysis status/result, local original-video playback and HTTP byte-range responses.
- Track, event and notification read APIs (empty until real model output exists).
- Storage quota view, recycle-bin delete/restore and ownership checks.
- Frontend typed API client, including a development-only local multipart upload path; production builds retain the direct-to-S3-compatible object-storage upload path.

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

The active configuration is in render.yaml and targets
backend/edge-hardening. It deploys the React static frontend and one free
Docker web service containing Spring Boot plus a separately supervised
Python PostgreSQL-polling worker. It does not provision a paid background
worker or a Render database.

Neon provides the PostgreSQL database and private S3-compatible video bucket.
The API and worker use the existing S3 adapter, configured by the R2_*
environment-variable names; the configured endpoint is Neon's storage
service, not Cloudflare R2.

## Zero-cost hosted deployment

The Render Blueprint in `render.yaml` intentionally uses only a free static
site and one free Docker web service. The Spring Boot API supervises the
existing Python PostgreSQL-polling worker as a separate child process inside
the API container when `WORKER_MODE=embedded`. Local Docker Compose continues
to use its separate worker container.

PostgreSQL and the private `sundu-videos` S3-compatible bucket use the
existing Neon Free project in Singapore. Uploaded video bytes are never kept
on Render's ephemeral filesystem.

Free-tier constraints are intentional: Render's free web service can sleep
after 15 minutes without inbound traffic, has limited shared monthly instance
hours and bandwidth, and can restart. Neon Free has monthly compute, database
storage, network-transfer, and object-storage quotas. The app may become
temporarily unavailable when a free allowance is exhausted; no paid fallback
or paid resource should be enabled automatically.
