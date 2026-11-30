import { expect, test } from '@playwright/test';
import { inviteCandidate, loginAsAdmin } from './helpers';

test.describe('invites', () => {
  test.beforeEach(async ({ page }) => {
    await loginAsAdmin(page);
  });

  test('an invalid email is rejected', async ({ page }) => {
    await page.goto('/invites/new');
    await page.getByLabel('Name').fill('Probe Candidate');
    await page.getByLabel('Email').fill('not-an-email');
    await page.getByRole('button', { name: 'Send invite' }).click();
    await expect(page.getByText('Enter a valid email address.')).toBeVisible();
    await expect(page.getByLabel('Name')).toHaveValue('Probe Candidate');
  });

  test('a revoked invite link no longer offers the exam', async ({ page }) => {
    const link = await inviteCandidate(page, 'Revoked Rita', 'rita@example.test');
    await page.goto('/invites');
    await page.getByRole('row', { name: /Revoked Rita/ }).getByRole('link', { name: 'Revoke' }).click();
    await page.getByRole('button', { name: /revoke/i }).click();

    await page.goto(link);
    await expect(page.getByRole('button', { name: 'Start exam' })).toHaveCount(0);
  });
});
