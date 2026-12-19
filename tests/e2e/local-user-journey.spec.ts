import { randomUUID } from 'node:crypto';
import { resolve } from 'node:path';
import { expect, test } from '@playwright/test';

const videoPath = resolve(process.cwd(), 'tests/fixtures/sundu-smoke.webm');

test('a new user can register, create a tank, upload a clip, review the detector result and restore it', async ({ page, context }) => {
  const nonce = randomUUID().slice(0, 8);
  const name = `Sundu E2E ${nonce}`;
  const email = `sundu-e2e-${nonce}@example.test`;
  const tankName = `E2E Aquarium ${nonce}`;
  const filename = `sundu-e2e-${nonce}.webm`;

  // Registration must establish a real server-side session, not just a frontend preview user.
  await page.goto('/app/signup');
  await page.getByLabel('Your name').fill(name);
  await page.getByLabel('Email address').fill(email);
  await page.getByLabel('Password').fill('Sundu-E2E-Password-123!');
  await page.getByRole('button', { name: /Create account/ }).click();
  await expect(page).toHaveURL(/\/app\/overview$/);
  await expect(page.getByRole('heading', { name: 'Your tanks' })).toBeVisible();

  const cookies = await context.cookies();
  const session = cookies.find(cookie => cookie.name === 'SUNDU_SESSION');
  expect(session, 'registration should set the HttpOnly session cookie').toBeTruthy();
  expect(session?.httpOnly).toBe(true);
  expect(session?.sameSite).toBe('Lax');

  // Create a tank through the actual workspace form.
  await page.getByRole('link', { name: 'Create tank' }).click();
  await expect(page.getByRole('heading', { name: 'Create a tank' })).toBeVisible();
  await page.getByLabel('Tank name').fill(tankName);
  await page.getByLabel('Number of fish').fill('2');
  await page.getByLabel('Water volume (litres)').fill('40');
  await page.getByLabel('Water temperature (°C)').fill('25');
  await page.getByRole('button', { name: /Save tank/ }).click();
  await expect(page).toHaveURL(/\/app\/overview$/);
  await expect(page.getByText(tankName, { exact: true })).toBeVisible();

  // Upload a short synthetic video; the local dev build should use multipart, not R2.
  await page.getByRole('link', { name: 'Upload', exact: true }).click();
  await expect(page.getByRole('heading', { name: 'Upload a video' })).toBeVisible();
  await page.locator('input[type="file"]').setInputFiles({ name: filename, mimeType: 'video/webm', buffer: await import('node:fs').then(fs => fs.readFileSync(videoPath)) });
  await expect(page.getByText(filename, { exact: true })).toBeVisible({ timeout: 15_000 });
  await page.getByLabel('Fish name (optional)').fill('Sundu');
  await page.getByLabel('Choose a tank').selectOption({ label: tankName });
  await page.getByRole('button', { name: /Upload and analyse/ }).click();

  // Worker completion is asynchronous. The UI must retrieve and render the explicit mock result.
  await expect(page).toHaveURL(/\/app\/analysis$/);
  await expect(page.getByText(filename, { exact: true })).toBeVisible();
  await expect(page.getByText('Fish detection complete')).toBeVisible({ timeout: 30_000 });
  await expect(page.getByRole('heading', { name: 'Object detection summary' })).toBeVisible();
  await expect(page.getByText(/ByteTrack, behaviour metrics and care suggestions are not enabled/i)).toBeVisible();
  await expect(page.getByRole('button', { name: /View original video/ })).toBeVisible();
  await page.getByRole('button', { name: /View original video/ }).click();
  const originalVideo = page.locator('video.analysis-video').first();
  await expect(originalVideo).toBeVisible();
  await expect(originalVideo).toHaveAttribute('src', /\/api\/analyses\/[^/]+\/video$/);

  // Soft-delete and restore the same video from the actual storage UI.
  await page.getByRole('link', { name: 'Storage', exact: true }).click();
  await expect(page.getByRole('heading', { name: 'Your clips' })).toBeVisible();
  const savedClip = page.locator('.recent-row').filter({ hasText: filename });
  await expect(savedClip).toBeVisible();
  await savedClip.getByRole('button', { name: /Move to bin/ }).click();

  const recycledClip = page.locator('.recent-row').filter({ hasText: filename });
  await expect(page.getByRole('heading', { name: 'Recycle bin' })).toBeVisible();
  await expect(recycledClip).toBeVisible();
  await recycledClip.getByRole('button', { name: /Restore/ }).click();

  await expect(page.getByRole('heading', { name: 'Your clips' })).toBeVisible();
  await expect(page.locator('.recent-row').filter({ hasText: filename })).toBeVisible();
  await expect(page.getByText('Your recycle bin is empty.')).toBeVisible();
});

test('invalid login credentials are not mislabeled as expired sessions', async ({ page }) => {
  const nonce = randomUUID().slice(0, 8);

  await page.goto('/app/login');
  await page.getByLabel('Email address').fill(`missing-${nonce}@example.test`);
  await page.getByLabel('Password').fill('Sundu-Invalid-Password-123!');
  await page.getByRole('button', { name: /Sign in/ }).click();

  await expect(page.getByRole('alert')).toContainText('Email or password is incorrect');
  await expect(page.getByRole('alert')).not.toContainText('session has expired');
});

test('duplicate registration is rejected by the API and shown to the user', async ({ page }) => {
  const nonce = randomUUID().slice(0, 8);
  const email = `sundu-duplicate-${nonce}@example.test`;
  const password = 'Sundu-Duplicate-Password-123!';

  await page.goto('/app/signup');
  await page.getByLabel('Your name').fill(`Duplicate Test ${nonce}`);
  await page.getByLabel('Email address').fill(email);
  await page.getByLabel('Password').fill(password);
  await page.getByRole('button', { name: /Create account/ }).click();
  await expect(page).toHaveURL(/\/app\/overview$/);

  await page.getByRole('button', { name: 'Open profile menu' }).click();
  const profileDropdown = page.locator('.profile-dropdown');
  await expect(profileDropdown).toBeVisible();
  await profileDropdown.getByRole('button', { name: /Sign out/ }).click();
  await expect(page).toHaveURL(/\/app\/login$/);
  await page.getByRole('link', { name: 'Create an account' }).click();
  await page.getByLabel('Your name').fill(`Duplicate Test ${nonce}`);
  await page.getByLabel('Email address').fill(email);
  await page.getByLabel('Password').fill(password);
  await page.getByRole('button', { name: /Create account/ }).click();
  await expect(page.getByRole('alert')).toContainText('already exists');
});
