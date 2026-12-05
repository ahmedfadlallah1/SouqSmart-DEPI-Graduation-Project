import assert from "node:assert/strict";
import test from "node:test";
import { merchantMark } from "../src/components/merchantMark.mjs";

test("Aman Stores gets the curated logo, independent of casing and spacing", () => {
  assert.equal(merchantMark("  AMAN   Stores "), "aman.png");
  assert.equal(merchantMark("أمان ستورز"), "aman.png");
});

test("unknown and similar store names use the neutral icon", () => {
  for (const name of ["Aman Storefront", "Not Aman Stores", "Other", undefined, "https://example.com/aman.png"]) {
    assert.equal(merchantMark(name), null);
  }
});
