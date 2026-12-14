import { execFileSync } from 'node:child_process';
import { mkdirSync } from 'node:fs';
import { dirname, resolve } from 'node:path';

const root = process.cwd();
const compose = ['compose', '-f', 'backend/docker-compose.yml'];
const fixture = resolve(root, 'tests/fixtures/sundu-smoke.webm');

function docker(args: string[]) {
  execFileSync('docker', [...compose, ...args], {
    cwd: root,
    stdio: 'inherit',
    timeout: 180_000,
  });
}

async function waitForApi(url: string) {
  const deadline = Date.now() + 90_000;
  let lastError: unknown;
  while (Date.now() < deadline) {
    try {
      const response = await fetch(url, { signal: AbortSignal.timeout(3_000) });
      if (response.ok && (await response.json() as { status?: string }).status === 'UP') return;
    } catch (error) {
      lastError = error;
    }
    await new Promise(resolve => setTimeout(resolve, 1_500));
  }
  throw new Error(`Sundu API did not become healthy at ${url}: ${String(lastError)}`);
}

export default async function globalSetup() {
  // The Playwright webServer command starts Compose before Vite is launched.
  // Keep this health wait as a guard before generating the fixture.
  await waitForApi('http://127.0.0.1:8080/actuator/health');

  // Keep the synthetic clip generated inside the API image, where ffmpeg is installed.
  mkdirSync(dirname(fixture), { recursive: true });
  docker([
    'exec', '-T', 'api', 'ffmpeg', '-hide_banner', '-loglevel', 'error',
    '-f', 'lavfi', '-i', 'color=c=blue:s=320x240:r=15',
    '-t', '2', '-an', '-c:v', 'libvpx', '-deadline', 'realtime',
    '-cpu-used', '8', '-b:v', '100k', '-y', '/tmp/sundu-playwright-smoke.webm',
  ]);
  docker(['cp', 'api:/tmp/sundu-playwright-smoke.webm', 'tests/fixtures/sundu-smoke.webm']);

}
