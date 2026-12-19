# Sundu backend

Spring Boot API, PostgreSQL schema and Python worker for Sundu. The current development target is a local-first stack in GitHub Codespaces. Cloud deployment is deferred until the local API and UI flows are stable.

## Active local runtime

| Service | Technology | Local address / role |
| --- | --- | --- |
| Frontend | React + TypeScript + Vite | `http://localhost:5173` |
| API | Spring Boot 3.5, Java 21 runtime | `http://localhost:8080` |
| Database | PostgreSQL 17 + Flyway | Internal Compose network only (`db:5432`) |
| Worker | Python polling daemon | Claims PostgreSQL jobs using FOR UPDATE SKIP LOCKED; no public port |
| Video files | Docker named volume | Mounted at /storage in API and worker |

The database and worker are intentionally not published as public Codespaces ports. Forward the frontend port for browser use; keep the API port private as well.

## Start the local stack in Codespaces

From the repository root:

```bash
cd backend
cp .env.example .env
# For local development, keep COOKIE_SECURE=false, STORAGE_MODE=local and WORKER_MODE=daemon.
# Replace the placeholder DATABASE_PASSWORD and JWT_SECRET values in .env.
docker compose up --build -d
docker compose ps
```

The API and worker start after PostgreSQL is healthy. Flyway applies migrations V1–V6 automatically. The db service uses the postgres:17-alpine image; Docker creates a named postgres_data volume (normally backend_postgres_data) so database files survive container replacement and docker compose down. PostgreSQL is not installed as a host-level service. The API connects to db:5432 over the private Compose network; only the API publishes port 8080.

Check the API:

```bash
curl http://localhost:8080/actuator/health
```

Check the worker with docker compose logs --tail=100 worker. Check PostgreSQL with docker compose exec db psql -U sundu -d sundu -c "select version();" and inspect applied Flyway migrations with docker compose exec db psql -U sundu -d sundu -c "select version, description, success from flyway_schema_history order by installed_rank;". The worker is a polling process, not an HTTP service, so it has no published or internal HTTP port.

In a second terminal, from the repository root, start the frontend:

```bash
npm ci
npm run dev -- --host 0.0.0.0
```

Open the forwarded **5173** port in the Codespaces Ports tab. Keep it private. Vite proxies `/api/*` and `/actuator/*` to the API on port 8080, so the browser uses same-origin API requests.

### Local upload and video playback

When `import.meta.env.DEV` is true, the frontend sends the video as multipart form data to `POST /api/analyses`. The API validates the video with ffprobe, writes it to the shared local volume and commits a QUEUED job row. The Python daemon claims that row from PostgreSQL, validates the local object path, and persists the result/status back to the database. `GET /api/analyses/{id}/video-url` returns a local API URL; the authenticated `GET /api/analyses/{id}/video` route streams the original file and supports HTTP byte ranges.

Production builds keep the direct-to-R2 upload-intent flow. The R2 upload endpoints are not expected to work with `STORAGE_MODE=local` because local storage does not generate S3 presigned URLs.

### Stop and reset

```bash
# Stop services but preserve database and video volumes.
docker compose down

# Destructive: also removes the PostgreSQL and video volumes.
docker compose down -v
```

Do not run `down -v` unless you intend to delete local test accounts, database records and uploaded test videos.

## Implemented API modules

- Authentication, CSRF, cookie sessions and current-user endpoint.
- Tank CRUD with owner checks.
- Fish registration, rename and archive.
- Local multipart upload, upload validation, analysis status/results and original-video playback.
- Direct-to-R2 upload intent/completion, immutable final media keys and signed URLs for the future cloud mode.
- Track summaries, behaviour events and event resolution.
- Notifications and read state.
- Storage quota/usage, seven-day recycle-bin delete and restore.
- Production Daemon code for PostgreSQL queue claims, bounded retries, stale-job recovery and R2 cleanup.

The API response mappers use the persisted `tank_id` foreign key directly; they do not rely on dereferencing a lazily loaded tank relation.

## Worker and AI status

The active local worker is the PostgreSQL-polling daemon configured with STORAGE_MODE=local. It claims durable queue rows, reads videos from /storage, applies the persisted retry budget, recovers stale RUNNING jobs and purges expired local recycle-bin files. It now loads the packaged Sundu V3 ONNX detector and samples uploaded videos at up to 8 frames per second. The result is explicitly `DETECTOR_ONLY`: frame-scoped boxes, detection counts and confidence summaries are stored in the analysis JSON. The `fish` track list remains empty because ByteTrack has not yet been integrated. No stress scores, behaviour events or care suggestions are generated.

In R2 mode the daemon downloads the immutable source video to temporary worker storage, runs the same CPU ONNX detector, persists the detection-only JSON, and removes the temporary file. The V3 ONNX file is packaged in the worker image at `models/best.onnx`; its SHA-256 must match `ml-artifacts/v3/release/best.onnx`. The legacy FastAPI adapter in `main.py` remains a standalone MOCK_NO_MODEL contract-test adapter and is not part of the active Compose stack. See `documentation/ML_INTEGRATION_CONTRACT.md` for the detection-only result shape and the remaining ByteTrack/behaviour work.

## Tests

Spring Boot API and controller tests:

```bash
cd backend/api
./gradlew clean test bootJar --no-daemon
```

Python worker tests:

```bash
cd backend/worker
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements-dev.txt
pytest -q
```

Frontend checks from the repository root:

```bash
npm run typecheck
npm run build
npm run typecheck:e2e
```

Browser-level tests (run once per Codespace after installing Chromium):

```bash
sudo npx playwright install-deps chromium
npx playwright install chromium
npm run test:e2e
```

The Playwright global setup builds/starts the local Compose stack, creates a tiny synthetic WebM clip with ffmpeg and waits for the API. The tests cover signup/session cookies, tank creation, fish roster lifecycle and capacity, unsupported-extension validation, local video upload, mock-result retrieval, original playback and recycle-bin restore, plus duplicate registration rejection. Global teardown deletes only the E2E test accounts, their database records and their uploaded files. Test artifacts and the generated video fixture are ignored by Git.

Latest Codespaces run on 12 December 2026: 45 Java tests passed; 4/4 Playwright Chromium journeys passed; 17 Python tests passed; frontend and E2E type-checks plus the Vite build passed; Docker Compose built and started PostgreSQL 17, the Spring API and the durable Python worker; Flyway applied V1–V6. Browser journeys cover signup/session, tank creation, fish duplicate protection/rename/archive/name reuse/capacity, upload validation, mock-result review, original playback and recycle-bin restore.

Not yet verified: real Cloudflare R2 operations, deployed Vercel services, Cloudflare Pages API proxy, deployed-cloud Playwright journeys, and real AI inference. The local multipart quota lock and rolling upload limiter are process-local and intended for one API instance only. The production upload-intent route uses a PostgreSQL account-row lock and persisted upload reservations/counts; add a shared limiter before running multiple API instances.

See [VERCEL_DEPLOYMENT.md](./VERCEL_DEPLOYMENT.md) for the deferred cloud setup and endpoint inventory.

## Free Render deployment mode

The hosted Render configuration sets WORKER_MODE=embedded. In this mode,
EmbeddedWorkerProcess supervises worker_daemon.py as a separate child
process in the same free Docker web-service container as Spring Boot. This is
specific to the free hosting constraint; local Docker Compose still uses its
own worker container (WORKER_MODE=daemon).

On the free hosting configuration, the worker sleeps between database polls
and receives SIGUSR1 from the API after an upload-completion transaction
commits. This avoids keeping the Neon Free compute awake with continuous
three-second polling. The longer periodic poll is only a fallback; queue
submission wakes the worker immediately.
