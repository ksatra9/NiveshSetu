import assert from 'node:assert/strict';
import test from 'node:test';
import { classify, trainingSize } from '../src/intents.ts';
import { receipts, rupees, snapshot, UNIT_COUNT } from '../src/finance.ts';
import { emptyAnswers, recordAnswer } from '../src/quiz.ts';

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

test('retry preserves the first answer', () => {
  const first = recordAnswer(emptyAnswers(), 0, 1);
  assert.deepEqual(recordAnswer(first, 0, 0), [{ first: 1, current: 0 }, { first: null, current: null }]);
});
