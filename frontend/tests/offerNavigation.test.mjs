import assert from "node:assert/strict";
import { test } from "node:test";
import { safeOfferHref, hasObservedOfferTimeout, modelSearchHref } from "../src/offerNavigation.mjs";

test("checkout destinations remain HTTPS and use no embedded credentials", () => {
  assert.equal(safeOfferHref("https://merchant.example/product?affiliate=unchanged"), true);
  for (const href of ["http://merchant.example/a", "javascript:void(0)", "https://name@merchant.example/a", "https://merchant.example:7777/a", "https://m.example/a b"]) {
    assert.equal(safeOfferHref(href), false, href);
  }
});

test("a verified timeout is scoped to one exact listing, not the entire retailer", () => {
  const href = "https://safqa.net/en/apple-macbook-air-13-6-m2-256gb-2022-mlxw3ua-a-space-gray/";
  assert.equal(hasObservedOfferTimeout(href), true);
  assert.equal(hasObservedOfferTimeout("https://safqa.net/en/other-model/"), false);
  assert.equal(hasObservedOfferTimeout("https://merchant.example/product"), false);
});

test("the fallback searches the model and its variant without sending user text or tracking", () => {
  const href = new URL(modelSearchHref("Apple MacBook Air M2", "MLXW3 · 8 GB / 256 GB"));
  assert.equal(href.origin, "https://www.google.com");
  assert.equal(href.searchParams.get("q"), "Apple MacBook Air M2 MLXW3 · 8 GB / 256 GB Egypt");
  assert.equal(modelSearchHref(undefined, undefined), null);
});
