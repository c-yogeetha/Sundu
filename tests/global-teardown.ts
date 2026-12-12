import { execFileSync } from 'node:child_process';
import { rmSync } from 'node:fs';
import { resolve } from 'node:path';

const root = process.cwd();
const compose = ['compose', '-f', 'backend/docker-compose.yml'];
const fixture = resolve(root, 'tests/fixtures/sundu-smoke.webm');

function docker(args: string[], capture = false) {
  return execFileSync('docker', [...compose, ...args], {
    cwd: root,
    encoding: capture ? 'utf8' : undefined,
    stdio: capture ? ['ignore', 'pipe', 'inherit'] : 'inherit',
    timeout: 60_000,
  });
}

export default async function globalTeardown() {
  const query = `SELECT a.stored_filename
    FROM analyses a JOIN users u ON u.id = a.user_id
    WHERE u.email LIKE 'sundu-e2e-%@example.test'
       OR u.email LIKE 'sundu-duplicate-%@example.test'
       OR u.email LIKE 'sundu-e2e-management-%@example.test';`;

  try {
    const output = docker(['exec', '-T', 'db', 'psql', '-A', '-t', '-q', '-U', 'sundu', '-d', 'sundu', '-c', query], true) as string;
    for (const key of output.split(/\r?\n/).map(value => value.trim()).filter(Boolean)) {
      // Generated local object keys are UUID + a supported extension. Never pass DB data
      // to a shell command without validating it first.
      if (/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\.(mp4|mov|webm)$/i.test(key)) {
        docker(['exec', '-T', 'api', 'rm', '-f', `/storage/${key}`]);
      }
    }

    docker([
      'exec', '-T', 'db', 'psql', '-v', 'ON_ERROR_STOP=1', '-U', 'sundu', '-d', 'sundu',
      '-c', `DELETE FROM users
        WHERE email LIKE 'sundu-e2e-%@example.test'
           OR email LIKE 'sundu-duplicate-%@example.test'
           OR email LIKE 'sundu-e2e-management-%@example.test';`,
    ]);
  } finally {
    rmSync(fixture, { force: true });
  }
}
