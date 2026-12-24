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
