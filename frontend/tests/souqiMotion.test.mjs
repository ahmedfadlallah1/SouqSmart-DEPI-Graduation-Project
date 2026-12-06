import assert from "node:assert/strict";
import { test } from "node:test";
import { easeSouqiPosition, souqiScrollTarget } from "../src/souqiMotion.mjs";

test("fast scroll is bounded and slow scroll gives a smaller lift without a dead zone", () => {
  assert.equal(souqiScrollTarget(1000, 16, false, false), -28);
  assert.equal(souqiScrollTarget(1000, 16, true, false), -14);
  assert.ok(souqiScrollTarget(2, 16, false, false) < 0);
  assert.equal(souqiScrollTarget(-2000, 16, false, false), 0);
  assert.equal(souqiScrollTarget(50, 16, false, true), 0);
});

test("reversals and dropped frames don't jump to their new target", () => {
  const first = easeSouqiPosition(0, -28, 16);
  assert.ok(first < 0 && first > -6);
  const reversed = easeSouqiPosition(first, 0, 16);
  assert.ok(reversed > first && reversed < 0);
  assert.ok(easeSouqiPosition(-28, 0, 400) < -18);
  let y = -28;
  for (let i = 0; i < 90; i++) y = easeSouqiPosition(y, 0, 16);
  assert.equal(y, 0);
});
