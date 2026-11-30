import { expect, Page } from '@playwright/test';

export const ADMIN = { email: 'admin@e2e.test', password: 'e2e-password-123' };

export async function login(page: Page, email = ADMIN.email, password = ADMIN.password) {
  await page.goto('/login');
  await page.getByLabel('Email').fill(email);
  await page.getByLabel('Password').fill(password);
  await page.getByRole('button', { name: 'Log in' }).click();
}

export async function loginAsAdmin(page: Page) {
  await login(page);
  await expect(page.getByRole('heading', { name: 'TCRR referee exam' })).toBeVisible();
}

/** Deletes every question, so an exam only contains what the test adds (the app and its database are shared). */
export async function clearQuestionBank(page: Page) {
  await page.goto('/questions');
  const deleteLinks = page.getByRole('link', { name: 'Delete' });
  while ((await deleteLinks.count()) > 0) {
    await deleteLinks.first().click();
    await page.getByRole('button', { name: 'Delete question' }).click();
    await expect(page.getByText('Question deleted.')).toBeVisible();
    await page.goto('/questions');
  }
}

/** Adds a multiple-choice question; option 1 is the correct one. */
export async function addMultipleChoice(page: Page, text: string, options: [string, string, string]) {
  await page.goto('/questions/multiple-choice/new');
  await page.getByLabel('Question', { exact: true }).fill(text);
  for (let i = 0; i < 3; i++) {
    await page.getByLabel(`Option ${i + 1}`, { exact: true }).fill(options[i]);
  }
  await page.getByLabel('Option 1 is correct').check();
  await page.getByRole('button', { name: 'Save question' }).click();
  await expect(page.getByText('Question saved.')).toBeVisible();
}

/** Invites a candidate and returns the personal exam link shown in the invites list. */
export async function inviteCandidate(page: Page, name: string, email: string): Promise<string> {
  await page.goto('/invites/new');
  await page.getByLabel('Name').fill(name);
  await page.getByLabel('Email').fill(email);
  await page.getByRole('button', { name: 'Send invite' }).click();
  await expect(page.getByText(`Invite sent to ${email}`)).toBeVisible();
  return await page.getByLabel(`Personal link of ${name}`).inputValue();
}
