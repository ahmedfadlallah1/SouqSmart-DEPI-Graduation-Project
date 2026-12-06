import assert from "node:assert/strict";
import { test } from "node:test";
import { SOUQI_IDLE_MS, souqiScrollStep } from "../src/souqiMotion.mjs";

const step = (distance, ms) => souqiScrollStep({y:1000,time:100}, {y:1000+distance,time:100+ms});

test("fast scrolling hides Souqi symmetrically, including quick reversals and page jumps", () => {
  assert.equal(step(40,16).fast, true);
  assert.equal(step(-40,16).fast, true);
  assert.equal(step(-500,300).fast, true);
  assert.equal(step(90,110).fast, true);
});

test("slow scrolling and fractional noise don't toggle visibility", () => {
  assert.deepEqual(step(6,16), {moved:true, fast:false});
  assert.deepEqual(step(-0.2,16), {moved:false, fast:false});
  assert.equal(step(-12,50).fast, false);
  assert.equal(SOUQI_IDLE_MS, 520);
});
