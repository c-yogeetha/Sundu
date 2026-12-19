# Sundu backend — deployment and operations

**Target:** Cloudflare Pages frontend + Vercel API Service + Vercel Daemon + managed PostgreSQL + Cloudflare R2.

This guide describes the checked-out implementation as of 3 December 2026. It does not mean the external services have already been created or deployed.

## 1. Runtime layout

| Component | Hosted on | Function |
| --- | --- | --- |
| React/Vite frontend | Cloudflare Pages | Public site and signed-in app |
| Same-origin API proxy | Cloudflare Pages Function | Forwards browser `/api/*` calls to Vercel |
| API | Vercel Service (container) | Spring Boot 3.5 / Java 21 |
| Analysis worker | Vercel Daemon (container) | Python polling worker; CPU ONNX fish detection only (DETECTOR_ONLY) |
| Database | Managed PostgreSQL | Durable accounts, tanks, analyses, queue, tracks, events and notifications |
| Media | Private Cloudflare R2 | Pending uploads, originals, annotated output and crops |

The API container is stateless. The Daemon is pull-based and is not an HTTP service. The Daemon filesystem is temporary; PostgreSQL and R2 are the only durable stores.

The browser never sends the 50 MB clip through the Spring/Vercel API. It uploads directly to R2 using a short-lived presigned PUT URL.

## 2. Local development

Local development keeps Docker Compose:

```bash
cd backend
cp .env.example .env
docker compose up --build
```

Local API: http://localhost:8080
Local worker: internal PostgreSQL-polling daemon with no HTTP port
PostgreSQL: db:5432 on the private Compose network; no host port published

Use:

- `STORAGE_MODE=local`
- `WORKER_MODE=daemon`

The local multipart endpoint `POST /api/analyses` is disabled when `STORAGE_MODE=r2`. Local Compose and the future production setup use the Python PostgreSQL-polling daemon. The standalone FastAPI file remains available only for contract tests.

### Tests

```bash
cd backend/api
./gradlew clean test bootJar --no-daemon

cd ../worker
python -m venv .venv
. .venv/bin/activate
pip install -r requirements-dev.txt
pytest -q
```

In the Box environment, use `.venv/bin/python -m pytest -q` because the `python` command is not installed globally.

## 3. Vercel project setup

Create a **separate Vercel project** from this same GitHub repository:

- Repository: `c-yogeetha/Sundu`
- Root Directory: `backend`
- Framework Preset: **Services**
- Do not change the root `vercel.json`; it belongs to the existing frontend project.

The backend `backend/vercel.json` defines:

**API Service**
- Service name: `api`
- Root: `api/`
- Runtime: `container`
- Entrypoint: `Dockerfile.vercel`

**Analysis Daemon**
- Daemon name: `analysis-worker`
- Root: `worker/`
- Entrypoint: `Dockerfile.vercel`
- Command: `python worker_daemon.py`
- One instance in `bom1` (Mumbai), to begin; increase only after measuring queue time, memory and CPU. Daemons currently run in Production only and are in public beta; verify access in the target Vercel account.

Vercel Services and Daemons are currently documented as Beta. Confirm that they are available in the target account before treating this deployment pattern as available. The daemon has no persistent filesystem; do not store user videos, model weights or job state on its local disk.

## 4. PostgreSQL recommendation

A PostgreSQL provider is **not provisioned** by this repository yet. For an initial staging environment, Supabase Free is a reasonable option to evaluate:

- The current Free plan has a 500 MB database limit.
- It can pause after a prolonged period of inactivity.
- It does not provide automatic backups on the Free plan.

This is suitable only for development/staging data. It is not an adequate backup or durability plan for a public production release. Arrange database backups and a tested restore path before launch; consider a paid database plan or a provider with the required backup/retention guarantees.

### Connection mode for the Daemon

The Daemon is a continuously running process. Prefer a PostgreSQL **session pooler** endpoint with TLS, rather than a scale-to-zero compute endpoint or transaction-only pooling. For Supabase, use the IPv4-compatible session pooler connection string and configure:

- API: JDBC URL + user/password.
- Worker: standard PostgreSQL URI.
- API Hikari pool: default max 5, min idle 0.
- Worker psycopg pool: default min 1 / max 2 connections.

Do not put credentials in the repository. Use the connection information from the database provider's dashboard and set it in Vercel Production and Preview environments.

## 5. Vercel environment variables

Set these in the Vercel dashboard.

| Variable | API Service | Daemon | Notes |
| --- | --- | --- | --- |
| `JDBC_DATABASE_URL` | Required | — | JDBC PostgreSQL URL; include TLS |
| `DATABASE_USER` | Required | — | Database username |
| `DATABASE_PASSWORD` | Required | Optional | API password |
| `DATABASE_URL` | — | Required | PostgreSQL URI; include TLS |
| `DATABASE_POOL_MAX` | Optional | — | Default 5 |
| `DATABASE_POOL_MIN_IDLE` | Optional | — | Default 0 |
| `JWT_SECRET` | Required | — | At least 32 random bytes |
| `COOKIE_SECURE` | Required | — | `true` in production |
| `SUNDU_FRONTEND_ORIGIN` | Required | — | Exact Cloudflare Pages origin |
| `STORAGE_MODE` | Required | — | `r2` |
| `R2_ENDPOINT` | Required | Required | `https://<account-id>.r2.cloudflarestorage.com` |
| `R2_REGION` | Required | Required | `auto` |
| `R2_ACCESS_KEY_ID` | Required | Required | R2 key limited to this bucket |
| `R2_SECRET_ACCESS_KEY` | Required | Required | Secret; never commit |
| `R2_BUCKET` | Required | Required | Private bucket name |
| `WORKER_MODE` | Required | — | `daemon` in both local Compose and production |
| `WORKER_POLL_SECONDS` | — | Optional | Default 3 seconds |
| `WORKER_MAX_ATTEMPTS` | — | Optional | Default 2 attempts |
| `WORKER_DB_POOL_MIN` | — | Optional | Default 1 |
| `WORKER_DB_POOL_MAX` | — | Optional | Default 2 |
| `SUNDU_ONNX_MODEL_PATH` | — | Optional | Defaults to `/app/models/best.onnx` in the worker image |
| `SUNDU_DETECTION_CONFIDENCE` | — | Optional | Defaults to `0.50`; V3 validation-selected operating point |
| `SUNDU_DETECTION_IOU` | — | Optional | Defaults to `0.60` |
| `SUNDU_DETECTION_SAMPLE_FPS` | — | Optional | Defaults to `8`; sampling cadence for frame detections |

Set Cloudflare Pages environment variable in both Production and Preview:

- `SUNDU_API_ORIGIN=https://<your-vercel-api-origin>`

Until this is set, the Pages Function returns HTTP 503 for `/api/*`. The public static site remains available.

The Pages Function forwards the browser's cookies, CSRF header and response `Set-Cookie` on the same Sundu origin. Keep the session cookie `HttpOnly`, `Secure`, `SameSite=Lax`, `Path=/`; do not add a `Domain` attribute.

## 6. Cloudflare R2 bucket configuration

Create one **private** bucket for Sundu media and an S3-compatible access key restricted to it.

### CORS

Allow only the exact production Pages origin and any explicitly selected Preview origin. For browser uploads and playback, configure the required methods and headers:

- Methods: `PUT`, `GET`, `HEAD`.
- Allowed request headers: `Content-Type`, `Range` (plus browser-required headers confirmed in testing).
- Expose: `ETag`, `Content-Length`, `Content-Range`, `Accept-Ranges`.
- Never use `*` for allowed origins in production.
- Keep the bucket private; API-issued GET links are short-lived and owner-checked.

### Pending-upload lifecycle rule

The browser's presigned PUT URL writes only to the temporary `pending/` prefix. After verification, the API copies the object to an immutable key under `analyses/<analysis-id>/original.<ext>` and deletes the pending key. This prevents a still-valid PUT URL from overwriting an already-queued analysis.

Create an R2 lifecycle rule:

- Prefix: `pending/`
- Expire objects after: **1 day**
- Do not apply this expiry rule to `analyses/`.

The worker also tries to delete expired pending objects every 60 seconds and only releases the corresponding database quota reservation after the R2 delete succeeds. The lifecycle rule is the safety net for orphaned temporary objects.

## 7. Upload and processing lifecycle

1. Browser requests `POST /api/analyses/upload-intents`.
2. API checks session, tank ownership, extension/content type, 50 MB limit, reserved quota and user upload rate; it creates an `UPLOADING` row.
3. API signs a 15-minute PUT URL to `pending/<random-object-key>`.
4. Browser uploads to R2 with the exact signed `Content-Type`.
5. Browser calls `POST /api/analyses/{id}/complete`.
6. API locks the analysis row, verifies size, downloads to temporary API storage, and runs ffprobe to require a readable video stream and duration between 0 and 60 seconds.
7. API copies the verified clip to `analyses/<id>/original.<ext>`, removes the staging object, records the final immutable key and sets `QUEUED`.
8. Daemon claims a job using PostgreSQL `FOR UPDATE SKIP LOCKED`; attempts are persisted in `attempt_count`. Default maximum: 2.
9. Daemon downloads the immutable R2 video to temporary storage, samples frames and runs the packaged CPU ONNX fish detector. It stores `mode=DETECTOR_ONLY`, per-frame boxes and a detection summary; the temporary video is then removed.
10. Browser polls `GET /api/analyses/{id}`, then reads `GET /api/analyses/{id}/result` and requests short-lived media links.

The Daemon also handles:
- Expired `UPLOADING` records and their pending objects.
- Stale `RUNNING` jobs older than 15 minutes.
- Retry exhaustion (final `FAILED` state).
- Seven-day recycle-bin deletion of the original and any annotated output, then deletion of the database row.

The worker now runs real V3 ONNX object detection and returns frame-scoped fish boxes/counts in `DETECTOR_ONLY` mode. It intentionally leaves `fish[]` empty: ByteTrack, stable identities, behaviour metrics, stress interpretation, suggestions, crops and annotated MP4s are not implemented yet. Do not interpret frame detections as tracks or stress scores. The deployed Vercel Daemon, its R2 credentials, CPU/memory budget and a real production upload have not yet been verified.

## 8. API inventory

### Implemented in the current working tree

| Method | Route | Purpose |
| --- | --- | --- |
| GET | `/api/auth/csrf` | CSRF token |
| POST | `/api/auth/register` | Register and set cookie |
| POST | `/api/auth/login` | Login and set cookie |
| POST | `/api/auth/logout` | Clear cookie |
| GET | `/api/auth/me` | Current account |
| GET / POST | `/api/tanks` | List/create tanks |
| PUT / DELETE | `/api/tanks/{id}` | Update/delete owned tank |
| GET / POST | `/api/tanks/{id}/fish` | List/create fish records |
| PATCH / DELETE | `/api/fish/{id}` | Rename/archive a fish |
| POST | `/api/analyses/upload-intents` | Create R2 upload intent |
| POST | `/api/analyses/{id}/complete` | Verify, finalise and queue upload |
| GET | `/api/analyses` | List analyses |
| GET | `/api/analyses/{id}` | Status/progress |
| GET | `/api/analyses/{id}/result` | Analysis result JSON |
| GET | `/api/analyses/{id}/video-url` | Short-lived original-video URL |
| GET | `/api/analyses/{id}/annotated-video-url` | Short-lived annotated-video URL when available |
| GET | `/api/analyses/{id}/crops/{filename}` | Owner-checked short-lived fish-crop URL |
| GET | `/api/analyses/{id}/tracks` | Owner-scoped fish tracks |
| GET | `/api/events` | Behaviour events with filters |
| PATCH | `/api/events/{id}/resolve` | Resolve event |
| GET | `/api/notifications` | Notifications and unread count |
| PATCH | `/api/notifications/{id}/read` | Mark notification read |
| PATCH | `/api/notifications/read-all` | Mark all recent unread notifications read |
| GET | `/api/storage` | Usage, quota, videos and recycle bin |
| GET | `/api/storage/recycle-bin` | Deleted items |
| DELETE | `/api/videos/{id}` | Move video to recycle bin |
| POST | `/api/videos/{id}/restore` | Restore before purge |

The legacy `POST /api/analyses` multipart route is local-only and returns 404 in R2 mode. In production use the upload-intent flow.

## 9. QA status and limitations

Latest local checks:
- Spring Boot compilation, test suite and JAR packaging pass.
- Python worker tests and bytecode compilation pass.
- Docker Compose configuration parses successfully.

Not yet verified:
- The Cloudflare Pages project currently returns HTTP 503 on `/api/auth/csrf` because `SUNDU_API_ORIGIN` is not configured.
- Docker Compose runtime (the current Box has no running Docker daemon).
- Flyway migrations against a live PostgreSQL instance.
- R2 operations using real credentials.
- Vercel Service/Daemon build or deployment.
- Cloudflare Pages proxy against the live Vercel API.
- End-to-end signup, tank, upload, worker, results and recycle-bin journey using external services.

Do not treat this backend as production deployed until those external integration checks pass.
