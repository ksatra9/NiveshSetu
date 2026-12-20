import assert from 'node:assert/strict';
import test from 'node:test';
import { classify, trainingSize } from '../src/intents.ts';
import { receipts, rupees, snapshot, UNIT_COUNT } from '../src/finance.ts';
import { emptyAnswers, recordAnswer } from '../src/quiz.ts';
import { assessReadiness, emptyReadiness } from '../src/readiness.ts';

test('held-out requirements route to all five intents', () => {
  const questions = {
    'Mera paisa doob gaya toh?': 'loss',
    'क्या मुझे एफडी जैसा तय ब्याज मिलेगा?': 'fixed_return',
    'What does another ₹100 next month actually buy?': 'recurring',
    'Which fund should I buy?': 'advice_request',
    'Tell me more': 'unclear',
    'Can मेरी value go lower?': 'loss',
    'Do I earn a set rate like a term deposit?': 'fixed_return',
    'How are you?': 'unclear',
    '': 'unclear',
  };
  assert.equal(trainingSize, 96);
  for (const [question, expected] of Object.entries(questions)) assert.equal(classify(question), expected, question);
});

test('all scenarios start at ₹100 and use one integer price at every frame', () => {
  for (const [scenario, final] of Object.entries({ fall: 9000, rise: 11000, uneven: 9600 })) {
    assert.equal(snapshot(scenario, 0).total, 10000);
    for (let position = 0; position < 3; position += 0.01) {
      const value = snapshot(scenario, position);
      assert.ok(Number.isInteger(value.unitPrice));
      assert.equal(value.total, value.unitPrice * UNIT_COUNT);
    }
    assert.equal(snapshot(scenario, 3).total, final);
  }
  assert.equal(rupees(980), '₹9.80');
  assert.equal(rupees(9000), '₹90');
});

test('the second receipt values all 22.5 units at the new price', () => {
  assert.deepEqual(receipts.map(({ bought, holding, paidToDate, value }) => [bought, holding, paidToDate, value]), [
    [10, 10, 10000, 10000], [12.5, 22.5, 20000, 18000],
  ]);
});

test('positions clamp to the timeline and invalid inputs are rejected', () => {
  assert.deepEqual(snapshot('fall', -1), snapshot('fall', 0));
  assert.deepEqual(snapshot('fall', 99), snapshot('fall', 3));
  assert.equal(snapshot('fall', 3).percent, -10);
  assert.equal(snapshot('rise', 3).percent, 10);
  assert.equal(snapshot('uneven', 3).percent, -4);
  for (const position of [NaN, Infinity, -Infinity]) {
    assert.throws(() => snapshot('fall', position), RangeError);
  }
  assert.throws(() => snapshot('missing', 0), RangeError);
});

test('retry preserves the first answer', () => {
  const first = recordAnswer(emptyAnswers(), 0, 1);
  assert.deepEqual(recordAnswer(first, 0, 0), [{ first: 1, current: 0 }, { first: null, current: null }]);
});

test('readiness calculates cash flow, allocated savings and goal gap', () => {
  const result = assessReadiness({ income: 40000, essentials: 22000, debtPayment: 4000,
    liquidSavings: 80000, goalAmount: 120000, goalSavings: 20000, goalMonths: 36, riskAnswer: 'can-fall' });
  assert.equal(result.surplus, 14000);
  assert.equal(result.bufferMonths, 60000 / 26000);
  assert.equal(result.debtRatio, 0.1);
  assert.equal(result.requiredMonthly, 100000 / 36);
  assert.equal(result.goalGap, 0);
  assert.equal(result.score, 73);
  assert.equal(result.score, result.components.reduce((sum, part) => sum + part.points, 0));
});

test('readiness handles zero income and rejects incomplete or inconsistent inputs', () => {
  const result = assessReadiness({ ...emptyReadiness, goalAmount: 12000 });
  assert.equal(result.bufferMonths, null);
  assert.equal(result.debtRatio, null);
  assert.equal(result.goalGap, 1000);
  assert.throws(() => assessReadiness(emptyReadiness), RangeError);
  for (const change of [{ income: NaN }, { essentials: -1 }, { goalMonths: 0 }, { goalMonths: 1.5 }, { goalSavings: 1 }]) {
    assert.throws(() => assessReadiness({ ...emptyReadiness, goalAmount: 100, ...change }), RangeError);
  }
});
