# Sundu — Agent Instructions

## Product
Sundu is a video-based goldfish behaviour observation platform dedicated to the user's late fish, Sundu. The first release analyses uploaded clips only. It does not provide live camera monitoring, SMS/buzzer alerts, or veterinary diagnosis.

## Source of truth
- The user's uploaded two-page hand-drawn UI sketches are the visual source of truth.
- The user's `Implementation Plan: Fish Stress Detection Web App.md` is the implementation and delivery source of truth.
- Do not silently redesign the interface or replace the agreed stack.

## Architecture
- One repository and one React app. Public site at `/`; authenticated app routes under `/app/*`.
- Frontend: React + TypeScript + Vite, Tailwind CSS, Framer Motion, Lucide icons, small Canvas layer only where useful.
- Main backend: Spring Boot 3 / Java 21, PostgreSQL, Flyway, Spring Security, JWT in httpOnly Secure SameSite cookies.
- **Active local development (12 December 2026):** GitHub Codespaces runs the Vite frontend plus a Docker Compose stack containing the Spring Boot API, PostgreSQL and a Python polling daemon. The daemon claims durable jobs from PostgreSQL and reads local videos from the shared Docker named volume. Keep the Codespaces frontend port private; do not expose PostgreSQL or the worker port.
- In Vite development mode, the frontend uploads multipart video to the local Spring API. Production builds retain the planned direct-to-R2 upload contract. The local PostgreSQL worker returns MOCK_NO_MODEL; it does not perform detection or scoring.
- **Cloud deployment is paused/deferred.** Earlier Oracle/Cloudflare deployment notes are historical options, not active provisioning instructions. Do not create, migrate to or pay for Oracle, Vercel, Render, GCP or other cloud infrastructure without the user's explicit approval.
- AI inference is a future separate worker capability using ONNX Runtime + OpenCV; the user owns training, model selection and validation. Integrate only after the user supplies the validated model and asks for integration.
- Tracker target: ByteTrack; no DeepSORT requirement.

## Responsibilities
- User owns dataset research, model training, model evaluation and delivery of `best.onnx` plus a model card.
- Assistant implements frontend, Spring Boot backend, database, integration, test automation, deployment configuration and documentation.
- Integrate the model through the documented worker contract. Do not block frontend/backend progress on model training.

## Design rules
- Palette: navy `#0B2A4A`, blue `#1F6FEB`, sky `#8EC9FF`, foam `#EAF5FF`, white `#FFFFFF`.
- Red `#E5484D` and green `#2FB67C` are reserved for stress/normal detection boxes and alerts.
- Fraunces (or similar handwritten/editorial serif) for headings/tagline only; Inter or DM Sans for body/UI.
- Use an 8px spacing grid, consistent content width, section spacing, radius and shadow.
- Public navbar is frosted glass. Public hero uses slowly moving blue waves. Bubble/cursor effects are disabled for touch and `prefers-reduced-motion`.
- Use custom SVG fish/bubbles, not random stock fish imagery. Use the user's portrait and provided media only when supplied.
- App has a normal pointer; fish cursor only on public pages if introduced.
- Every screen needs loading, empty, error and success states. Mobile-first down to 360px, keyboard usable, contrast at least 4.5:1, reduced motion supported.

## Product truth and safety
- Never invent statistics, datasets, test metrics, AI accuracy, or model capabilities.
- Clearly label preview/mock data. Do not display mock data as real analysis.
- If no labelled stressed-fish dataset exists, present a rule-based behaviour indicator as “possible stress signs”, never a diagnosis.
- Vertical position/surface/bottom metrics are side-view only; disable them for top view.
- Supported upload target: MP4/MOV/WebM, max 50 MB, max 60 seconds; validate actual media metadata, not just extensions.
- Do not claim the system works on every video. Show quality warnings or “no fish found” when appropriate.

## Working rules
- Work phase by phase and keep changes scoped.
- Run type checks, tests and a production build after each meaningful phase; report exactly what was verified.
- For local browser journeys, use Playwright (`npm run typecheck:e2e`, `npm run test:e2e`). Its global setup starts the local Compose stack and generates a synthetic video; teardown must remove only its own test accounts and media.
- Do not commit or push. The user owns Git commits and pushes.
- Do not add paid services or change architecture without asking first.
- Do not hard-code secrets. Maintain `.env.example` only.
