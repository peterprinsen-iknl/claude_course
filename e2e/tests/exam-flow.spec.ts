import { expect, test } from '@playwright/test';
import { addMultipleChoice, clearQuestionBank, inviteCandidate, loginAsAdmin } from './helpers';

test('invite, take the exam, review, release and see the result', async ({ browser, page }) => {
  // Examiner prepares one question and invites a candidate.
  await loginAsAdmin(page);
  await clearQuestionBank(page);
  await addMultipleChoice(page, 'Flow question: which is correct?', ['Correct one', 'Wrong one', 'Other wrong']);
  const link = await inviteCandidate(page, 'Flow Candidate', 'flow@example.test');

  // The candidate has no account: separate browser context.
  const candidateContext = await browser.newContext();
  const candidate = await candidateContext.newPage();
  await candidate.goto(link);
  await expect(candidate.getByRole('heading', { name: 'Welcome, Flow Candidate' })).toBeVisible();
  await candidate.getByRole('button', { name: 'Start exam' }).click();

  await expect(candidate.getByRole('heading', { name: 'Flow question: which is correct?' })).toBeVisible();
  await candidate.getByLabel('Correct one').check();
  await expect(candidate.locator('#save-status')).toHaveText('Saved');
  await expect(candidate.locator('#progress')).toHaveText('1 of 1 answered');

  await candidate.getByRole('button', { name: 'Review and submit' }).click();
  await expect(candidate.getByText('You answered all 1 questions.')).toBeVisible();
  await candidate.getByRole('button', { name: 'Submit exam' }).click();
  await expect(candidate.getByRole('heading', { name: 'Exam submitted' })).toBeVisible();

  // A submitted exam cannot be reopened and does not reveal the result yet.
  await candidate.goto(link);
  await expect(candidate.getByRole('heading', { name: 'Exam submitted' })).toBeVisible();

  // Examiner reviews: full marks, then releases.
  await page.goto('/results');
  const row = page.getByRole('row', { name: /Flow Candidate/ });
  await expect(row).toContainText('submitted');
  await expect(row).toContainText('1 of 1');
  await expect(row).toContainText('Passed');
  await row.getByRole('link', { name: 'Review' }).click();
  await expect(page.locator('section.question-result.full-marks')).toHaveCount(1);
  await page.getByRole('button', { name: 'Release result' }).click();
  await expect(page.getByRole('button', { name: 'Withdraw release' })).toBeVisible();

  // Candidate now sees the result.
  await candidate.goto(link);
  await expect(candidate.getByRole('heading', { name: 'Your result' })).toBeVisible();
  await expect(candidate.getByText('Passed', { exact: true })).toBeVisible();
  await candidateContext.close();
});

test('a wrong answer is highlighted red and can be overridden with a note', async ({ browser, page }) => {
  await loginAsAdmin(page);
  await clearQuestionBank(page);
  await addMultipleChoice(page, 'Override question?', ['Right', 'Wrong X', 'Wrong Y']);
  const link = await inviteCandidate(page, 'Override Olaf', 'olaf@example.test');

  const context = await browser.newContext();
  const candidate = await context.newPage();
  await candidate.goto(link);
  await candidate.getByRole('button', { name: 'Start exam' }).click();
  await candidate.getByLabel('Wrong X').check();
  await expect(candidate.locator('#save-status')).toHaveText('Saved');
  await candidate.getByRole('button', { name: 'Review and submit' }).click();
  await candidate.getByRole('button', { name: 'Submit exam' }).click();
  await expect(candidate.getByRole('heading', { name: 'Exam submitted' })).toBeVisible();
  await context.close();

  await page.goto('/results');
  await page.getByRole('row', { name: /Override Olaf/ }).getByRole('link', { name: 'Review' }).click();
  const incorrect = page.locator('section.question-result.incorrect');
  await expect(incorrect).toHaveCount(1);

  // The note is required.
  await incorrect.getByLabel(/Override score/).fill('1');
  await incorrect.getByRole('button', { name: 'Save override' }).click();
  await expect(page.getByRole('alert').first()).toBeVisible();

  const section = page.locator('section.question-result');
  await section.getByLabel(/Override score/).fill('1');
  await section.getByLabel(/Note/).fill('Accepted on appeal');
  await section.getByRole('button', { name: 'Save override' }).click();
  await expect(page.locator('section.question-result.full-marks')).toHaveCount(1);
  await expect(page.getByRole('cell', { name: /overridden by .*Accepted on appeal/ })).toBeVisible();
});
