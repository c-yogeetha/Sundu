# Sundu Documentation

This folder contains technical material for the SIP project. The current implementation workflow is local-first in GitHub Codespaces; cloud deployment guides below describe the deferred production target.

## Main reference

- [ML Integration Contract](./ML_INTEGRATION_CONTRACT.md) — the current worker adapters, exact result JSON shape, database mapping, generated object keys and handoff checklist.
- [SIP Technical Explanation and Architecture FAQ](./SIP_TECHNICAL_EXPLANATION.md) — product scope, architecture, upload limits, PostgreSQL vs R2, worker behaviour, the future CV pipeline, model weights/confidence/FPS, BCrypt, hosting options (Vercel, Render and Oracle), and testing/release status.
- [Temporary Render Integration Test Guide](./RENDER_TEST_DEPLOYMENT.md) — an alternative deployment experiment; not part of the active local development stack.

## Other architecture files

- [System Architecture](../ARCHITECTURE.md) — technical architecture and API/data-flow reference.
- [Backend Deployment Guide](../backend/VERCEL_DEPLOYMENT.md) — current Vercel deployment configuration.
- [Cloudflare Deployment Guide](../CLOUDFLARE_DEPLOY.md) — frontend hosting and API proxy configuration.

**Local verification:** On 12 December 2026, the Codespace ran Docker Compose with PostgreSQL 17, Spring Boot and the Python PostgreSQL-polling worker. Spring tests (45), Python tests (17), 4 Playwright Chromium journeys, frontend and E2E type-checks, and the Vite build passed. Flyway V1–V6 applied. Cloud/R2 integration and model inference remain unverified.

**Accuracy rule:** Distinguish implemented code, locally tested code, deployed services, and future planned work. Do not claim real fish detection or stress scoring until a validated model and inference pipeline have been integrated and evaluated.
