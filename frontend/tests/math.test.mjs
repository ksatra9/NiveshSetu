import assert from "node:assert/strict";
import test from "node:test";
import { roundUp, metrics, simulate, sip } from "../src/math.ts";
import { profile, baseline } from "../src/demo.ts";
test("integer paise", () =>
  assert.deepEqual(
    [10000, 10125, 10999, 12300, 8000].map(roundUp),
    [0, 875, 1, 700, 0],
  ));
test("profile", () => {
  assert.equal(metrics(profile).surplus, 9000);
  const m = metrics({ ...profile, income: 0, essential: 0 });
  assert.equal(m.coverage, profile.savings/profile.debt);
  assert.equal(m.ratio, null);
  assert.ok(Number.isFinite(m.score));
});
test("cash independent of market shock", () => {
  assert.equal(
    simulate(profile, { ...baseline, drop: 20 }, 100)[2].Cash,
    58000,
  );
  assert.equal(
    simulate(profile, { ...baseline, cost: 20000 }, 100)[2].Virtual,
    100,
  );
  assert.equal(sip(profile, 12000, 3, true)[2].Adaptive, 0);
});
