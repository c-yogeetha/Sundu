# Sundu — Temporary Render Integration Test

**Purpose:** Use Render to test the current Spring Boot API and Python worker after the repository changes are pushed. This is a temporary test option; it does not silently replace the currently documented Vercel deployment target or commit the project to Render for production.

## Before creating services

A Render deployment cannot work from GitHub code alone. Prepare:

- A Render PostgreSQL database.
- A private Cloudflare R2 bucket and bucket-scoped S3-compatible access keys.
- The database URL, username and password.
- R2 endpoint, bucket name, access key ID and secret key.
- A strong random JWT secret.
- The exact Cloudflare Pages production origin.

Do not put any of these secret values in the repository or in this file.

## Service 1 — Spring Boot API

In Render, create a **Web Service** from `c-yogeetha/Sundu`:

| Setting | Value |
|---|---|
| Runtime | Docker |
| Root directory | `backend/api` |
| Dockerfile | `Dockerfile.vercel` |
| Health check path | `/actuator/health` |
| Start command | Use the Dockerfile's default command |
| Region | Choose the nearest available region for this test |

The existing Dockerfile builds the Spring Boot JAR with Gradle, uses Java 21 at runtime, installs FFmpeg for video probing and listens on the port supplied by the hosting platform.

Set these environment variables on the API service:

| Variable | Value |
|---|---|
| `JDBC_DATABASE_URL` | JDBC-form PostgreSQL URL, e.g. `jdbc:postgresql://HOST:5432/DB?sslmode=require` if using an external TLS connection |
| `DATABASE_USER` | Database username |
| `DATABASE_PASSWORD` | Database password |
| `JWT_SECRET` | Strong random secret (at least 32 random bytes) |
| `COOKIE_SECURE` | `true` |
| `SUNDU_FRONTEND_ORIGIN` | `https://sundu-8g0.pages.dev` (or the exact Pages origin being tested) |
| `STORAGE_MODE` | `r2` |
| `WORKER_MODE` | `daemon` |
| `STORAGE_QUOTA_BYTES` | Optional; default is 524288000 bytes |
| `R2_ENDPOINT` | `https://<account-id>.r2.cloudflarestorage.com` |
| `R2_REGION` | `auto` |
| `R2_ACCESS_KEY_ID` | Bucket-scoped R2 access key |
| `R2_SECRET_ACCESS_KEY` | Bucket-scoped R2 secret |
| `R2_BUCKET` | Private bucket name |

Use the provider's internal database hostname for services in the same private network where supported. If the database provides a `postgresql://` URL, the Java API setting must be a JDBC URL beginning with `jdbc:postgresql://`; the Python worker can use a normal `postgresql://` URI.

Flyway applies pending schema migrations when the API starts. Inspect deployment logs for migration errors before testing endpoints.

## Service 2 — Python background worker

Create a **Background Worker** from the same repository:

| Setting | Value |
|---|---|
| Runtime | Docker |
| Root directory | `backend/worker` |
| Dockerfile | `Dockerfile.vercel` |
| Start command | Use the Dockerfile default: `python worker_daemon.py` |
| Instance count | One |

Set these environment variables:

| Variable | Value |
|---|---|
| `DATABASE_URL` | PostgreSQL URI for the same database used by the API |
| `R2_ENDPOINT` | Same R2 endpoint |
| `R2_REGION` | `auto` |
| `R2_ACCESS_KEY_ID` | Same bucket-scoped access key |
| `R2_SECRET_ACCESS_KEY` | Same bucket-scoped secret |
| `R2_BUCKET` | Same private bucket |
| `WORKER_POLL_SECONDS` | `3` |
| `WORKER_MAX_ATTEMPTS` | `2` |
| `WORKER_DB_POOL_MIN` | `1` |
| `WORKER_DB_POOL_MAX` | `2` |

Render does not provide a free compute plan for Background Worker services. Select and review a paid worker size before deploying; do not assume a background worker can be hosted for free.

**Important:** Do not run the Render worker and a Vercel worker against the same database for the same test unless you deliberately want multiple consumers. The database lock prevents two workers from claiming the same row, but two active workers still increase concurrency and compute usage. Keep only one worker platform active while validating the one-worker design.

This document describes the earlier mock-only Render test setup. The worker code now includes Sundu V3 CPU ONNX inference in `DETECTOR_ONLY` mode; this Render-specific deployment guide has not been updated or used to prove a live Render deployment. A successful upload test must now verify sampled-frame detection summaries, while still making clear that ByteTrack and behaviour analysis are not enabled.

## Database choice for a short test

Render Free Postgres is documented as 1 GB and expires 30 days after creation. It is suitable only for a short-lived test database, not production records or a long-term demonstration. Keep any important data backed up outside that temporary instance.

Render Free Web Services can spin down after 15 minutes without inbound traffic and take around a minute to wake up. A free API may therefore show a cold-start delay during testing. Use a paid API plan if that is unacceptable for the demonstration.

Official restrictions:
- https://render.com/docs/free
- https://render.com/docs/background-workers

## Connect Cloudflare Pages to the Render API

Once the Render API service is deployed:

1. Copy its public HTTPS origin, e.g. `https://<service-name>.onrender.com`.
2. In the Cloudflare Pages project, set `SUNDU_API_ORIGIN` to that origin for the environment being tested.
3. Redeploy the Pages project so the Function uses the new value.
4. Configure the private R2 bucket CORS to allow the exact Pages origin to make the required PUT/GET/HEAD requests.
5. Confirm `/api/auth/csrf` returns HTTP 200 through the Pages site.

The browser should continue using same-origin `/api/*` URLs. It should not call the Render origin directly.

## Integration test sequence

1. Confirm the Render API health endpoint returns healthy.
2. Open the Cloudflare Pages site and confirm `/api/auth/csrf` returns 200.
3. Register a fresh test account and sign in.
4. Create a tank.
5. Upload a valid MP4/MOV/WebM file within 50 MiB and 60 seconds.
6. Confirm the browser sends the file to R2 using the presigned URL.
7. Confirm the API verifies the stored object and changes the analysis to `QUEUED`.
8. Confirm the worker logs a successful claim and moves the job to `RUNNING`.
9. Confirm the worker saves a `DETECTOR_ONLY` result with a detection summary, `fish: []`, and warnings that ByteTrack/behaviour analysis are not enabled.
10. Confirm the frontend renders the detection summary and can read the original video URL.
11. Confirm no fabricated track identities, stress scores, behaviour events or suggestions are created.
11. Test an over-size file, over-duration file, unauthenticated request and quota-full response.
12. Test delete, restore and seven-day purge using controlled test records.

Record the API/worker logs and deployment commit SHA with the results. Do not claim the AI pipeline passed; the test only covers service integration and the current mock worker.

## Cost and production caution

Applying a Render Blueprint or selecting paid service sizes can create billable resources. Review each service's plan and estimated cost in the Render dashboard before provisioning. Do not use Render's Free Postgres or scale-to-zero web service as the production reliability plan.
