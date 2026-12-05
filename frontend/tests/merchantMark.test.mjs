import assert from "node:assert/strict";
import test from "node:test";
import { execFileSync } from "node:child_process";
import { fileURLToPath } from "node:url";
import { merchantBrand, merchantMark } from "../src/components/merchantMark.mjs";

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

test("catalog and live offer names resolve the three reported stores", () => {
  for (const [names, domain, asset] of [
    [["CairoVolt", "كايرو فولت"], "cairovolt.com", "cairovolt.webp"],
    [["Games2Egypt", "Games 2 Egypt"], "games2egypt.com", "games2egypt.webp"],
    [["Games World Egypt", "GamesWorld Egypt"], "gamesworldegypt.com", "gamesworld.webp"],
  ]) {
    for (const name of names) {
      assert.equal(merchantMark(name, "https://pricelens.store/api/v1/affiliate/go/example"), asset, name);
    }
    assert.equal(merchantMark(null, `https://www.${domain}/product`), asset);
    assert.equal(merchantMark(null, `https://${domain}.example.org/product`), null);
    assert.equal(merchantMark(null, `https://${domain}@example.org/product`), null);
  }
  assert.equal(merchantMark("Jumia Egypt · Dream 2000", "https://www.jumia.com.eg/product"), "jumia.png");
  assert.equal(merchantMark("Jumia Egypt", "https://www.noon.com/egypt-en/product"), null);
});

test("each registry entry has a real local mark or a documented wordmark", async () => {
  const { readFile } = await import("node:fs/promises");
  const registry = JSON.parse(await readFile(new URL("../src/components/merchantRegistry.json", import.meta.url)));
  for (const entry of registry) {
    assert.ok(entry.asset || entry.wordmark);
    assert.match(entry.source, /^https:\/\//);
    for (const alias of entry.aliases) {
      assert.equal(merchantBrand(alias)?.source, entry.source, alias);
    }
    for (const host of entry.hosts) {
      assert.equal(merchantBrand(null, `https://${host}/product`)?.source, entry.source, host);
    }
    if (entry.asset) {
      assert.match(entry.asset, /^[\w-]+\.(webp|png|ico)$/);
      const asset = await readFile(new URL(`../public/merchant-marks/${entry.asset}`, import.meta.url));
      assert.ok(asset.length > 128, entry.asset);
      if (entry.asset.endsWith(".webp")) assert.equal(asset.toString("ascii", 8, 12), "WEBP", entry.asset);
    }
  }
});

test("new catalog merchants must resolve to a mark or a documented exception", () => {
  const out = execFileSync("python3", ["-c", "import csv,json,sys; print(json.dumps([(r['price_store'],r['price_url']) for r in csv.DictReader(open(sys.argv[1],encoding='utf-8-sig'))]))", fileURLToPath(new URL("../../backend/data/catalog.csv", import.meta.url))], {encoding:"utf8"});
  // Brand is not independently available from the exact retailer; never use the logo of a similarly named shop.
  const knownMissing = new Set(["Safqa"]);
  const missing = [...new Set(JSON.parse(out).filter(([name, href]) => name && !merchantBrand(name, href)).map(([name]) => name))];
  assert.deepEqual(missing.filter(name => !knownMissing.has(name)), [], "Add the retailer's official mark to merchantRegistry.json");
});
