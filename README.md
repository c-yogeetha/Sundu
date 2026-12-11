# Sundu

Sundu is a goldfish-first, uploaded-video behaviour-observation platform.

## Architecture and deployment

- **Frontend:** React + TypeScript + Vite, deployed on Cloudflare Pages.
- **Same-origin API bridge:** Cloudflare Pages Function at `functions/api/[[path]].ts`.
- **Backend API:** Spring Boot 3.5 / Java 21, intended for a Vercel Service container.
- **Background worker:** Python Vercel Daemon; PostgreSQL-backed pull queue.
- **Database:** PostgreSQL + Flyway. Supabase Free is a suggested staging option, not provisioned.
- **Media:** private Cloudflare R2 bucket; the browser uploads video bytes directly using presigned URLs.
- **Inference target:** ONNX Runtime CPU + OpenCV + ByteTrack + versioned behaviour-scoring rules.

Read [ARCHITECTURE.md](./ARCHITECTURE.md) for the system design, [documentation/README.md](./documentation/README.md) for the SIP technical explanations, and [backend/VERCEL_DEPLOYMENT.md](./backend/VERCEL_DEPLOYMENT.md) for the current Vercel, PostgreSQL and R2 setup. A temporary Render integration-test guide is available at [documentation/RENDER_TEST_DEPLOYMENT.md](./documentation/RENDER_TEST_DEPLOYMENT.md).

## Current implementation status

### Frontend
- Public site and signed-in app shell are deployed on Cloudflare Pages.
- The app sidebar supports desktop collapse/restore and a mobile slide-out drawer.
- The app now calls a typed same-origin API client for login/signup, tanks, fish records and care notes, direct video upload with progress, analysis status/results, detection events, notifications and storage. It includes tank/fish management, event filters and result rendering for annotated media when available.

### Backend code in the working tree
- Spring Boot auth, cookie session, CSRF, tank CRUD and owner checks.
- Flyway schema V1–V5 for users/tanks, analyses, R2 upload metadata, fish/tracks/events/notifications and persisted retry attempts.
- Direct-to-R2 upload-intent/completion flow with ffprobe validation and immutable final object keys.
- Fish, track, event, notification and storage/recycle-bin API modules.
- Python Daemon with a small PostgreSQL connection pool, atomic job claims, bounded retries, expired pending-upload cleanup and seven-day recycle-bin purge.
- Docker Compose retains the local HTTP mock worker.

### Not yet completed or verified
- The Python Daemon still returns `MOCK_NO_MODEL`. It does not yet perform ONNX detection, ByteTrack, stress scoring, track/event persistence, annotated video or crop generation.
- The Cloudflare Pages Function currently returns HTTP 503 for `/api/*` because `SUNDU_API_ORIGIN` is not configured yet. The new frontend integration is therefore not live-tested against the backend.
- PostgreSQL and R2 resources have not been provisioned or connected with production credentials.
- Vercel Services/Daemon and the Cloudflare Pages proxy have not yet been deployed and tested together.
- The current Box environment has no Docker daemon. Compose configuration is validated, but the containers and Flyway migrations have not been run against a live PostgreSQL instance.
- Full live end-to-end verification is still pending; the current worker returns no detections until the model is integrated.

## Local development

Frontend:

```bash
npm install
npm run dev
```

Backend stack:

```bash
cd backend
cp .env.example .env
docker compose up --build
```

See [backend/README.md](./backend/README.md) for backend commands and tests.

## Product truth and limitations

Sundu analyses uploaded video clips only; it does not monitor a live camera and does not provide veterinary diagnosis. Until the trained detector and behaviour pipeline are integrated and evaluated, the worker must return `MOCK_NO_MODEL`, an empty fish list and explicit warnings. Do not invent detections, scores or annotated videos.

## Design system

Navy `#0B2A4A`, blue `#1F6FEB`, sky `#8EC9FF`, foam `#EAF5FF`, white `#FFFFFF`. Red `#E5484D` and green `#2FB67C` are reserved for real detection/alert states. Fraunces is used for editorial headings and Inter for body/UI.
