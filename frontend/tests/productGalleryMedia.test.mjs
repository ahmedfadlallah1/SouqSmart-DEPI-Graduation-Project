import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import catalogArt from "../src/components/productMedia.json" with { type: "json" };
import { getApprovedGalleryMedia, getProductGalleryMedia, getProductIllustration } from "../src/productGalleryMedia.mjs";

const byName = name => Object.values(catalogArt).find(row => row.name === name);
const isPhoto = entries => entries.some(entry => !entry.illustrative);

test("gallery covers the audited catalog without inventing imagery", () => {
  const sets = Object.values(catalogArt).map(getApprovedGalleryMedia);
  assert.deepEqual({
    multi: sets.filter(set => set.length > 1 && isPhoto(set)).length,
    onePhoto: sets.filter(set => set.length === 1 && isPhoto(set)).length,
    illustrated: sets.filter(set => set.length && !isPhoto(set)).length,
    unavailable: sets.filter(set => set.length === 0).length,
  }, { multi: 2, onePhoto: 4, illustrated: 33, unavailable: 15 });
  assert.equal(Object.values(catalogArt).filter(row => row.kind === "retailer").length, 14);
});

test("no cross-model photo, old Pro 2 port photo, or retailer hotlink", () => {
  assert.deepEqual(getApprovedGalleryMedia({ ...byName("Apple MacBook Air M2"), screen_inches: 15.3 }), []);
  assert.deepEqual(getApprovedGalleryMedia({ ...byName("Samsung Galaxy A56 5G"), brand: "Other" }), []);
  assert.deepEqual(getApprovedGalleryMedia(byName("Apple AirPods Pro 2")), []);
  for (const art of Object.values(catalogArt).filter(row => row.kind === "retailer")) {
    assert.deepEqual(getApprovedGalleryMedia(art), [], art.name);
  }
});

test("distinct high-res photos preserve credits and use light served previews", () => {
  const assets = new Set();
  for (const art of Object.values(catalogArt)) {
    for (const media of getApprovedGalleryMedia(art)) {
      if (!media.largeSrc) continue;
      assert.ok(media.width >= 1300 && media.height >= 1300);
      assert.ok(media.originalWidth >= media.width && media.originalHeight >= media.height);
      assert.match(media.sourceUrl, /^https:\/\/commons\.wikimedia\.org\/wiki\/File:/);
      assert.match(media.licenseUrl, /^https:\/\/creativecommons\.org\//);
      assert.ok(media.sourceName && media.license && media.changes && media.changesAr);
      assert.ok(media.modelNote && media.modelNoteAr);
      for (const path of [media.src, media.largeSrc]) {
        assert.ok(path.startsWith("/product-gallery/"));
        assert.ok(!assets.has(path));
        assets.add(path);
        const file = readFileSync(new URL("../public" + path, import.meta.url));
        assert.equal(file.toString("ascii", 0, 4), "RIFF");
        assert.equal(file.toString("ascii", 8, 12), "WEBP");
        assert.ok(file.length < (path === media.src ? 48_000 : 380_000), path);
      }
    }
  }
  assert.equal(assets.size, 14);
});

test("all 54 catalog products have a local visible gallery image", () => {
  const rows = Object.values(catalogArt);
  assert.equal(rows.length, 54);
  assert.equal(rows.filter(p => getProductGalleryMedia(p)[0].categoryFallback).length, 15);
  for (const product of rows) {
    for (const entry of getProductGalleryMedia(product)) {
      assert.ok(entry.src.startsWith("/"), product.name);
      assert.ok(readFileSync(new URL("../public" + entry.src, import.meta.url)).length > 100, product.name);
    }
  }
});

test("missing or failed imagery uses labeled local category art without another model's photo", () => {
  for (const [product, type] of [
    [byName("Samsung Galaxy A37 5G"), "phone"],
    [byName("Lenovo IdeaPad Slim 3 15IRU8"), "laptop"],
    [byName("Apple AirPods Pro 2"), "earbuds"],
    [{name: "New over-ear item", category: "headphones"}, "headphones"],
    [{name: "New product"} , "device"],
  ]) {
    assert.ok(product);
    const art = getProductGalleryMedia(product)[0];
    assert.equal(art.src, "/product-illustrations/" + type + ".svg");
    assert.equal(art.illustrative, true);
    assert.ok(art.categoryFallback && art.modelNote && art.modelNoteAr);
    assert.equal(art.sourceUrl, undefined);
  }
  assert.equal(getProductIllustration(byName("Apple iPhone 15")).categoryFallback, true);
  assert.match(getProductGalleryMedia(byName("Apple iPhone 15"))[0].src, /^\/product-gallery\//);
});
