import test from "node:test";
import assert from "node:assert/strict";
import { finish, empty } from "../src/journey/progress.ts";
import { lessons, options, topics } from "../src/journey/content.ts";
import { prompts, respond } from "../src/companion.ts";
import { profile, baseline } from "../src/demo.ts";
import { simulate } from "../src/math.ts";
import { marketImpact } from "../src/crisis/calculations.ts";

test("lesson completion wraps around and never counts an item twice", () => {
  let state = { ...empty, current: lessons.length - 1 };
  for (let i = 0; i < lessons.length + 1; i++) state = finish(state);
  assert.equal(new Set(state.done).size, lessons.length);
  assert.equal(state.done.length, lessons.length);
  assert.deepEqual(empty.done, []);
});

test("each product covers the same questions", () => {
  for (const option of options)
    assert.equal(option.facts.length, topics.length);
});

test("all suggested questions have prepared answers", () => {
  for (const prompt of prompts)
    assert.equal(respond(profile, prompt).unsupported, false);
  assert.equal(respond(profile, "Buy something for me").unsupported, true);
});

test("a one lakh market example leaves the cash path unchanged", () => {
  const example = marketImpact({ amount: 100000, decline: 20 });
  assert.equal(example.after, 80000);
  assert.equal(example.loss, 20000);
  const withDrop = simulate(profile, { ...baseline, drop: 20 }, 100000);
  const normal = simulate(profile, baseline, 100000);
  assert.deepEqual(
    withDrop.map((r) => r.Cash),
    normal.map((r) => r.Cash),
  );
  assert.equal(withDrop.at(-1).Virtual, example.after);
});
