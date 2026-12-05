import test from "node:test";
import assert from "node:assert/strict";
import { boundView, containSize, gestureCenter, gestureDistance, hoverLens, zoomAt } from "../src/components/galleryGeometry.mjs";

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

test("portrait images zoom both over the photo and in its surrounding gallery area", () => {
  const frame = {width: 560, height: 420};
  const a56 = {width: 1350, height: 2400};
  const left = hoverLens(frame, a56, {x: 64, y: 150});
  const center = hoverLens(frame, a56, {x: 280, y: 210});
  const right = hoverLens(frame, a56, {x: 520, y: 200});
  assert.equal(left.bgX, 0);
  assert.ok(center.bgX > left.bgX && center.bgX < right.bgX);
  assert.equal(right.bgX, right.imageWidth - right.size);
  assert.ok(right.x + right.size <= frame.width);
});

test("a single small image still magnifies without pretending to gain resolution", () => {
  const small = hoverLens({width: 560, height: 420}, {width: 360, height: 270}, {x: 280, y: 210});
  assert.equal(small.imageWidth, 840);
  assert.equal(small.imageHeight, 630);
  assert.equal(hoverLens({width: 560, height: 420}, {width: 0, height: 0}, {x: 280, y: 210}), null);
});
