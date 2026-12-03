import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

function readWebp(name) {
  const data = readFileSync(new URL("../public/home-media/" + name, import.meta.url));
  assert.equal(data.toString("ascii",0,4),"RIFF");
  assert.equal(data.toString("ascii",8,12),"WEBP");
  return data;
}

test("the home hero has a separate lightweight mobile WebP", () => {
  const desktop = readWebp("hero-desktop.webp");
  const mobile = readWebp("hero-mobile.webp");
  assert.notDeepEqual(mobile,desktop);
  assert.ok(desktop.length < 120_000, "desktop asset budget");
  assert.ok(mobile.length < 45_000 && mobile.length < desktop.length, "mobile asset budget");
});

test("light and dark have independently optimized artwork at both breakpoints", () => {
  for (const [suffix, bytes] of [["desktop", 120_000], ["mobile", 45_000]]) {
    const dark = readWebp("hero-" + suffix + ".webp");
    const light = readWebp("hero-light-" + suffix + ".webp");
    assert.notDeepEqual(light, dark, suffix + " artwork must differ");
    assert.ok(light.length < bytes, suffix + " light asset budget");
  }
});