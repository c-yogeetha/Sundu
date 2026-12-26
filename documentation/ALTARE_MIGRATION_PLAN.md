# Sundu Altare migration

## Current source architecture

- React + TypeScript + Vite frontend: Cloudflare Pages at https://sundu-8g0.pages.dev.
- A Cloudflare Pages Function at functions/api/[[path]].ts forwards /api/* to SUNDU_API_ORIGIN.
- Spring Boot 3.5 API: backend/api/Dockerfile and backend/api/src/main/resources/application.properties.
- Python worker: backend/worker/worker_daemon.py, FFmpeg, OpenCV and CPU ONNX Runtime.
- The current Render image runs Spring Boot plus the Python worker in one container when WORKER_MODE=embedded.
- Neon PostgreSQL stores app state, user data and the durable analysis queue.
- Neon Object Storage currently backs the code's S3-compatible storage adapter. The Java class is named R2ObjectStorage and environment variables use R2_* names, but the currently configured endpoint is Neon, not Cloudflare R2.
- Production YOLO11n V3 ONNX model: backend/worker/models/best.onnx. Training weights/reports: ml-artifacts/v3/release/.

## Target phase 1: move compute to Altare without migrating user data

Keep data services in place initially. This avoids an unsafe simultaneous DB/object-store migration.

- Cloudflare Pages remains the frontend.
- Altare Docker App runs the existing API image, port 8080.
- Altare uses the existing Neon PostgreSQL database and current S3-compatible media bucket.
- The initial container can run the current embedded worker as-is. This is the lowest-risk first cut and uses up to the Altare team's available app resources.
- Once this deployment passes sign-in/upload/inference tests, split API and worker into two apps if CPU contention remains. The worker image already exists at backend/worker/Dockerfile; it runs without an HTTP port. A separate worker needs a deliberate wake/queue strategy. Do not set a three-second permanent polling loop against Neon without measuring compute usage.

## Altare resource pool

Altare docs currently specify the Always Free team pool as 6 GB memory, 150% CPU (1.5 cores), 10 GB disk, four server slots and one port per app. U3 Always Free has 10 GB across five buckets. Altare PostgreSQL Always Free has one database, 256 MB RAM and 1 GB disk. These are team-shared pool limits, not dedicated per-app quotas.

The API Docker image is approximately 1.78 GB in the local Docker cache; the worker image is approximately 785 MB. Altare requires enough app disk for the unpacked image and for a second image during an update. Start with one app and confirm the allocator's actual disk requirement before creating another app.

## Altare secrets required

Do not put secrets in Git or chat. Enter them in Altare's encrypted app environment settings.

API:
- JDBC_DATABASE_URL
- DATABASE_USER
- DATABASE_PASSWORD
- DATABASE_URL (used by the embedded worker)
- JWT_SECRET
- COOKIE_SECURE=true
- SUNDU_FRONTEND_ORIGIN=https://sundu-8g0.pages.dev
- SUNDU_FRONTEND_ORIGINS (production and preview origins)
- STORAGE_MODE=r2
- R2_ENDPOINT, R2_REGION, R2_ACCESS_KEY_ID, R2_SECRET_ACCESS_KEY, R2_BUCKET
- WORKER_MODE=embedded for the first single-container deployment.
- SUNDU_ONNX_MODEL_PATH=/app/worker/models/best.onnx
- SUNDU_DETECTION_CONFIDENCE=0.50, SUNDU_DETECTION_IOU=0.60, SUNDU_DETECTION_SAMPLE_FPS=8

Keep JWT_SECRET unchanged to preserve existing sessions. If it is rotated, all users must sign in again. No secret values belong in this file.

## Image publishing

publish-altare-images.yml builds Linux AMD64 images and publishes:
- ghcr.io/c-yogeetha/sundu-api:altare-latest
- ghcr.io/c-yogeetha/sundu-worker:altare-latest

After the first publish, set each GHCR package visibility to public or configure a read-only registry token in Altare's encrypted Docker registry settings. Do not paste a registry token into chat.

## Safe cutover checklist

1. Sign in to Altare Console and inspect the actual team resource pool and existing apps.
2. Confirm the API app can allocate enough disk for the unpacked image and an update. Keep one app initially.
3. Build/publish the API image; deploy it as a Docker App in an Asia location close to the user/database/storage.
4. Configure the secrets above through Altare's encrypted environment UI. Do not paste existing secrets in chat.
5. Test /actuator/health, CSRF, signup/login, tanks, direct presigned PUT, upload completion, worker processing, results, video GET and byte-range playback.
6. Test both positive and negative videos and inspect actual bounding boxes.
7. Only after all tests pass, update Cloudflare Pages SUNDU_API_ORIGIN to the Altare HTTPS app URL.
8. Keep Render intact for rollback until the Altare deployment has been stable. Do not delete old Neon rows or video objects during migration.

## Important current V3 model limitation

V3 is a single-class detector and emits frame-scoped boxes at a configured sample rate. It does not yet provide persistent fish identities or ByteTrack. A new V4 model cannot by itself make boxes continuous during motion; tracking and time interpolation must be implemented and tested as a separate pipeline layer.

## Phase 2 after cutover

- Split API and Python worker into separate Altare Docker Apps only after implementing and load-testing job wake-up, retries, and safe shutdown.
- Consider Altare U3 after testing presigned PUT/HEAD/GET/DELETE against a new bucket, then migrate object keys with checksum comparison.
- Consider Altare PostgreSQL only after database size, schema version compatibility, backups and restore are verified. Keep Neon until that migration is proven.
