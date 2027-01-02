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

## Processing-performance changes

The worker now uses FFprobe to read the original video's frame rate before preprocessing. When that rate is available, FFmpeg drops frames to `min(source_fps, SUNDU_DETECTION_SAMPLE_FPS)` **before** scaling and encoding the temporary inference copy. The original upload is never modified. A 30 FPS source therefore produces an 8 FPS detector copy at the current default, instead of encoding all 30 FPS and discarding 22 frames out of every 30 later in OpenCV. Source timestamps, source FPS metadata and original-video frame numbers are preserved in the result contract.

This is a CPU-throughput optimization, not a GPU upgrade. Altare's Always Free pool is shared by the team and tops out at 150% CPU (1.5 cores); allocate the largest permitted CPU share to the first inference app and leave adequate RAM for the worker and JVM. Docker packages the current Spring API and Python worker; Docker alone does not accelerate ONNX inference.

Recommended first deployment:
- One Altare Docker App using `ghcr.io/c-yogeetha/sundu-api:altare-latest`, port `8080`.
- Set `WORKER_MODE=embedded`. The existing API supervises the Python queue worker and wakes it immediately after a job is committed. Do not deploy a second worker yet.
- Start with up to 150% CPU and approximately 4 GB memory for the combined API/worker app, subject to the team-pool allocator. Allocate enough disk for the image plus an update; Altare's Docker App guide asks for at least 5 GB of disk.
- Keep Neon PostgreSQL and the existing S3-compatible video bucket unchanged in phase 1. Do not copy user uploads to ephemeral container disk.
- Keep Render running until health, sign-in, upload, queued inference, result retrieval, original video, and byte-range playback pass through Cloudflare Pages.

### V4 model handoff

The image build copies `backend/worker/models/best.onnx` into the runtime image. When the Colab training run completes, replace that file only with the validated V4 ONNX export and verify its SHA-256 against the release artifact. Set `SUNDU_MODEL_VERSION` to the actual released model identifier. If V4 is exported at 896×896, also set `SUNDU_DETECTION_MAX_SIDE=896`; otherwise the current 640-pixel preprocessing cap would discard detail before the model sees the frame. Benchmark 640 vs 896 on the actual Altare CPU allocation before selecting the production size. Keep the current V3 release as rollback until the V4 positive and verified no-fish clips pass.

For a V3 image keep `SUNDU_DETECTION_MAX_SIDE=640` and `SUNDU_MODEL_VERSION=sundu-yolo11n-v3`. Preserve `SUNDU_DETECTION_SAMPLE_FPS=8`, confidence and IoU while benchmarking so the comparison isolates compute changes rather than silently reducing detection coverage.

The worker supports `SUNDU_ONNX_THREADS` (default 1, capped at 4). Start the Altare CPU benchmark at 2 threads against 1 thread, compare the worker's logged `inference=` duration on the same video, and retain whichever is faster without causing memory pressure. The worker now logs download, preprocessing, inference, persistence and total elapsed time per analysis.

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
- SUNDU_MODEL_VERSION=sundu-yolo11n-v3 (change only when a validated V4 model is released)
- SUNDU_DETECTION_MAX_SIDE=640 (use 896 only for an 896-pixel V4 export after CPU benchmarking)
- SUNDU_ONNX_THREADS=2 for the initial Altare benchmark; compare with 1 thread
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
