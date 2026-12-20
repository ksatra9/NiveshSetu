import assert from 'node:assert/strict';
import test from 'node:test';
import { simulateCrisis, personalImpact, planContributions, seriesMetrics } from '../src/intelligence.ts';

test('historical simulation separates sale and comparison dates', () => {
  const result = simulateCrisis('covid2020', 100000, '2020-12-31', 5000, '2020-03-31');
  assert.ok(Math.abs(result.sell - 100000 * 9426.31 / 12183.07) < 1e-8);
  assert.equal(result.paid, 155000);
  assert.equal(result.recovery, '2020-11-30');
  assert.throws(() => simulateCrisis('covid2020', 1, '2020-03-31', 0, '2020-12-31'));
});

test('impact and contribution planning handle shortfalls and zero expenses', () => {
  const result = personalImpact(40000, 25000, 50000, 100000, 20, 3, 10000);
  assert.equal(result.equityAfter, 80000);
  assert.equal(result.uncovered, 35000);
  assert.equal(personalImpact(0, 0, 0, 0, 0, 0, 0).bufferMonths, null);
  assert.deepEqual(planContributions(120000, 20000, 10, 6000), { needed: 10000, affordable: 6000, gap: 4000, projected: 80000 });
  assert.throws(() => planContributions(1, 0, 0, 0));
});

test('drawdown uses the running peak', () => {
  assert.equal(seriesMetrics([['a', 100], ['b', 80], ['c', 120], ['d', 90]]).maxDrawdown, 25);
});
