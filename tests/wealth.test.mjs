import assert from 'node:assert/strict';
import test from 'node:test';
import { roundUp, shadowSummary, forecast, twinTimelines, spendingAnalytics, parseWealthCsv } from '../src/wealth.ts';

test('roundups use paise and virtual holdings retain purchase prices', () => {
  assert.equal(roundUp(850.50, 50), 49.50);
  assert.equal(roundUp(850, 50), 0);
  const rows = parseWealthCsv('date,type,amount,category\n2025-01-01,expense,850.50,Food');
  const result = shadowSummary(rows, 50, [{ date: '2025-01-02', amount: 49.5, price: 10, units: 4.95 }], 12);
  assert.equal(result.available, 0);
  assert.ok(Math.abs(result.value - 59.4) < 1e-8);
  assert.throws(() => parseWealthCsv('date,type,amount,category\n2025-02-31,expense,10,Food'));
});

test('adaptive forecast pauses for emergencies and preserves buffer', () => {
  const adaptive = forecast([40000, 28000], 25000, 50000, 5000, 1, 15000, true);
  const fixed = forecast([40000, 28000], 25000, 50000, 5000, 1, 15000, false);
  assert.equal(adaptive[0].contribution, 0);
  assert.equal(adaptive[0].paused, true);
  assert.equal(fixed[0].contribution, 5000);
  assert.ok(adaptive[1].balance >= 25000);
});

test('twin separates equity shocks from cash and analytics groups transactions', () => {
  const twin = twinTimelines({ income: 40000, expenses: 25000, savings: 50000, equity: 100000 }, 3, 50, 20, 10000);
  assert.equal(twin.shock.equity, 80000);
  assert.equal(twin.shock.points.at(-1).cash, 25000);
  const rows = parseWealthCsv('date,type,amount,category\n2025-01-01,income,40000,Salary\n2025-01-02,expense,100,Food\n2025-01-03,expense,100,Food\n2025-01-04,expense,1000,Bills');
  const report = spendingAnalytics(rows);
  assert.equal(report.months[0].savings, 38800);
  assert.equal(report.unusual.length, 1);
});
