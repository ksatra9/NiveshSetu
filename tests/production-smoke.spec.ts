import { expect, test } from '@playwright/test';

test('guest opens a populated workspace and global controls work', async ({ page }) => {
  await page.goto('/');
  await expect(page.getByRole('button', { name: 'Enter demo' })).toBeVisible();
  await page.getByRole('button', { name: 'Enter demo' }).click();

  await expect(page).toHaveURL(/\/financial-readiness$/);
  await expect(page.getByRole('heading', { name: 'My Money Overview' })).toBeVisible();
  await expect(page.getByText('Synthetic demo · Virtual only').first()).toBeVisible();
  await expect(page.getByText('Readiness score').first()).toBeVisible();

  await page.getByRole('combobox', { name: 'Language' }).selectOption('hi');
  await expect(page.getByRole('heading', { name: 'मेरे पैसे का सार' })).toBeVisible();

  await page.getByRole('button', { name: 'Switch to dark mode' }).click();
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark');

  await page.getByRole('link', { name: 'Try a Scenario' }).click();
  await expect(page).toHaveURL(/\/digital-twin$/);
  await expect(page.getByRole('heading', { name: 'एक परिदृश्य आज़माएँ' })).toBeVisible();
  await page.reload();
  await expect(page).toHaveURL(/\/digital-twin$/);
  await expect(page.getByText('Synthetic demo · Virtual only').first()).toBeVisible();
});

test('signup validates password confirmation and supports verification resend', async ({ page }) => {
  let resendRequests = 0;
  await page.route('**/api/health/ready', route => route.fulfill({
    status: 200,
    contentType: 'application/json',
    body: JSON.stringify({ ready: true, demo: false, auth_configured: true }),
  }));
  await page.route('**/api/auth/signup', route => route.fulfill({
    status: 200,
    contentType: 'application/json',
    body: JSON.stringify({ user_id: 'test-user', email: 'learner@example.com', access_token: null, session: false, mode: 'live' }),
  }));
  await page.route('**/api/auth/resend-confirmation', route => {
    resendRequests += 1;
    return route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ status: 'verification_email_requested', mode: 'live' }) });
  });

  await page.goto('/');
  await page.getByRole('button', { name: 'Create account' }).click();
  await page.getByLabel('Full name').fill('Demo Learner');
  await page.getByLabel('Email').fill('learner@example.com');
  await page.getByLabel('Password').fill('password-123');
  await page.getByLabel('Confirm password').fill('different-password');
  await page.getByRole('button', { name: 'Create account' }).click();
  await expect(page.getByRole('alert')).toHaveText('Passwords do not match.');
  expect(resendRequests).toBe(0);

  await page.getByLabel('Confirm password').fill('password-123');
  await page.getByRole('button', { name: 'Create account' }).click();
  await expect(page.getByText('Check your email for a verification link before signing in. If it expired, request another link.')).toBeVisible();
  await page.getByRole('button', { name: 'Resend verification email' }).click();
  await expect(page.getByRole('status')).toContainText('a new email has been requested');
  expect(resendRequests).toBe(1);
});
