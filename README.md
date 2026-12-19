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
- **AI:** V3 YOLO11n ONNX inference is integrated into the worker. It returns `DETECTOR_ONLY` per-frame fish boxes and summaries; ByteTrack and behaviour analysis are pending.

See [backend/README.md](./backend/README.md) for Codespaces setup, API checks and test commands. See [ARCHITECTURE.md](./ARCHITECTURE.md) and [documentation/ML_INTEGRATION_CONTRACT.md](./documentation/ML_INTEGRATION_CONTRACT.md) for architecture and the model integration contract.

## Implemented backend and frontend functionality

- Registration, login, logout, owner-scoped sessions, JWT HttpOnly cookie and CSRF handling.
- 30-day maximum JWT session cookie by default (configurable downwards with `SESSION_TTL_SECONDS`); invalid login details are reported separately from expired sessions.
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

The Docker-backed Playwright run initially exposed a CORS mismatch: the browser tests use `http://127.0.0.1:5173`, while the Compose API default allowed only `http://localhost:5173`. The Compose default is now aligned with the test origin. The updated pull request CI run must pass before the browser-level suite is considered verified. See the linked Actions run for the result.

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

## Fish detector V3 (19 December 2026)

The selected single-class model is YOLO11n (`0 = fish`), fine-tuned from the V2 checkpoint. Its ONNX release is packaged in `backend/worker/models/best.onnx`; model contract, provenance and training/evaluation artifacts are under `ml-artifacts/v3/release/`.

### Original aquarium exam regression

V3 was evaluated on the original 454-image Sundu exam set attached to the Kaggle `Sundu dataset` notebook input. The evaluation used the exact ONNX file packaged in the worker, confidence thresholds 0.30 and 0.50, NMS IoU 0.60, a 50-detection-per-frame cap, and one-to-one ground-truth matching at box IoU 0.50. All 454 images and 454 label files were readable; the exam contains 150 fish-positive images, 304 negative-only images and 1,071 labelled fish boxes. The exam was not used to tune the thresholds.

| Exam measurement | V3 at 0.30 | V3 at 0.50 |
|---|---:|---:|
| Fish-positive images detected | 138 / 150 | 128 / 150 |
| Fish-positive images missed | 12 | 22 |
| Negative-only images falsely flagged | 18 / 304 | 5 / 304 |
| Negative-only image false-alarm rate | 5.92% | 1.64% |
| Fish boxes correctly matched | 755 / 1,071 | 602 / 1,071 |
| Individual fish boxes missed | 316 | 469 |
| Extra predicted boxes | 263 | 83 |
| Box precision | 74.17% | 87.88% |
| Box recall | 70.49% | 56.21% |

The recorded V2 baseline at confidence 0.30 falsely flagged 227 of the same 304 negative-only exam images (74.67%). V3 at 0.30 reduces that count to 18 (5.92%) while detecting fish in 138 of 150 positive images. V3 at 0.50 is more conservative and has fewer false alarms, but also lower fish recall. These are image-level false-alarm counts and box-level matching metrics; they are not a claim that every individual fish is tracked correctly. The machine-readable report and per-image results are `sundu_v3_original_exam_eval.json` and `sundu_v3_original_exam_per_image.csv` in the release directory.

### Separate held-out test split

The V3 group-held-out test split contains 453 images (392 positive and 61 negative-only). At its validation-selected confidence 0.50, V3 achieved mAP50 0.8481 and mAP50–95 0.4976; it detected fish in 376/392 positive images and falsely flagged 4/61 negative-only images. This is separate from the original 454-image exam and must not be represented as the old exam result.

### Scope and limitations

The worker runs CPU ONNX inference on sampled video frames (default 8 FPS) and returns `DETECTOR_ONLY` results. It deliberately leaves `fish[]` empty until ByteTrack creates stable identities. Behaviour metrics, stress interpretation, events and care suggestions are not yet implemented. The detector does not diagnose disease or stress. Review detections on real uploaded aquarium footage before proceeding to behaviour analysis.

## AI/model integration status

V3 ONNX inference is integrated in the active PostgreSQL worker code. The worker samples video frames and persists `DETECTOR_ONLY` frame boxes and summary counts. It does not yet execute ByteTrack, produce stable fish identities, calculate behaviour metrics, generate care suggestions, or create annotated MP4s/crops. The production API/worker deployment is not yet connected to the Cloudflare Pages frontend; see Hosted deployment status above. In the analysis page, sampled-frame bounding boxes are overlaid on the original video during playback. Follow [ML_INTEGRATION_CONTRACT.md](./documentation/ML_INTEGRATION_CONTRACT.md) for the current result contract and remaining steps.
