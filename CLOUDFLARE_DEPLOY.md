# Sundu frontend — Cloudflare Pages

The React/Vite frontend is deployed separately from the API.

## Cloudflare Pages build settings

- Repository: `c-yogeetha/Sundu`
- Production branch: `main`
- Framework preset: `Vite`
- Root directory: `/`
- Build command: `npm run build`
- Build output directory: `dist`
- Node.js: `22`

`wrangler.toml` records the Pages project name and output directory for Wrangler-based deploys. The build copies `public/_routes.json` into `dist`; it limits Pages Function invocations to `/api/*`, leaving static assets on the Pages CDN.

## Git-connected deployment (recommended)

Create a Pages project from **Workers & Pages → Create application → Pages → Connect to Git** and select `c-yogeetha/Sundu`. Configure the build settings above. Cloudflare Pages then deploys each push to `main` automatically and creates preview deployments for other branches.

## Required Pages Function variable

In **Settings → Variables and Secrets**, set `SUNDU_API_ORIGIN` for both Production and Preview to the HTTPS origin of the deployed Vercel API Service, for example `https://<your-sundu-api-service>.vercel.app`. Do not include a path suffix. Until this is configured, `/api/*` deliberately returns HTTP 503; the public landing page can still load.

## Direct Wrangler deployment (alternative)

After authenticating Wrangler with a Cloudflare account that has Pages Write permission:

```bash
npm ci
npm run build
npx wrangler pages project create sundu-frontend --production-branch main
npx wrangler pages deploy dist --project-name sundu-frontend
```

Do not use both deployment methods for the same Pages project. Prefer Git integration for this repository.
