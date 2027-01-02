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

## Altare resource and latency plan

The current public Altare pricing page lists **Always Free as one app, 4 GiB RAM, 125% CPU and 15 GiB app disk**. An older documentation page still lists a 6 GB / 150% CPU / 10 GB pool, so use the live Console allocator as the final authority when creating the app. The free plan also includes 10 GB of U3 object storage, one managed Postgres database (256 MB RAM / 1 GB storage), and three team snapshots.

Altare's App Hosting product says apps remain online around the clock with no idle sleep. That directly addresses the current Render Free cold-start problem; it does not by itself guarantee faster YOLO inference. Render documents a 15-minute idle spin-down and approximately one-minute wake-up for Free web services.

The API image is approximately 1.78 GB in the CI/local build cache; the worker image is approximately 785 MB. Use one Docker App, not two, so the combined Spring API and embedded Python worker can use the available free CPU and memory. Allocate the whole available 4 GiB RAM, 125% CPU and 15 GiB disk to that app if the live Console confirms those limits. Altare's Docker Apps require disk for the unpacked image and enough room to install an update; the Console may raise the minimum automatically.

For Bengaluru traffic, try **Bangkok first** if the Console lists it as an Always Free location. It is the nearest listed Asia region to the user, while the current Neon database and object storage remain in Singapore. Measure /actuator/health, login and a real upload/inference round trip after deployment; compare Jakarta only if the Bangkok-to-Neon hop dominates. Do not assume a region is available on the free plan until the Console confirms it.

## Processing-performance changes

The worker now uses FFprobe to read the original video's frame rate before preprocessing. When that rate is available, FFmpeg drops frames to `min(source_fps, SUNDU_DETECTION_SAMPLE_FPS)` **before** scaling and encoding the temporary inference copy. The original upload is never modified. A 30 FPS source therefore produces an 8 FPS detector copy at the current default, instead of encoding all 30 FPS and discarding 22 frames out of every 30 later in OpenCV. Source timestamps, source FPS metadata and original-video frame numbers are preserved in the result contract.

This is a CPU-throughput optimization, not a GPU upgrade. Allocate the maximum CPU and RAM shown for the single Altare Docker App. Docker packages the current Spring API and Python worker; Docker alone does not accelerate ONNX inference.

Recommended first deployment:
- One Altare Docker App using `ghcr.io/c-yogeetha/sundu-api:altare-latest`, port `8080`.
- Set `WORKER_MODE=embedded`. The existing API supervises the Python queue worker and wakes it immediately after a job is committed. Do not deploy a second worker yet.
- On the current Always Free pricing, start with the full 125% CPU, 4 GiB RAM and 15 GiB disk assigned to this one app. Use port 8080; the Spring application reads the PORT environment variable and defaults to 8080.
- Keep Neon PostgreSQL and the existing S3-compatible video bucket unchanged in phase 1. Do not copy user uploads to ephemeral container disk.
- Keep Render running until health, sign-in, upload, queued inference, result retrieval, original video, and byte-range playback pass through Cloudflare Pages.

### V4 model handoff

The image build copies `backend/worker/models/best.onnx` into the runtime image. When the Colab training run completes, replace that file only with the validated V4 ONNX export and verify its SHA-256 against the release artifact. Set `SUNDU_MODEL_VERSION` to the actual released model identifier. If V4 is exported at 896×896, also set `SUNDU_DETECTION_MAX_SIDE=896`; otherwise the current 640-pixel preprocessing cap would discard detail before the model sees the frame. Benchmark 640 vs 896 on the actual Altare CPU allocation before selecting the production size. Keep the current V3 release as rollback until the V4 positive and verified no-fish clips pass.

For a V3 image keep `SUNDU_DETECTION_MAX_SIDE=640` and `SUNDU_MODEL_VERSION=sundu-yolo11n-v3`. Preserve `SUNDU_DETECTION_SAMPLE_FPS=8`, confidence and IoU while benchmarking so the comparison isolates compute changes rather than silently reducing detection coverage.

The worker supports `SUNDU_ONNX_THREADS` (default 1, capped at 4). Start at 1 thread on the 125%-CPU free allocation, then compare 2 threads using the same video and keep the faster setting if memory/CPU pressure stays acceptable. The worker logs download, preprocessing, inference, persistence and total duration per analysis. The worker now logs download, preprocessing, inference, persistence and total elapsed time per analysis.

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
- SUNDU_ONNX_THREADS=1 initially; compare with 2 threads after deployment
- SUNDU_DETECTION_CONFIDENCE=0.50, SUNDU_DETECTION_IOU=0.60, SUNDU_DETECTION_SAMPLE_FPS=8

Keep JWT_SECRET unchanged to preserve existing sessions. If it is rotated, all users must sign in again. No secret values belong in this file.

## Image publishing

publish-altare-images.yml builds Linux AMD64 images and publishes:
- ghcr.io/c-yogeetha/sundu-api:altare-latest
- ghcr.io/c-yogeetha/sundu-worker:altare-latest

After the first publish, set each GHCR package visibility to public or configure a read-only registry token in Altare's encrypted Docker registry settings. Do not paste a registry token into chat.

## Container registry access

The successful GitHub Actions run publishes both Linux AMD64 images to GHCR, tagged with altare-latest and the source commit SHA. Before creating the Docker App, check each package's visibility:
- If the package is public, Altare can pull it without registry credentials.
- If it is private, configure a GitHub username and a read-only Personal Access Token with read:packages in Altare's encrypted Private registry setting. Do not put that token in Git, a PR, or chat. Altare stores registry credentials encrypted and only uses them to pull the image.

Use ghcr.io/c-yogeetha/sundu-api:altare-latest as the only app image for phase 1. The standalone worker image is published for later use but must not be deployed as a second worker while the API runs WORKER_MODE=embedded.
## Safe cutover checklist

1. Sign in to Altare Console and inspect the Always Free plan, existing apps, and remaining resources.
2. Verify GHCR visibility; configure encrypted read-only registry credentials only if the package is private.
3. Create one Docker App from ghcr.io/c-yogeetha/sundu-api:altare-latest, port 8080, in Bangkok if the Console offers it on the free plan. Assign the available app resources.
4. Configure the environment variables above in Altare's encrypted app settings. Reuse the existing JWT_SECRET and database/storage credentials without exposing them in Git or chat.
5. Test the actuator health endpoint, CSRF, signup/login, tanks, direct presigned PUT, upload completion, embedded worker processing, result retrieval, original video and byte-range playback.
6. Test one positive and one verified no-fish video; compare detection boxes and per-stage worker timings.
7. Only after all tests pass, update Cloudflare Pages SUNDU_API_ORIGIN to the Altare HTTPS app URL and verify login cookies remain valid.
8. Keep Render intact for rollback until Altare is stable. Do not delete or migrate Neon rows or current video objects in phase 1.

## Important current V3 model limitation

V3 is a single-class detector and emits frame-scoped boxes at a configured sample rate. It does not yet provide persistent fish identities or ByteTrack. A new V4 model cannot by itself make boxes continuous during motion; tracking and time interpolation must be implemented and tested as a separate pipeline layer.

## Phase 2 after cutover

- Split API and Python worker into separate Altare Docker Apps only after implementing and load-testing job wake-up, retries, and safe shutdown.
- Consider Altare U3 after testing presigned PUT/HEAD/GET/DELETE against a new bucket, then migrate object keys with checksum comparison.
- Consider Altare PostgreSQL only after database size, schema version compatibility, backups and restore are verified. Keep Neon until that migration is proven.
