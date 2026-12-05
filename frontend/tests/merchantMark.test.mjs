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

test("retailer aliases use official local assets, never a seller or guessed domain", async () => {
  const { access } = await import("node:fs/promises");
  for (const [names, asset] of [
    [["Jumia (Egypt)", "JUMIA-EG", "جوميا مصر"], "jumia.png"],
    [["Noon.com", "NOON_EGYPT", "نُـون مصر"], "noon.ico"],
    [["B.TECH", "بي تك"], "btech.ico"],
    [["Amazon.eg", "أمازون مصر"], "amazon.ico"],
    [["2B.com.eg", "تو بي"], "2b.ico"],
    [["Dream2000", "دريم ٢٠٠٠"], "dream2000.png"],
    [["Compu Marts", "كمبيومارتس"], "compumarts.png"],
    [["Tradeline Stores", "تريد لاين"], "tradeline.png"],
    [["Raneen Egypt", "رنين"], "raneen.png"],
  ]) {
    for (const name of names) assert.equal(merchantMark(name), asset, name);
    await access(new URL(`../public/merchant-marks/${asset}`, import.meta.url));
  }
  for (const name of ["Jumia seller", "Noon Shop unrelated", "https://noon.com", "noon.somewhere.com"]) {
    assert.equal(merchantMark(name), null);
  }
});
