import assert from "node:assert/strict";
import test from "node:test";
import { catalogSearchTerms, matchesCatalogSearch } from "../src/catalogSearch.mjs";

const match = (q, name) => matchesCatalogSearch({ name }, catalogSearchTerms(q));

test("Arabic transliterations and both Arabic digit sets match a catalog model", () => {
  for (const q of ["ريدمي نوت 14", "شَيَاوْمِي ريدمي نوت ١٤", "ريدمي نوت ۱۴", "Redmi Note 14"]) {
    assert.equal(match(q, "Xiaomi Redmi Note 14"), true, q);
    assert.equal(match(q, "Xiaomi Redmi Note 14 Pro"), true, q);
    assert.equal(match(q, "Xiaomi Redmi Note 15"), false, q);
  }
});

test("model and variant terms stay distinct across brands and suffixes", () => {
  assert.equal(match("موبايل آيفون ١٣ بروماكس", "Apple iPhone 13 Pro Max"), true);
  assert.equal(match("موبايل آيفون ١٣ بروماكس", "Apple iPhone 13 Pro"), false);
  assert.equal(match("سامسونج جالكسي إيه ٥٧", "Samsung Galaxy A57"), true);
  assert.equal(match("سماعة أنكر ساوند كور ار٥٠i", "Anker Soundcore R50i"), true);
  assert.equal(match("جي بي إل تيون ٧٧٠NC", "JBL Tune 770NC"), true);
  assert.equal(match("ريدمي نوت ١٤ فايف جي", "Redmi Note 14 Pro 4G"), false);
  assert.equal(match("ريدمي نوت ١٤", "Redmi Note 140"), false);
  assert.equal(match("موديل مش موجود", "Apple iPhone 16"), false);
});

test("explicit variant and storage are searchable without changing catalog records", () => {
  const product = { name: "Xiaomi Redmi Note 14", spec_variant: "Redmi Note 14 • 4G • 8 GB / 256 GB" };
  assert.equal(matchesCatalogSearch(product, catalogSearchTerms("ريدمي نوت ١٤ ٤ جي ٢٥٦")), true);
  assert.equal(matchesCatalogSearch(product, catalogSearchTerms("ريدمي نوت ١٤ ٥ جي ٢٥٦")), false);
});
