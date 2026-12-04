import assert from "node:assert/strict";
import test from "node:test";
import { purchasePrice, stockStatus, verifiedPrice } from "./catalogOffer.mjs";

const offer = {price_store:"Store", price_url:"https://example.test/offer",
  price_checked_on:"2026-12-04", price_status:"verified", price_egp:4824};

test("price and inventory labels are independent of one another", () => {
  assert.equal(verifiedPrice({...offer, stock_status:"unknown"}), 4824);
  assert.equal(stockStatus(offer), "unknown");
  assert.equal(purchasePrice(offer), null);
  assert.equal(stockStatus({...offer, stock_status:"out_of_stock"}), "out_of_stock");
  assert.equal(verifiedPrice({...offer, stock_status:"out_of_stock"}), 4824);
  assert.equal(purchasePrice({...offer, stock_status:"out_of_stock"}), null);
  assert.equal(purchasePrice({...offer, stock_status:"in_stock"}), 4824);
});

test("no store claim or price is manufactured from missing evidence", () => {
  assert.equal(verifiedPrice({...offer, price_status:"unverified"}), null);
  assert.equal(verifiedPrice({...offer, price_status:null}), null);
  assert.equal(stockStatus({...offer, stock_status:"out_of_stock", price_checked_on:null}), "unknown");
});
