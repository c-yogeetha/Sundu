# Sundu

Sundu is a video-based goldfish behaviour observation platform dedicated to the user's late fish, Sundu.

## Current implementation

- Public React + TypeScript + Vite website and application shell.
- Browser-local preview flows remain clearly labelled as preview; they are not server authentication or real analysis.
- `backend/` now contains the first Spring Boot + PostgreSQL backend slice and a separate FastAPI mock inference worker.
- The mock worker intentionally returns no fish detections or stress scores. Real model inference is a later integration phase.

## Stack

- Frontend: React, TypeScript, Vite, Tailwind CSS, Framer Motion, Lucide.
- Main API: Spring Boot 3.5.9, Java 21 target, Spring Security, BCrypt, JWT HttpOnly cookie, PostgreSQL, Flyway.
- Worker: Python 3.12, FastAPI; currently a contract-only mock worker.
- Local orchestration: Docker Compose.

## Run the frontend

```bash
npm install
npm run dev
```

## Run the backend stack

See [`backend/README.md`](backend/README.md). Docker Compose is run from the `backend/` directory.

## Current API scope

Authentication (JWT HttpOnly cookie plus CSRF token), tank CRUD, video upload validation, analysis job creation/status/result endpoints. The frontend is not yet wired to these endpoints; its existing preview API remains browser-local until the next integration phase.

## Product scope and safety

Sundu analyses uploaded clips only. It does not provide live camera monitoring or veterinary diagnosis. Until a validated goldfish model is integrated, the backend mock worker explicitly reports that no fish analysis was performed. Any future rule-based output must be labelled as possible stress signs, not a diagnosis.

## Design system

Navy `#0B2A4A`, blue `#1F6FEB`, sky `#8EC9FF`, foam `#EAF5FF`, white `#FFFFFF`. Red `#E5484D` and green `#2FB67C` are reserved for real detection/alert states. Fraunces is used for editorial headings and Inter for body/UI.

## Git workflow

No commit or push has been made by the assistant. The repository's current GitHub `main` branch was empty when checked; the working project remains in the saved Box workspace. The user owns the initial commit and push.
