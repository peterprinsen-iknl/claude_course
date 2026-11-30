import { expect, test } from '@playwright/test';
import { ADMIN, login, loginAsAdmin } from './helpers';

test.describe('login', () => {
  test('protected pages redirect to login and keep the target', async ({ page }) => {
    await page.goto('/questions');
    await expect(page).toHaveURL(/\/login\?next=(%2F|\/)questions/);
    await expect(page.getByRole('heading', { name: 'Log in' })).toBeVisible();
  });

  test('wrong credentials show an error and keep the email', async ({ page }) => {
    await login(page, 'nobody@example.com', 'wrong-password');
    await expect(page.getByRole('alert')).toHaveText('Email or password is incorrect.');
    await expect(page.getByLabel('Email')).toHaveValue('nobody@example.com');
    await expect(page.getByLabel('Password')).toHaveValue('');
  });

  test('administrator logs in, sees all navigation and logs out', async ({ page }) => {
    await loginAsAdmin(page);
    const nav = page.getByRole('navigation', { name: 'Main' });
    for (const name of ['Home', 'Questions', 'Invites', 'Results', 'Examiners']) {
      await expect(nav.getByRole('link', { name })).toBeVisible();
    }
    await page.getByRole('button', { name: 'Log out' }).click();
    await page.goto('/questions');
    await expect(page).toHaveURL(/\/login/);
  });

  test('after login the user lands on the page they asked for', async ({ page }) => {
    await page.goto('/results');
    await page.getByLabel('Email').fill(ADMIN.email);
    await page.getByLabel('Password').fill(ADMIN.password);
    await page.getByRole('button', { name: 'Log in' }).click();
    await expect(page).toHaveURL(/\/results$/);
  });

  test('an invalid exam link is a 404 page', async ({ page }) => {
    const response = await page.goto('/exam/not-a-real-token');
    expect(response?.status()).toBe(404);
    await expect(page).toHaveTitle(/This link is not valid/);
  });
});
