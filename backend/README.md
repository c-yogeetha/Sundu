# Sundu backend

Spring Boot API, PostgreSQL schema and Python background worker for Sundu. The current code is a backend foundation; external PostgreSQL, R2 and Vercel resources are not provisioned from this repository.

## Runtime layout

- **API:** Spring Boot 3.5 / Java 21, JWT session cookie, CSRF and owner-scoped REST endpoints.
- **Database:** PostgreSQL with Flyway migrations.
- **Local worker:** FastAPI HTTP mock used by Docker Compose.
- **Production worker:** Python Vercel Daemon polling PostgreSQL.
- **Media:** private Cloudflare R2 bucket with short-lived presigned URLs.
- **Frontend:** Cloudflare Pages; its Pages Function proxies same-origin `/api/*` calls to Vercel.

See [VERCEL_DEPLOYMENT.md](./VERCEL_DEPLOYMENT.md) for project setup, database and R2 configuration.

## Local development

```bash
cp .env.example .env
docker compose up --build
```

Local API: http://localhost:8080

Health: http://localhost:8080/actuator/health

Local HTTP worker: http://localhost:8001

Use `STORAGE_MODE=local` and `WORKER_MODE=http` for Docker Compose. The legacy multipart upload endpoint is hidden in `STORAGE_MODE=r2`.

## Implemented API modules

- Authentication, CSRF, cookie sessions and current-user endpoint.
- Tank CRUD with owner checks.
- Fish registration, rename and archive.
- Direct-to-R2 upload intent, upload completion, immutable final media key and signed playback URL.
- Database-backed analysis status/result endpoints.
- Track summaries, behaviour events and event resolution.
- Notifications and read state.
- Storage quota/usage, seven-day recycle-bin delete and restore.
- Daemon cleanup for expired pending uploads and expired recycle-bin objects.
- Persisted bounded worker attempts and stale-job recovery.

See the endpoint inventory in [VERCEL_DEPLOYMENT.md](./VERCEL_DEPLOYMENT.md).

## ML status

The worker currently returns `MOCK_NO_MODEL`, an empty fish list and explicit warnings. It does not run the trained detector, ByteTrack, behaviour scoring, or annotated-video/crop generation yet. Integrate the ONNX model only when the model file, labels and model card have been supplied and reviewed. Do not fabricate detections or stress scores.

## Tests

```bash
cd api
./gradlew clean test bootJar --no-daemon

cd ../worker
python -m venv .venv
. .venv/bin/activate
pip install -r requirements-dev.txt
pytest -q
```

In the current Box environment use `.venv/bin/python -m pytest -q`. The Python suite includes mock API and daemon cleanup/retry tests.

The current test environment has no active Docker daemon, so Compose was syntax-checked but not started. Flyway/live PostgreSQL and R2 integration remain to be verified with real external resources.
