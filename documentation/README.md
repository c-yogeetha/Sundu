# Sundu Documentation

This folder contains technical material for the SIP project.

## Main reference

- [SIP Technical Explanation and Architecture FAQ](./SIP_TECHNICAL_EXPLANATION.md) — product scope, architecture, upload limits, PostgreSQL vs R2, worker behaviour, the future CV pipeline, model weights/confidence/FPS, BCrypt, hosting options (Vercel, Render and Oracle), and testing/release status.
- [Temporary Render Integration Test Guide](./RENDER_TEST_DEPLOYMENT.md) — how to configure the API and worker on Render, connect Cloudflare Pages/R2, and run the real service-integration test.

## Other architecture files

- [System Architecture](../ARCHITECTURE.md) — technical architecture and API/data-flow reference.
- [Backend Deployment Guide](../backend/VERCEL_DEPLOYMENT.md) — current Vercel deployment configuration.
- [Cloudflare Deployment Guide](../CLOUDFLARE_DEPLOY.md) — frontend hosting and API proxy configuration.

**Accuracy rule:** Distinguish implemented code, locally tested code, deployed services, and future planned work. Do not claim real fish detection or stress scoring until a validated model and inference pipeline have been integrated and evaluated.
