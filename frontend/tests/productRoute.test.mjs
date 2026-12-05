import test from "node:test";
import assert from "node:assert/strict";
import { hrefForProduct, idFromProductRoute } from "../src/productRoute.mjs";

test("product links are stable and cannot route outside the app", () => {
  assert.equal(hrefForProduct(14), "#/products/14");
  assert.equal(idFromProductRoute("#/products/2147483647"), 2147483647);
  for (const value of [undefined, 0, -1, 2147483648, "5?next=https://invalid.test", "3/../../profile"]) {
    assert.equal(hrefForProduct(value), null);
  }
});
