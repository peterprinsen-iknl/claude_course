import { expect, test } from '@playwright/test';
import { addMultipleChoice, loginAsAdmin } from './helpers';

test.describe('question bank', () => {
  test.beforeEach(async ({ page }) => {
    await loginAsAdmin(page);
  });

  test('duplicate options and a missing correct answer are rejected, input is kept', async ({ page }) => {
    await page.goto('/questions/multiple-choice/new');
    await page.getByLabel('Question', { exact: true }).fill('Validation probe?');
    await page.getByLabel('Option 1', { exact: true }).fill('Same');
    await page.getByLabel('Option 2', { exact: true }).fill('Same');
    await page.getByLabel('Option 3', { exact: true }).fill('Other');
    await page.getByRole('button', { name: 'Save question' }).click();

    await expect(page.getByText('Options must be different: option 2 is the same as option 1.')).toBeVisible();
    await expect(page.getByText('Mark exactly one option as correct.')).toBeVisible();
    await expect(page.getByLabel('Question', { exact: true })).toHaveValue('Validation probe?');
    await expect(page.getByLabel('Option 3', { exact: true })).toHaveValue('Other');
  });

  test('add, edit and delete a multiple-choice question', async ({ page }) => {
    await addMultipleChoice(page, 'Lifecycle question?', ['Right', 'Wrong A', 'Wrong B']);
    await page.goto('/questions');
    const row = page.getByRole('row', { name: /Lifecycle question\?/ });
    await expect(row).toContainText('multiple-choice');

    await row.getByRole('link', { name: 'Edit' }).click();
    await page.getByLabel('Question', { exact: true }).fill('Lifecycle question, edited?');
    await page.getByRole('button', { name: /save/i }).click();
    await expect(page.getByRole('row', { name: /Lifecycle question, edited\?/ })).toContainText('2');

    await page.getByRole('row', { name: /Lifecycle question, edited\?/ }).getByRole('link', { name: 'Delete' }).click();
    await page.getByRole('button', { name: 'Delete question' }).click();
    await expect(page.getByText('Question deleted.')).toBeVisible();
    await expect(page.getByRole('row', { name: /Lifecycle question/ })).toHaveCount(0);
  });
});
