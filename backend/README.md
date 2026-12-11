# Sundu backend

Spring Boot API, PostgreSQL schema and Python worker for Sundu. The current development target is a local-first stack in GitHub Codespaces. Cloud deployment is deferred until the local API and UI flows are stable.

## Active local runtime

| Service | Technology | Local address / role |
| --- | --- | --- |
| Frontend | React + TypeScript + Vite | `http://localhost:5173` |
| API | Spring Boot 3.5, Java 21 runtime | `http://localhost:8080` |
| Database | PostgreSQL 17 + Flyway | Internal Compose network only (`db:5432`) |
| Worker | FastAPI mock | Internal Compose network only (`worker-mock:8001`) |
| Video files | Docker named volume | Mounted at `/storage` in API and mock worker |

The database and mock worker are intentionally not published as public Codespaces ports. Forward the frontend port for browser use; keep the API port private as well.

## Start the local stack in Codespaces

From the repository root:

```bash
cd backend
cp .env.example .env
# For local development, keep COOKIE_SECURE=false, STORAGE_MODE=local and WORKER_MODE=http.
# Replace the placeholder DATABASE_PASSWORD and JWT_SECRET values in .env.
docker compose up --build -d
docker compose ps
```

The API starts after PostgreSQL is healthy. Flyway applies migrations V1–V5 automatically.

Check the API:

```bash
curl http://localhost:8080/actuator/health
```

Check the worker from inside the Compose network:

```bash
docker compose exec worker-mock python -c "import urllib.request; print(urllib.request.urlopen('http://localhost:8001/health').read().decode())"
```

In a second terminal, from the repository root, start the frontend:

```bash
npm ci
npm run dev -- --host 0.0.0.0
```

Open the forwarded **5173** port in the Codespaces Ports tab. Keep it private. Vite proxies `/api/*` and `/actuator/*` to the API on port 8080, so the browser uses same-origin API requests.

### Local upload and video playback

When `import.meta.env.DEV` is true, the frontend sends the video as multipart form data to `POST /api/analyses`. The API validates the video with `ffprobe`, writes it to the shared local volume and submits a job to the FastAPI mock worker. `GET /api/analyses/{id}/video-url` returns a local API URL; the authenticated `GET /api/analyses/{id}/video` route streams the original file and supports HTTP byte ranges.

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

The local FastAPI worker is a mock adapter. It returns `MOCK_NO_MODEL`, an empty fish list and warnings that no fish detection or stress analysis was performed. It stores the mock job state in process memory; restarting the mock worker loses its in-memory job registry. It does not run ONNX, ByteTrack, behaviour scoring, or create annotated video/crops/events.

The separate Python PostgreSQL-polling Daemon is the planned cloud worker adapter. It is not the worker currently launched by local Docker Compose. The user's model and inference pipeline will be integrated later without fabricating interim results.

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

The Playwright global setup builds/starts the local Compose stack, creates a tiny synthetic WebM clip with ffmpeg and waits for the API. The tests cover signup/session cookies, tank creation, local video upload, mock-result retrieval, original playback and recycle-bin restore, plus duplicate registration rejection. Global teardown deletes only the E2E test accounts, their database records and their uploaded files. Test artifacts and the generated video fixture are ignored by Git.

Latest Codespaces run on 11 December 2026: 31 Java tests passed; 2/2 Playwright Chromium journeys passed; 11 Python tests passed; frontend type-check/build passed; Docker Compose built and started all three services; Flyway applied V1–V5; local HTTP smoke tests covered the main auth, tank/fish, upload/mock-result, ownership and recycle-bin flows.

Not yet verified: real Cloudflare R2 operations, deployed Vercel services, Cloudflare Pages API proxy, deployed-cloud Playwright journeys, and real AI inference. The local multipart rate limiter is process-local; use the database-backed upload-intent path and shared rate limiting before scaling API instances.

See [VERCEL_DEPLOYMENT.md](./VERCEL_DEPLOYMENT.md) for the deferred cloud setup and endpoint inventory.
