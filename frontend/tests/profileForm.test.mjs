import { test } from "node:test";
import assert from "node:assert/strict";
import { profileDraft, profilePayload } from "../src/pages/profileForm.mjs";

test("optional fields stay empty and identity is not submitted", () => {
  const draft = profileDraft({name: "Demo", email: "me@example.test", sub: "private"});
  assert.deepEqual(profilePayload(draft), {
    display_name: "Demo", favorite_category: null, usual_budget_egp: null, favorite_brands: [],
  });
});
test("Arabic digits and punctuation are supported, and reset is distinct from keeping a photo", () => {
  const draft = {displayName:"  Demo  ",category:"laptops", budget:"١٥٬٠٠٠", brands:"HP، Lenovo, ASUS"};
  const result=profilePayload(draft,null);
  assert.equal(result.usual_budget_egp,15000);
  assert.deepEqual(result.favorite_brands,["HP","Lenovo","ASUS"]);
  assert.equal(result.avatar,null);
  assert.equal("avatar" in profilePayload(draft),false);
  assert.throws(()=>profilePayload({...draft,budget:"-20"}),/budget/);
});

test("identity edits and shopping edits submit only their own fields", () => {
  const draft = profileDraft({name:"Test"});
  assert.deepEqual(profilePayload(draft,undefined,"identity"),{display_name:"Test"});
  assert.deepEqual(profilePayload(draft,undefined,"preferences"),{favorite_category:null,usual_budget_egp:null,favorite_brands:[]});
});
