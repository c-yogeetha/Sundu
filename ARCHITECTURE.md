# Sundu — System Architecture

**Status:** Agreed target architecture
**Document version:** 1.0
**Last reviewed:** 3 December 2026
**Repository:** c-yogeetha/Sundu

This document is the technical source of truth for the next Sundu backend implementation phase. It preserves the agreed product scope and analysis contract, while recording the hosting decision: **Cloudflare Pages for the frontend; Vercel for the backend**.

---

## 1. Product and scope

Sundu is a goldfish-first, uploaded-video behaviour-observation application. A signed-in user creates an aquarium (tank), uploads a short clip linked to that tank, waits for asynchronous processing, and reviews fish tracks, possible stress indicators, observations and care suggestions.

### In scope

- Account registration, login, logout and session handling.
- User-owned tanks and fish identities.
- Upload and analysis of existing video clips.
- Fish detection, tracking and behaviour measurements.
- A transparent, rule-based **possible stress signs** indicator.
- Analysis history, detection events, notifications and storage management.
- Private media storage, per-user quota and a seven-day recycle/restore flow.

### Explicitly out of scope for this release

- Live camera or real-time aquarium monitoring.
- SMS, buzzer or paid notification integrations.
- Veterinary diagnosis or claims that a numeric score diagnoses disease.
- Training a model in the deployed application.
- Payments/subscriptions.

### Media constraints

- Accepted uploads: MP4, MOV and WebM.
- Maximum file size: 50 MB.
- Maximum duration: 60 seconds.
- Server-side media probing is required; filename extensions and browser MIME types are not trusted as validation.
- Downscale frames to approximately 640 px wide and sample at approximately 8 frames per second initially.
- Start with one analysis worker instance and one job at a time; benchmark actual throughput before increasing concurrency.

A top-view upload must not be scored using vertical-position, surface-time or bottom-time features. Those features are available only when the footage is a usable side view.

---

## 2. Agreed technology stack

| Layer | Technology | Responsibility |
| --- | --- | --- |
| Browser application | React, TypeScript, Vite, Tailwind CSS, Framer Motion, Lucide | Public website and signed-in workspace |
| Frontend hosting | Cloudflare Pages | Static frontend delivery and SPA routes |
| Same-origin API bridge | Cloudflare Pages Function | Proxy browser /api/* requests to the Vercel API |
| Main backend | Spring Boot 3.x, Java 21, Spring Security, Bean Validation | REST API, auth, ownership, validation and orchestration |
| Backend hosting | Vercel Service using a container runtime | Runs the Spring Boot HTTP API |
| Background processing | Python 3.12 Vercel Daemon | Claims queued analyses and runs the inference pipeline |
| Database | Managed PostgreSQL + Flyway migrations | Durable relational state and job queue |
| Object storage | Private Cloudflare R2 bucket (S3-compatible) | Original videos, annotated videos, crops and model artifacts |
| Inference | ONNX Runtime CPU + OpenCV | Run the trained detector and video pipeline |
| Tracking | ByteTrack | Assign stable per-video fish track IDs |
| Local development | Docker Compose | PostgreSQL, Spring API and local Python PostgreSQL-polling worker |

The repository remains one monorepo and one React application. The public website remains at /; the app stays under /app/*. Hosting is split into separate Cloudflare Pages and Vercel projects so their build and runtime settings remain independent.

---

## 3. High-level system layout

Browser → Cloudflare Pages (React/Vite)
Browser → same-origin /api/* → Cloudflare Pages Function → Vercel Service (Spring Boot API)
Spring Boot API ↔ Managed PostgreSQL
Spring Boot API → presigned R2 URLs → Browser uploads/downloads directly to/from private Cloudflare R2
Vercel Python Daemon ↔ PostgreSQL (claim jobs, update status, persist result metadata)
Vercel Python Daemon ↔ private R2 (fetch source video, store annotated MP4 and crops)
Vercel Python Daemon → ONNX Runtime + OpenCV → ByteTrack → behaviour rules

**Durable state rule:** PostgreSQL and R2 are the sources of truth. Do not depend on a Vercel container or Daemon filesystem for durable files. Vercel Daemons do not include persistent filesystem storage in their current release; the worker must be able to restart and recover from PostgreSQL + R2 alone.

---

## 4. Hosting and request routing

### 4.1 Cloudflare Pages — frontend

- Build the root Vite application with npm run build.
- Publish dist/.
- Keep the existing Cloudflare Pages project and wrangler.toml.
- SPA routes such as /app/login and /app/overview must continue to resolve to the React entry point.
- Configure SUNDU_API_ORIGIN in Cloudflare Pages. It points to the deployed Vercel API origin, not to a hard-coded URL in the frontend bundle.

### 4.2 Cloudflare Pages Function — same-origin API proxy

The Pages Function at functions/api/[[path]].ts handles /api/* requests:

1. Receive the browser request on the Sundu Pages origin.
2. Validate the configured SUNDU_API_ORIGIN is HTTPS (localhost is allowed only for local development).
3. Forward the method, path, query, headers, body and cookies to the Vercel API.
4. Return the upstream response, including Set-Cookie, to the browser.

The browser calls relative /api/... routes; it does not need to know the Vercel hostname. This keeps browser auth requests same-origin and avoids exposing a cross-origin cookie flow. Do not add a cookie Domain attribute. In production, the session cookie must be HttpOnly, Secure, SameSite=Lax (or a stricter compatible setting), and scoped to Path=/.

### 4.3 Vercel — backend project

Create a separate Vercel project from the same Git repository with **Root Directory = backend**. Keep the root vercel.json for the existing frontend project; the backend project uses backend/vercel.json.

The backend deployment has two runtime units:

**A. api Service**
- Custom container runtime using backend/api/Dockerfile.vercel.
- Runs the Spring Boot JAR on the port supplied by Vercel.
- Exposes the API and health/docs routes through the Vercel routing rules.
- Must be stateless. It may use /tmp for short-lived validation work, but not for durable videos or user data.

**B. analysis-worker Daemon**
- Python container using backend/worker/Dockerfile.vercel.
- Runs worker_daemon.py; it is a pull-based background consumer, not a public HTTP API.
- Polls PostgreSQL for eligible jobs, claims one job safely, fetches its R2 object, processes it, and writes results/status back.
- Start with one configured instance. The number of daemon instances is an explicit capacity decision, not an automatic queue setting.

Vercel Services are currently documented as Beta. Daemons are intended for continuously running pull-based workers, but do not provide persistent filesystem storage or HTTP request serving in their current release. Confirm that Services and Daemons are enabled for the Sundu Vercel account before deployment; do not assume plan-specific capacity or price.

### 4.4 External infrastructure required

- A managed PostgreSQL database accessible to both the API and worker, with TLS and sensible connection limits/pooling.
- A private Cloudflare R2 bucket.
- An R2 S3-compatible endpoint and credentials restricted to that bucket.
- Cloudflare Pages environment variable SUNDU_API_ORIGIN.
- Secrets configured in Vercel/Cloudflare dashboards, never committed to Git.

**Staging database recommendation:** evaluate Supabase Free for initial staging. Its current Free plan has a 500 MB database limit, can pause after seven days of inactivity, and does not include automatic backups. It is not the production backup strategy. Use the IPv4-compatible **Session Pooler** connection for the long-running Daemon; use TLS for both JDBC and the worker URI. Supabase has not been provisioned for this repository.

Keep the API JDBC pool small (default maximum 5, minimum idle 0) and the Daemon pool small (default minimum 1, maximum 2). Before public production, use a database plan/provider with backups, retention and a tested restore procedure. No paid database resource is activated by this code.

---

## 5. Authentication and security

### Authentication

- Register with name, email and password; login and logout.
- Hash passwords with BCrypt.
- Issue a signed session JWT in an HttpOnly, Secure production cookie.
- Use a 30-day absolute session maximum by default; `SESSION_TTL_SECONDS` may lower it but is rejected above 30 days or below 5 minutes. JWT expiry and cookie `Max-Age` use the same setting. No separate inactivity timeout is currently enforced.
- Distinguish invalid login credentials (HTTP 401 from `/api/auth/login`) from an expired authenticated session (HTTP 401 from protected endpoints).
- Keep the JWT inaccessible to frontend JavaScript.
- Use the existing CSRF token endpoint and require the token for state-changing requests.
- Return current-user information from the authenticated account endpoint.

### Authorisation and data isolation

- Every tank, analysis, fish, event, notification and media lookup must be scoped to the authenticated user's ID.
- A UUID is not authorisation. Every read, update, delete, restore and signed-URL request must verify ownership.
- A signed R2 URL is short-lived and scoped to one object and one operation.
- The R2 bucket is private; never put permanent public URLs in result JSON.

### Upload protection

- Validate size, extension and expected MIME type before issuing an upload intent.
- Use a random object key; do not use the original filename as an object key.
- On completion, compare the actual R2 object size with the declared size.
- Download the object to a temporary file and use ffprobe to verify a readable video stream and duration.
- Reject zero-byte, corrupt, unsupported or over-duration videos.
- Preserve an exact per-user storage quota (initial default: 500 MiB). The current direct-upload path rejects a sixth upload intent within a rolling ten-minute window (five per user per ten minutes).
- The direct-upload path locks the user's database row while reserving quota and counting recent upload intents; this prevents concurrent requests from overbooking quota. The legacy local multipart path still uses process-local rate limiting and must not be used as the production upload path.
- Quota calculations include recycle-bin objects until they are physically purged after seven days; moving a video to the recycle bin does not immediately free quota.
- Write presigned uploads to a random `pending/` object key; after validation, copy the clip to an immutable `analyses/{id}/original.{ext}` key and then remove the pending key.
- Add an R2 lifecycle rule that expires only the `pending/` prefix after one day as a safety net.
- Clean up expired upload intents and orphaned R2 objects; release quota bytes only after the staged object is confirmed deleted.

---

## 6. Database and durable data model

PostgreSQL is the transactional source of truth. Schema changes are versioned with Flyway; Hibernate must validate rather than silently create or mutate production schema.

| Entity / table | Main responsibility |
| --- | --- |
| users | Account identity, email and password hash |
| tanks | User-owned aquarium metadata: name, fish count, temperature and volume |
| analyses | Upload metadata, R2 object key, tank, view type, job status/progress, errors, timestamps and result JSON |
| fish | Stable user/tank fish identities and display names |
| tracks | Per-analysis fish track identity and measured track summary |
| stress_events | Time-bounded behaviour events, possible cause, suggestion, severity and resolution state |
| notifications | User-visible alerts, read state and linked analysis/event |
| recycle-bin state | Deleted timestamp and purge timestamp; may remain on the analysis/video aggregate initially |

The first implementation can retain original video metadata and its analysis as one analyses aggregate. Do not introduce a separate videos table unless a later requirement demonstrates a need to split ownership and lifecycle.

### Analysis state machine

UPLOADING → QUEUED → RUNNING → DONE
UPLOADING → FAILED
QUEUED/RUNNING → FAILED (unrecoverable failure or retry exhaustion)
DONE/FAILED → DELETED → restored before expiry or permanently purged after seven days

Store durable progress and status in PostgreSQL, not an in-memory Python dictionary. The current Daemon increments a persisted `attempt_count`, retries up to two attempts by default, and marks stale RUNNING jobs older than 15 minutes recoverable. A stale job that has exhausted its attempt budget becomes FAILED. The upload and analysis rows remain durable across API/worker restarts.

---

## 7. Video upload and analysis lifecycle

### 7.1 Production upload — browser to R2

1. User chooses a tank, a video, view type (side/top), optional fish name and whether the fish was analysed before.
2. Browser calls POST /api/analyses/upload-intents with filename, expected content type, byte size and tank metadata.
3. API verifies the authenticated owner, tank ownership, file constraints, reserved quota and upload rate; it creates an UPLOADING analysis row.
4. API returns a 15-minute presigned R2 PUT URL scoped to a random `pending/{key}` object and the exact required Content-Type.
5. Browser sends video bytes directly to private R2. The 50 MB clip never passes through a Vercel API request body.
6. Browser calls POST /api/analyses/{id}/complete. The API locks the analysis row so concurrent completion requests cannot queue the same upload twice.
7. API checks object size, downloads temporarily to /tmp, runs ffprobe and requires a real video stream with a usable resolution and duration no longer than 60 seconds.
8. API copies the verified pending object to the immutable `analyses/{id}/original.{ext}` key, then deletes the pending key and sets the row to QUEUED. A still-valid browser PUT URL cannot overwrite the final analysis object.
9. The UI polls the analysis status endpoint and displays persisted progress.

R2 bucket CORS must allow the exact Cloudflare Pages origin to use PUT/GET/HEAD and the Content-Type/Range headers needed by upload and playback. Expose ETag, Content-Length, Content-Range and Accept-Ranges when the player needs them. Do not make the bucket public. Configure a lifecycle rule for only the `pending/` prefix (one day) to clean residual temporary objects; never apply that rule to `analyses/`.

### 7.2 Worker lifecycle

1. Daemon uses a small reusable PostgreSQL connection pool and polls every three seconds by default.
2. It claims one QUEUED row atomically using SELECT ... FOR UPDATE SKIP LOCKED, increments persisted attempt_count and changes the state to RUNNING.
3. It retrieves the immutable original video from R2 to temporary worker storage.
4. It probes/decodes the clip, resizes frames to the configured width and samples frames at the configured rate.
5. It runs the ONNX fish detector.
6. It sends detections to ByteTrack to assign per-video fish IDs (Fish_1, Fish_2, …).
7. It calculates measured movement features and applies the documented, versioned behaviour rules.
8. It creates the annotated MP4, fish crops and structured result JSON.
9. It uploads outputs to R2 and writes result metadata, events, notifications and DONE/100% to PostgreSQL.
10. On recoverable failure it requeues within the persisted attempt budget; after the limit or repeated stale claims it saves a safe error and sets FAILED.

Every 60 seconds, the Daemon retries deletion of expired pending uploads and purges recycle-bin analyses whose seven-day retention has elapsed. It removes the original and any annotated object before deleting the analysis row; failed object deletion leaves the DB row for a later retry. In local Docker Compose mode, a Spring scheduled job performs the equivalent purge against the local storage volume; that bean is disabled when STORAGE_MODE=r2.

The Daemon should handle SIGTERM, stop claiming new jobs during shutdown and close its PostgreSQL pool cleanly. A job left RUNNING by a process crash becomes recoverable after 15 minutes.

### 7.3 Result contract

The API returns a stable result object regardless of whether the worker is in mock or real-model mode. The following is the target shape, not a claim about current inference:

- mode: MOCK_NO_MODEL or ONNX_RULES
- durationSec, fps, viewType
- fish[]: id, stressScore, verdict, metrics, events and faceCrop
- annotatedVideoKey
- warnings[]
- modelVersion and rulesVersion

Each event includes startSec, endSec, behaviour, cause and suggestion. Metrics include speed normalised by frame width, direction changes per second, isolation and side-view-only surface/vertical/bottom measures. Keep the exact JSON field names in a versioned contract file shared by Spring and Python.

The current worker deliberately returns MOCK_NO_MODEL, an empty fish list and explicit warnings. It must not fabricate detections, scores, crops or annotated video.

---

## 8. ML / behaviour pipeline hand-off

Model training is separate from web request handling. The user trains offline; the website only runs inference.

### User-owned deliverables

- best.onnx — selected detector model.
- labels.json — class/index mapping.
- model_card.md — data sources/licences, split method, metrics, supported conditions, known failures and intended use.
- Evaluation output and checksum for the exact model.
- Behaviour-rule threshold/config proposal with comments and rationale.

The model plan uses a private Kaggle dataset and Kaggle GPU training; the Oracle Free Tier is not the training environment. Do not put raw datasets, private videos, model weights or Kaggle credentials in the public Git repository.

### Worker-owned implementation

- Load a version-pinned ONNX model with ONNX Runtime CPU.
- Decode and sample video frames with OpenCV.
- Run the detector and pass boxes to ByteTrack.
- Filter obvious bubble/noise tracks using tested rules.
- Calculate speed normalised by frame width, direction changes per second, isolation and side-view-only vertical/surface/bottom measures.
- Calculate the behaviour indicator with thresholds in a versioned config file.
- Create annotated videos with fish IDs and normal/possible-stress visual states only when an analysis supports them.
- Persist model version, rules version and warnings with each result so old analyses remain interpretable.

The detector finds fish; it does **not** diagnose stress. ByteTrack is not trained. Behaviour scoring is a separate rule layer based on track measurements. Optional future classifiers must be evaluated independently and must not silently replace the rule layer.

### Model storage and rollout

Store production model artifacts in a private R2 model prefix (or a separate private bucket). Pin the object key and checksum in Vercel environment/config. The Daemon can fetch the model into temporary local storage at startup and cache it in process memory; it must be safe to re-fetch it after restart. Never rely on a persistent container filesystem.

---

## 9. Main API surface

### Implemented or present in the current working tree

| Method | Route | Purpose |
| --- | --- | --- |
| GET | /api/auth/csrf | Obtain CSRF token |
| POST | /api/auth/register | Register and set session cookie |
| POST | /api/auth/login | Log in and set session cookie |
| POST | /api/auth/logout | Log out and clear cookie |
| GET | /api/auth/me | Current account |
| GET / POST | /api/tanks | List/create the signed-in user's tanks |
| PUT / DELETE | /api/tanks/{id} | Update/delete an owned tank |
| POST | /api/analyses | Local multipart upload path for Docker Compose |
| POST | /api/analyses/upload-intents | Create R2 presigned upload intent |
| POST | /api/analyses/{id}/complete | Verify the R2 upload and queue the job |
| GET | /api/analyses | List the user's analyses |
| GET | /api/analyses/{id} | Read persisted job status/progress |
| GET | /api/analyses/{id}/result | Read persisted result JSON |
| GET | /api/analyses/{id}/video-url | Obtain an owner-checked short-lived R2 read URL |
| GET | /api/analyses/{id}/video | Stream owner-checked original video in local storage mode only |
| GET | /api/analyses/{id}/annotated-video-url | Obtain an annotated-video URL when available |
| GET | /api/analyses/{id}/crops/{filename} | Obtain an owner-checked fish crop URL |
| GET / POST | /api/tanks/{id}/fish | List/create fish in an owned tank |
| PATCH / DELETE | /api/fish/{id} | Rename/archive a fish |
| GET | /api/analyses/{id}/tracks | List owner-scoped track summaries |
| GET | /api/events | List behaviour events with filters |
| PATCH | /api/events/{id}/resolve | Resolve an event |
| GET | /api/notifications | List alerts and unread count |
| PATCH | /api/notifications/{id}/read | Mark a notification read |
| PATCH | /api/notifications/read-all | Mark recent unread notifications read |
| GET | /api/storage | Quota, usage, videos and recycle-bin items |
| GET | /api/storage/recycle-bin | List deleted items |
| DELETE | /api/videos/{id} | Move an owned clip to recycle bin |
| POST | /api/videos/{id}/restore | Restore a clip before purge |

These controllers and routes are present in the current working tree. On 12 December 2026, the local API was exercised against PostgreSQL 17 in GitHub Codespaces; the analysis-list and storage response mappers were regression-tested for the tank foreign key, and the broader browser journey covers the fish roster and upload flows. The local PostgreSQL-polling worker does not generate tracks/events/notifications because inference remains MOCK_NO_MODEL. Real R2 and cloud deployment integration remain unverified.

Keep API responses documented with OpenAPI. Use one consistent error envelope and stable IDs.

---

## 10. Local development versus deployed production

| Concern | Local Docker Compose | Deployed |
| --- | --- | --- |
| Frontend | Vite dev server | Cloudflare Pages |
| API | Spring Boot container on port 8080 | Vercel API Service container |
| Worker | Python PostgreSQL-polling daemon with local-volume adapter | Python PostgreSQL-polling daemon with R2 adapter |
| Job dispatch | API writes a QUEUED row; local daemon claims it from PostgreSQL | API writes a QUEUED row; daemon claims it from PostgreSQL |
| Expiry/purge | Local daemon purges seven-day recycle-bin media; upload-intent expiry is only used in R2 mode | Daemon cleans expired pending uploads and seven-day recycle-bin objects |
| Database | PostgreSQL Compose service + named volume | Managed PostgreSQL |
| Media | Shared local Docker volume | Private Cloudflare R2 bucket |
| Upload | Multipart API endpoint | Browser → presigned R2 PUT |
| Environment | STORAGE_MODE=local, WORKER_MODE=daemon | STORAGE_MODE=r2, WORKER_MODE=daemon |

The active local and future cloud worker use the same PostgreSQL-polling daemon with separate local-filesystem and R2 storage handling. The FastAPI service in backend/worker/main.py is retained only as a standalone test adapter and is not started by Compose.

---

## 11. Implementation phases and ownership

| Phase | Work | Owner | Completion evidence |
| --- | --- | --- | --- |
| 0 — Architecture / contracts | This document, API schemas, worker result contract, env matrix | Assistant | Reviewed architecture and stable contracts |
| 1 — Backend foundation | Harden auth/CSRF, ownership tests, tanks and database migrations | Assistant | API unit/integration tests |
| 2 — Upload and durable queue | R2 upload intent, upload verification, queue claims, recovery, progress, quota and cleanup | Assistant | Upload flow with private R2 object and persisted job lifecycle |
| 3 — UI/API integration | Replace browser-local mock API with authenticated API client; connect tanks, uploads, analysis, events, notifications and storage | Assistant | Playwright user journey against deployed URLs |
| 4 — Mock result completion | Stable mock result, result persistence, storage URLs, delete/restore/purge | Assistant | End-to-end lifecycle with explicit MOCK_NO_MODEL |
| 5 — Model integration | Integrate user's ONNX, ByteTrack, rules and annotation writer | Assistant (model supplied by user) | Model-card-linked test report and three-clip E2E |
| 6 — Production hardening | Rate limit, backups, observability, cost checks, security review and deployed QA | Assistant + user | Signed-off release checklist |

**Parallel work:** the user can continue dataset/model preparation while Phases 1–4 proceed. The API and result schema must not depend on a trained model being ready.

**Frontend follow-up:** the signed-in app sidebar should support an explicit collapse/expand control, retain its state while navigating, and become an accessible slide-out drawer on narrow screens. This is a UI task and does not change the backend contract.

---

## 12. Non-functional requirements and release gates

### Reliability

- PostgreSQL is authoritative for queued/running/done/failed state.
- Worker claims are atomic; duplicate processing must not create duplicate events or notifications.
- Keep bounded retries and a stale-job recovery policy.
- Expired upload intents and orphan R2 objects are cleaned up.
- Seven-day recycle-bin purge runs in the Daemon; object deletion must succeed before its database row is deleted.
- PostgreSQL backups and a documented restore procedure are required before public release.

### Performance

- Keep request handlers short; never run video inference inside the HTTP request.
- Upload video bytes directly to R2, not through the Spring API.
- Start with one daemon and one job at a time; benchmark ONNX CPU inference with actual clips before increasing sampling or concurrency.
- Track queue delay, processing duration, worker memory, per-frame inference time, failures and R2 transfer time.

### Security

- Cross-user ID/URL isolation tests.
- Short-lived presigned URLs; private bucket.
- Strong secrets in deployment settings only.
- TLS for browser, API and database connections.
- CSRF checks, rate limiting, quota enforcement, strict file validation and safe error responses.
- No credentials, datasets or model weights in Git.

### Required QA journey

1. Register → log in → create tank.
2. Upload a valid clip for that tank.
3. Verify upload intent, R2 PUT, completion validation and queued state.
4. Observe persisted progress → complete result.
5. Read annotated video URL and result JSON.
6. View detections/events and notifications.
7. Delete clip → confirm recycle state → restore before expiry.
8. Verify another account cannot read the tank, analysis, event or media.
9. Verify corrupt, empty, unsupported, oversized and over-duration uploads fail with clear errors.
10. Verify no-fish/dark/low-quality videos return truthful warnings and never fabricated detections.

Do not call the platform production-ready until this journey passes against deployed Cloudflare, Vercel, PostgreSQL and R2 resources. A local build alone is not a deployment test.

---

## 13. Current implementation snapshot (12 December 2026)

This status reflects the code and local test results in the Sundu GitHub Codespace. It is not a claim that external services are deployed.

**Implemented in the current working tree**
- Spring Boot API with registration/login/logout, JWT HttpOnly cookie, CSRF, owner-scoped resources and validation/error handling.
- Flyway migrations V1–V6: users/tanks, analyses, storage/queue fields, fish/tracks/events/notifications, bounded worker attempts, and active-only fish-name uniqueness.
- Local multipart upload path for Docker Compose, authenticated local video streaming and frontend development-mode upload integration.
- R2 upload-intent/complete flow, ffprobe video-stream validation, staged pending key, immutable final analysis key, and short-lived signed playback URLs.
- Fish create/list/rename/archive with case-insensitive active-name uniqueness; fish registration, rename/archive and tank-capacity edits use a shared tank-row lock.
- Track listing, event listing/resolution, notifications/read state, storage overview, soft delete and restore.
- Python Daemon code for PostgreSQL claims, persisted retries, stale-job recovery, expired-upload cleanup, seven-day recycle-bin purge and model-independent result persistence.
- Playwright browser coverage for signup/session cookies, tank setup, fish lifecycle, upload validation, mock-result review, original playback and recycle-bin restore.

**Still incomplete / not verified**
- Inference remains MOCK_NO_MODEL: no ONNX loading, fish detection, ByteTrack execution, calibrated behaviour scoring, annotated MP4 or crop generation.
- The active local worker is the PostgreSQL-polling daemon configured for the shared Docker volume. The same daemon supports R2 mode, which is not deployed. Local processing checks the file; R2 processing checks object metadata. Both persist MOCK_NO_MODEL and do not decode frames or execute inference.
- The worker persistence path maps a future fish[] payload into track rows, event rows and notifications. It does not automatically link tracks.fish_id to a user fish record; it stores NULL for that field at present.
- The frontend has a typed API client. Development builds use local multipart upload; production builds retain direct-to-R2 upload intents. The local multipart upload and PostgreSQL-backed worker queue have been exercised end to end.
- Real PostgreSQL outside the Codespace, Cloudflare R2, Vercel Service/Daemon and the Cloudflare Pages API proxy have not been provisioned or verified.
- Local multipart quota checking and rate limiting are protected by a per-account, in-process lock and in-memory rolling window. This is suitable only for the single-instance local Compose setup. Production upload-intent mode uses a PostgreSQL account-row lock for quota/rate reservation; add a shared rate limiter before scaling API instances.
- Local Playwright coverage does not replace deployed-cloud E2E, a broad cross-browser/device matrix, Lighthouse mobile scoring or real-model validation. These remain outstanding.
- The backend is not yet production-ready; run deployed end-to-end QA and the real model pipeline validation before public rollout.

**Latest local test evidence (12 December 2026)**
- Spring Boot: 45 tests passing.
- Python worker: 17 tests passing.
- Playwright: 4/4 Chromium E2E journeys passing, including fish roster lifecycle and unsupported upload validation. Teardown removed only generated E2E users and their local video files.
- Frontend TypeScript check, Playwright TypeScript check and Vite production build pass. Vite emits a non-blocking BlobCursor chunk-size warning (502.35 kB before gzip).
- Docker Compose built and started PostgreSQL 17, the Spring API and local PostgreSQL-polling worker.
- Flyway V1–V6 applied successfully to local PostgreSQL 17; the active-only fish-name partial unique index was confirmed in PostgreSQL.
- Local HTTP/browser flows cover registration/session, tanks/fish, cross-user ownership checks, synthetic video upload, mock job/result retrieval, original video playback, storage recycle/restore and frontend upload rejection.
- Python daemon persistence tests cover model-result mapping into tracks, events and notifications without fabricating those records for an empty mock result.
- Real R2, managed-cloud database, Vercel, Cloudflare API proxy, deployed-cloud E2E and actual model inference: not run.

The original local-first test and hardening work is pushed on backend/local-first (commit 4bb8959). The second hardening pass is being developed separately on backend/edge-hardening; its current changes are not committed or pushed. The cloud deployment remains deferred.

---
## 14. Hosting and platform references

Checked on 3 December 2026:

- [Vercel Services](https://vercel.com/docs/services) — multiple services, routing, custom container runtime, and Beta availability.
- [Vercel Daemons](https://vercel.com/daemons) — pull-based worker processes, manual capacity, and non-persistent filesystem in the current release.
- [Vercel Function body-size changelog](https://vercel.com/changelog/vercel-functions-now-support-request-bodies-up-to-20mib) — a 20 MiB opt-in Public Beta exists for qualifying Functions; Sundu still uses direct-to-R2 uploads for its 50 MB product limit.
- [Cloudflare R2 presigned URLs](https://developers.cloudflare.com/r2/api/s3/presigned-urls/) — short-lived, object-scoped browser upload/download URLs.
- [Supabase pricing](https://supabase.com/pricing) and [PostgreSQL connection modes](https://supabase.com/docs/guides/database/connecting-to-postgres) — current Free-plan limits and session-pooler connection options; recheck before choosing a staging or production plan.

The platform limits and beta status must be rechecked before production rollout.
