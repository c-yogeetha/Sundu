# Sundu

Sundu is a goldfish-first, uploaded-video behaviour-observation platform. It is designed to help owners review recorded clips and organise observations about their fish. It does not monitor a live camera and is not a veterinary diagnostic system.

## Current architecture

The application is developed local-first, with a separately supervised worker and durable PostgreSQL queue.

- **Frontend:** React, TypeScript and Vite.
- **API:** Spring Boot 3.5, Java 21 runtime, Spring Security and JWT HttpOnly cookies with CSRF protection.
- **Database:** PostgreSQL with Flyway migrations V1–V6.
- **Worker:** Python PostgreSQL-polling daemon. It claims queue rows with row locking, persists attempt counts, retries bounded failures and recovers stale jobs.
- **Local media:** Docker named volume mounted into both API and worker.
- **Hosted media target:** private Neon S3-compatible object storage; the configured endpoint is not Cloudflare R2.
- **AI:** not integrated yet. The worker returns `MOCK_NO_MODEL` and an empty fish list; it must not fabricate detections or scores.

See [backend/README.md](./backend/README.md) for Codespaces setup, API checks and test commands. See [ARCHITECTURE.md](./ARCHITECTURE.md) and [documentation/ML_INTEGRATION_CONTRACT.md](./documentation/ML_INTEGRATION_CONTRACT.md) for architecture and the model integration contract.

## Implemented backend and frontend functionality

- Registration, login, logout, owner-scoped sessions, JWT HttpOnly cookie and CSRF handling.
- Owner-scoped tank and fish management, including active-name uniqueness and archived-name reuse.
- PostgreSQL schema and Flyway migrations V1–V6.
- Local multipart upload validation, ffprobe checks, quota accounting and durable PostgreSQL queue submission.
- Analysis status/result retrieval, local video playback and HTTP byte-range responses.
- Track, event and notification read APIs (empty until a real model produces those records).
- Storage overview, recycle-bin delete/restore and ownership checks.
- Future hosted upload-intent flow for private S3-compatible storage.

## Verification record

The following checks were run against the current release candidate (`backend/edge-hardening`) on 14 December 2026:

| Check | Result |
|---|---:|
| Spring Boot API tests | **45 passed, 0 failed, 0 skipped** |
| Python worker tests | **18 passed** |
| Frontend TypeScript check | **Passed** |
| Playwright TypeScript check | **Passed** |
| Vite production build | **Passed** (one non-blocking large-chunk warning for `BlobCursor`) |
| Docker Compose YAML/config validation | **Passed** |
| `git diff --check` | **Passed** |

The current execution host did not expose a Docker daemon, so a fresh Docker image build and the Docker-backed Playwright journeys could not be run here. The repository now has a GitHub Actions workflow that runs those browser journeys against a real Compose stack on pull requests and pushes to `main` or `backend/edge-hardening`. Check the PR's Actions tab for the result before treating the browser-level suite as verified for this revision.

## Hosted deployment status

The React frontend is already published on Cloudflare Pages:

- **Production frontend:** [https://sundu-8g0.pages.dev](https://sundu-8g0.pages.dev) — checked on 14 December 2026; the page returned HTTP 200 and the Sundu page title.
- **Production backend API:** **not connected or verified yet.** A live request to `https://sundu-8g0.pages.dev/api/auth/csrf` currently returns HTTP 503 with `The Sundu API origin has not been configured in Cloudflare Pages.` Login, uploads and other API-dependent features therefore cannot be considered production-ready.
- **Backend deployment plan:** [Sundu production Blueprint in Render](https://dashboard.render.com/blueprint/exs-dcfo9us0916s73bovkj0).
- **Deployment definition:** [`render.yaml`](./render.yaml).

The Render workspace currently has no Sundu API service, and the `sundu-production` Blueprint has not had its first sync approved. No backend URL exists to publish yet. The Blueprint now provisions **only one free Render Docker web service** for Spring Boot plus its supervised Python worker; it does not create a second frontend or a paid background worker. After the API service is provisioned, its actual Render URL must be copied into the Cloudflare Pages `SUNDU_API_ORIGIN` variable for both Production and Preview. Do not use guessed `onrender.com` addresses.

The Neon project currently contains PostgreSQL 18 database `sundu` and a private S3-compatible bucket named `sundu-videos` in `ap-southeast-1`. Render's first Blueprint sync requires the database and object-storage credentials to be entered through Render's secure environment-variable UI. Do not commit those credentials to this repository. The API's allowed frontend origin is set to the verified Cloudflare Pages production URL.

This architecture is intended to stay on free tiers, but free services have resource, bandwidth and sleep limits. No paid fallback should be enabled automatically. Confirm current provider quotas and billing settings before enabling hosting.

## Continuous integration

[`.github/workflows/ci.yml`](./.github/workflows/ci.yml) runs four independent checks on pull requests to `main` and pushes to `main` or `backend/edge-hardening`:

1. Frontend type checks and Vite production build.
2. Spring Boot unit/controller tests and executable JAR packaging.
3. Python worker tests using `backend/worker/requirements-dev.txt`.
4. Docker Compose startup and Playwright browser journeys, with diagnostics uploaded as a short-lived workflow artifact.

## Browser-level test commands

```bash
npx playwright install --with-deps chromium
npm run test:e2e
```

The Playwright web server starts the local Compose stack before starting Vite, then the global setup waits for the API health endpoint and creates a short synthetic video fixture. The global teardown removes only test-created accounts and local media.

## AI/model integration status

The backend is ready for a model integration, not a completed inference system. It does not currently load ONNX weights, decode video frames for inference, execute ByteTrack, calculate calibrated stress scores, or generate annotated videos, fish crops, events or notifications. Until the trained model is evaluated and integrated, `MOCK_NO_MODEL` is the correct and deliberate result. Follow [ML_INTEGRATION_CONTRACT.md](./documentation/ML_INTEGRATION_CONTRACT.md) when preparing the model adapter.
