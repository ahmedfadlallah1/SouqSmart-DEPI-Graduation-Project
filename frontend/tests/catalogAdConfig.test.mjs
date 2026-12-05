import assert from "node:assert/strict";
import test from "node:test";

import { adVisibility, adsenseVerification, catalogAdsenseConfig } from "../src/catalogAdConfig.mjs";

const client = "ca-pub-1234567890123456";
const slot = "1234567890";

test("manual ad requires both well-formed IDs and explicit activation", () => {
  assert.equal(catalogAdsenseConfig({}), null);
  const config = {VITE_ADSENSE_CLIENT_ID: client, VITE_ADSENSE_SLOT_ID: slot};
  assert.equal(catalogAdsenseConfig(config), null);
  config.VITE_ADSENSE_ENABLED = "true";
  assert.deepEqual(catalogAdsenseConfig(config), {client, slot});
  assert.equal(catalogAdsenseConfig({...config, VITE_ADSENSE_SLOT_ID: "1234567"}), null);
  assert.equal(catalogAdsenseConfig({...config, VITE_ADSENSE_CLIENT_ID: client + '<foo>'}), null);
});

test("verification produces independent meta-tag content and ads.txt", () => {
  const verification = {ADSENSE_VERIFICATION_PUBLISHER_ID: client};
  assert.equal(catalogAdsenseConfig(verification), null);
  assert.equal(adsenseVerification({VITE_ADSENSE_CLIENT_ID: client}), null);
  assert.deepEqual(adsenseVerification(verification), {
    client, adsTxt: "google.com, pub-1234567890123456, DIRECT, f08c47fec0942fa0\n",
  });
  assert.equal(adsenseVerification({ADSENSE_VERIFICATION_PUBLISHER_ID: client + '"<img>'}), null);
});

test("only Google-filled units get a visible label", () => {
  assert.equal(adVisibility(null), "pending");
  assert.equal(adVisibility("filled"), "filled");
  for (const status of ["unfilled", "unfill-optimized"]) assert.equal(adVisibility(status), "hidden");
});
