import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import catalogArt from "../src/components/productMedia.json" with { type: "json" };
import { getProductGalleryMedia } from "../src/productGalleryMedia.mjs";

const byName = name => Object.values(catalogArt).find(row => row.name === name);
const isPhoto = entries => entries.some(entry => !entry.illustrative);

test("gallery covers the audited catalog without inventing imagery", () => {
  const sets = Object.values(catalogArt).map(getProductGalleryMedia);
  assert.deepEqual({
    multi: sets.filter(set => set.length > 1 && isPhoto(set)).length,
    onePhoto: sets.filter(set => set.length === 1 && isPhoto(set)).length,
    illustrated: sets.filter(set => set.length && !isPhoto(set)).length,
    unavailable: sets.filter(set => set.length === 0).length,
  }, { multi: 3, onePhoto: 6, illustrated: 33, unavailable: 12 });
  assert.equal(Object.values(catalogArt).filter(row => row.kind === "retailer").length, 14);
});

test("no cross-model photo, old Pro 2 port photo, or retailer hotlink", () => {
  assert.deepEqual(getProductGalleryMedia({ ...byName("Apple MacBook Air M2"), screen_inches: 15.3 }), []);
  assert.deepEqual(getProductGalleryMedia({ ...byName("Samsung Galaxy A56 5G"), brand: "Other" }), []);
  assert.deepEqual(getProductGalleryMedia(byName("Apple AirPods Pro 2")), []);
  for (const art of Object.values(catalogArt).filter(row => row.kind === "retailer")) {
    const images = getProductGalleryMedia(art);
    if (["Samsung Galaxy A07 4G", "Samsung Galaxy A37 5G", "Xiaomi Redmi Note 15 4G"].includes(art.name)) assert.ok(isPhoto(images), art.name);
    else assert.deepEqual(images, [], art.name);
  }
});

test("distinct high-res photos preserve credits and use light served previews", () => {
  const assets = new Set();
  for (const art of Object.values(catalogArt)) {
    for (const media of getProductGalleryMedia(art)) {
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
        if (path.endsWith(".jpg")) {
          assert.equal(file.subarray(0, 3).toString("hex"), "ffd8ff");
        } else {
          assert.equal(file.toString("ascii", 0, 4), "RIFF");
          assert.equal(file.toString("ascii", 8, 12), "WEBP");
        }
        assert.ok(file.length < (path === media.src ? 48_000 : path.endsWith(".jpg") ? 500_000 : 380_000), path);
      }
    }
  }
  assert.equal(assets.size, 22);
});
