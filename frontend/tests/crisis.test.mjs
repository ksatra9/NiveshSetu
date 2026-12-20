import { test } from "node:test";
import assert from "node:assert/strict";
import { profile } from "../src/demo.ts";
import { cashImpact, marketImpact } from "../src/crisis/calculations.ts";
import { covid, defaults } from "../src/crisis/data.ts";

test("verified percentage applied to virtual amount", () => {
  assert.deepEqual(
    marketImpact({ amount: defaults.investment, decline: covid.decline }),
    { amount: 100000, decline: 38.4, loss: 38400, after: 61600 },
  );
  assert.equal(marketImpact({ amount: 125, decline: 12.5 }).after, 109.37);
  assert.equal(marketImpact({ amount: 0, decline: 25 }).after, 0);
  assert.equal(marketImpact({ amount: 200, decline: 0 }).after, 200);
  assert.equal(marketImpact({ amount: 200, decline: 100 }).after, 0);
});
test("invalid inputs do not create figures", () => {
  for (const amount of [NaN, Infinity, -1, 1.01, 100000000]) {
    assert.equal(marketImpact({ amount, decline: 10 }), null);
    assert.equal(cashImpact(profile, { kind: "medical", cost: amount }), null);
  }
  for (const decline of [NaN, -1, 101, 12.345])
    assert.equal(marketImpact({ amount: 100, decline }), null);
});
test("job loss draws on cash, then records unmet expenses separately", () => {
  const job = { kind: "job", months: 3 };
  const cash = cashImpact(profile, job);
  assert.equal(cash.flow, -108000);
  assert.equal(cash.remaining, 0);
  assert.equal(cash.unmet, 68000);
  marketImpact({ amount: 100000, decline: 100 });
  assert.deepEqual(cashImpact(profile, job), cash);
});
test("one-off bills include normal cash flow and preserve existing deficits", () => {
  const bill = cashImpact(profile, { kind: "medical", cost: 20000 });
  assert.equal(bill.remaining, 29000);
  assert.equal(bill.shortfall, 11000);
  assert.equal(bill.eventImpact, 20000);
  const deficit = cashImpact(
    { ...profile, income: 0, savings: 0 },
    { kind: "unexpected", cost: 100 },
  );
  assert.equal(deficit.unmet, 36100);
  assert.equal(deficit.eventImpact, 100);
});
