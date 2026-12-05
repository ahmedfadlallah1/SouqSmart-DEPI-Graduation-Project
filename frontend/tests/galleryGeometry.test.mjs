import test from "node:test";
import assert from "node:assert/strict";
import { boundView, containSize, gestureCenter, gestureDistance, zoomAt } from "../src/components/galleryGeometry.mjs";

test("contain geometry retains native aspect ratio", () => {
  assert.deepEqual(containSize(390, 800, 1200, 800), {width: 390, height: 260});
  assert.deepEqual(containSize(800, 400, 400, 800), {width: 200, height: 400});
});

test("pinch clamps movement to natural image bounds and zoom out resets", () => {
  const frame = {width: 390, height: 800};
  const image = {width: 1200, height: 800};
  assert.deepEqual(boundView({scale: 2, x: -300, y: 200}, frame, image), {scale: 2, x: -195, y: 0});
  assert.deepEqual(boundView({scale: 1, x: -50, y: 30}, frame, image), {scale: 1, x: 0, y: 0});
});

test("pinch preserves the region at the fingers and tracks their center", () => {
  assert.equal(gestureDistance({x: 10, y: 20}, {x: 13, y: 24}), 5);
  assert.deepEqual(gestureCenter({x: 10, y: 20}, {x: 14, y: 24}), {x: 12, y: 22});
  assert.deepEqual(zoomAt({scale: 1, x: 0, y: 0}, 2, {x: 30, y: -15}, {x: 5, y: 0}), {scale: 2, x: -25, y: 15});
});
