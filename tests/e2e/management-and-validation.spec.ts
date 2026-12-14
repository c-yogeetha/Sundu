import { randomUUID } from 'node:crypto';
import { expect, test } from '@playwright/test';

async function registerAndCreateTank(page: import('@playwright/test').Page, fishCount: number) {
  const nonce = randomUUID().slice(0, 8);
  await page.goto('/app/signup');
  await page.getByLabel('Your name').fill('Management E2E ' + nonce);
  await page.getByLabel('Email address').fill('sundu-e2e-management-' + nonce + '@example.test');
  await page.getByLabel('Password').fill('Sundu-Management-Password-123!');
  await page.getByRole('button', { name: /Create account/ }).click();
  await expect(page).toHaveURL(/\/app\/overview$/);

  const tankName = 'Management tank ' + nonce;
  await page.getByRole('link', { name: 'Create tank' }).click();
  await page.getByLabel('Tank name').fill(tankName);
  await page.getByLabel('Number of fish').fill(String(fishCount));
  await page.getByRole('button', { name: /Save tank/ }).click();
  await expect(page).toHaveURL(/\/app\/overview$/);
  await expect(page.getByText(tankName, { exact: true })).toBeVisible();
}

test('fish roster supports duplicate protection, rename, archive and name reuse', async ({ page }) => {
  await registerAndCreateTank(page, 2);
  await page.getByRole('button', { name: /Manage fish/ }).click();

  const fishName = page.getByRole('textbox', { name: 'Fish name' });
  await fishName.fill('Sundu');
  await page.getByRole('button', { name: 'Add' }).click();

  const fishCard = page.locator('.fish-overview-card').first();
  await expect(fishCard).toBeVisible();

  // Case-insensitive duplicates must be rejected by the server.
  await fishName.fill('sundu');
  await page.getByRole('button', { name: 'Add' }).click();
  await expect(page.locator('.tank-fish-content .form-error')).toContainText('already exists');

  await fishCard.getByRole('button', { name: 'Rename' }).click();
  await page.getByRole('textbox', { name: 'Rename fish' }).fill('Sundu Senior');
  await fishCard.getByRole('button', { name: 'Save' }).click();
  await expect(fishCard).toContainText('Sundu Senior');

  await fishCard.getByRole('button', { name: 'Archive' }).click();
  await expect(page.locator('.fish-overview-card')).toHaveCount(0);

  // Archiving releases active capacity and should also release the old name.
  await fishName.fill('Sundu');
  await page.getByRole('button', { name: 'Add' }).click();
  await expect(page.locator('.fish-overview-card').filter({ hasText: 'Sundu' })).toBeVisible();

  // A second active fish reaches the configured capacity and hides the add form.
  await fishName.fill('Mori');
  await page.getByRole('button', { name: 'Add' }).click();
  await expect(page.locator('.fish-overview-card')).toHaveCount(2);
  await expect(page.getByRole('textbox', { name: 'Fish name' })).toHaveCount(0);
});

test('unsupported upload extensions are rejected before the upload request', async ({ page }) => {
  await registerAndCreateTank(page, 1);
  await page.getByRole('link', { name: 'Upload', exact: true }).click();
  await expect(page.getByRole('heading', { name: 'Upload a video' })).toBeVisible();

  await page.locator('input[type="file"]').setInputFiles({
    name: 'not-a-video.avi',
    mimeType: 'video/x-msvideo',
    buffer: Buffer.from('not a video'),
  });

  await expect(page.getByRole('alert')).toContainText('Choose an MP4, MOV or WebM video');
  await expect(page.getByRole('button', { name: /Upload and analyse/ })).toBeDisabled();
});
