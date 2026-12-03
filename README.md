# Sundu

Sundu is a goldfish-first, uploaded-video behaviour-observation platform.

## Architecture

The agreed target architecture is documented in **[ARCHITECTURE.md](./ARCHITECTURE.md)**.

- **Frontend:** React + TypeScript + Vite, hosted on Cloudflare Pages.
- **API:** Spring Boot 3 / Java 21, hosted as a Vercel container Service.
- **Background analysis:** Python worker hosted as a Vercel Daemon.
- **Database:** managed PostgreSQL with Flyway migrations.
- **Media storage:** private Cloudflare R2 bucket; the browser uploads clips through short-lived presigned URLs.
- **ML pipeline:** ONNX Runtime + OpenCV + ByteTrack + configured behaviour-scoring rules.

## Current implementation

- Public website and app shell are implemented.
- Spring Boot authentication, tank CRUD and the first analysis/job slice exist in the backend workspace.
- A local FastAPI mock worker exists for Docker Compose.
- A Vercel-oriented R2 upload path and database-polling worker skeleton are present as work in progress.
- The worker still returns MOCK_NO_MODEL; no live fish detections, stress scores or annotated videos are generated yet.
- The frontend preview flows still need to be connected to the Spring Boot API.
- Production Vercel, PostgreSQL and R2 resources have not yet been deployed and verified together.

## Run the frontend locally

    npm install
    npm run dev

## Run the local backend stack

See [backend/README.md](./backend/README.md). The local Docker Compose stack is run from backend/.

## Product truth and limitations

Sundu analyses uploaded clips only. It does not provide live camera monitoring or veterinary diagnosis. Until the trained detector and behaviour pipeline are integrated and evaluated, the worker must report MOCK_NO_MODEL and must not fabricate fish detections, stress scores or annotated videos.

## Design system

Navy #0B2A4A, blue #1F6FEB, sky #8EC9FF, foam #EAF5FF, white #FFFFFF. Red #E5484D and green #2FB67C are reserved for real detection/alert states. Fraunces is used for editorial headings and Inter for body/UI.
