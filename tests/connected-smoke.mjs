import assert from 'node:assert/strict';
import { spawn } from 'node:child_process';
import { setTimeout as delay } from 'node:timers/promises';
import { chromium } from '@playwright/test';

const backend = spawn('python', ['-m', 'uvicorn', 'backend.app:app', '--host', '127.0.0.1', '--port', '8188'], { stdio: 'ignore' });
const frontend = spawn(process.execPath, ['node_modules/vite/bin/vite.js', '--host', '127.0.0.1', '--port', '4188', '--strictPort'], {
  stdio: 'ignore', env: { ...process.env, VITE_INTELLIGENCE_API_URL: '/api', INTELLIGENCE_BACKEND_URL: 'http://127.0.0.1:8188' },
});
let browser;
async function waitFor(url) {
  for (let i = 0; i < 80; i++) {
    try { if ((await fetch(url)).ok) return; } catch { /* Wait for startup. */ }
    await delay(250);
  }
  throw new Error(`Server did not start: ${url}`);
}
try {
  await waitFor('http://127.0.0.1:8188/api/market/overview');
  await waitFor('http://127.0.0.1:4188');
  browser = await chromium.launch({ channel: process.env.REHEARSAL_BROWSER || 'chrome' });
  const page = await browser.newPage();
  await page.goto('http://127.0.0.1:4188');
  const schemes = page.waitForResponse((r) => r.url().includes('/api/mutual-funds/schemes'));
  await page.getByRole('button', { name: 'Explore financial intelligence' }).click();
  assert.equal((await schemes).status(), 200);
  await page.getByRole('button', { name: 'Crisis simulator' }).click();
  const simulation = page.waitForResponse((r) => r.url().includes('/api/crises/simulate'));
  await page.getByRole('button', { name: 'Calculate comparison' }).click();
  assert.equal((await simulation).status(), 200);
  await page.getByRole('button', { name: 'Digital twin' }).click();
  const impact = page.waitForResponse((r) => r.url().includes('/api/financial-impact/analyse'));
  await page.getByRole('button', { name: 'Analyse impact' }).click();
  assert.equal((await impact).status(), 200);
  await page.getByRole('button', { name: 'Virtual portfolio' }).click();
  await page.getByRole('button', { name: 'Load sample transactions' }).click();
  await page.getByRole('button', { name: 'Invest available round-ups virtually' }).click();
  assert.match(await page.getByText(/virtual units ·/).textContent(), /1 purchases/);
  await page.getByRole('button', { name: 'Use portfolio value in digital twin' }).click();
  await page.getByRole('button', { name: 'Analytics' }).click();
  assert.equal(await page.getByRole('heading', { name: 'Spending by category' }).count(), 1);
  await page.getByRole('button', { name: 'SIP planner' }).click();
  assert.equal(await page.getByRole('heading', { name: 'Income-aware SIP forecast' }).count(), 1);
  await page.getByRole('button', { name: 'Ask your money' }).click();
  await page.getByLabel('Your question').fill('What happened in COVID 2020?');
  const answer = page.waitForResponse((r) => r.url().includes('/api/ai/ask-your-money'));
  await page.getByRole('button', { name: 'Explain', exact: true }).click();
  assert.equal((await answer).status(), 200);
  console.log('Connected smoke passed: schemes, crisis, digital twin, round-ups, analytics, SIP and explanation.');
} finally {
  await browser?.close();
  frontend.kill(); backend.kill();
}
