import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
const manifest = JSON.parse(readFileSync(new URL("../src/components/productMedia.json", import.meta.url)));
const catalog = readFileSync(new URL("../../backend/data/catalog.csv", import.meta.url), "utf8")
  .trim().split(/\r?\n/g).slice(1).map(line => line.split(",",3));
test("all catalog identities have independent artwork records",()=>{
  const entries = Object.values(manifest);
  assert.equal(entries.length,catalog.length);
  for (const [name, brand, category] of catalog)
    assert.equal(entries.filter(row => row.name===name && row.brand===brand && row.category===category).length,1,name);
});
test("local and retailer images are unique, sourced, and correctly attributed",()=>{
  const loaded = new Set();
  for (const [id, item] of Object.entries(manifest)) {
    if (item.kind==="icon") { assert.ok(item.reason); assert.equal(item.file,undefined); continue; }
    assert.match(item.source,/^https:\/\//);
    if (item.kind==="retailer") {
      const url = new URL(item.imageUrl);
      assert.equal(url.protocol,"https:");
      assert.equal(url.username,"");
      assert.equal(url.password,"");
      assert.equal(item.file,undefined);
      assert.equal(loaded.has(url.href),false);
      loaded.add(url.href);
      continue;
    }
    const isStudio = item.stage === "studio";
    assert.equal(item.file,"souq-"+id+(isStudio ? "-studio.webp" : ".jpg"));
    assert.equal(loaded.has(item.file),false);
    loaded.add(item.file);
    const file = readFileSync(new URL("../public/product-media/"+item.file, import.meta.url));
    assert.ok(file.length>1000 && file.length<95000,item.file);
    if (isStudio) {
      assert.equal(file.toString("ascii", 0, 4), "RIFF");
      assert.equal(file.toString("ascii", 8, 12), "WEBP");
      assert.equal(file.toString("ascii", 12, 16), "VP8X");
      assert.ok(file[20] & 0x10, "studio art carries alpha");
      assert.equal(file.readUIntLE(24, 3) + 1, item.width);
      assert.equal(file.readUIntLE(27, 3) + 1, item.height);
      assert.equal(item.width * 3, item.height * 4);
    } else assert.equal(file.readUInt16BE(0),0xffd8,item.file);
    if(item.kind==="photo") {
      assert.ok(item.author);
      assert.match(item.licenseUrl,/^https:\/\/creativecommons\.org\//);
    } else assert.equal(item.kind,"illustration");
  }
});

test("the HP demo listing has labeled representative artwork without changing catalog identity",()=>{
  const hp = manifest[26];
  assert.equal(hp.name,"HP Pavilion 14");
  assert.equal(hp.kind,"illustration");
  assert.match(hp.referenceModel,/Pavilion Plus 14-ew/);
});
