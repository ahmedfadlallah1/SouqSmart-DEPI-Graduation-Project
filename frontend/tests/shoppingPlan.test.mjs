import {test} from "node:test";
import assert from "node:assert/strict";
import {normalizePlan, addPlanProduct, updatePlanQuantity, planTotals, planCartRows} from "../src/shoppingPlan.mjs";

const laptop = (id) => ({id, name: "Laptop " + id, category: "laptops"});
const priced = (plan, price) => plan.items.map(row => ({...row, price_egp: price}));

test("keeps old items and budget, and adds two different laptops without replacing either", () => {
  const old = normalizePlan({budget:"100000", items:[laptop(10)]});
  assert.equal(old.items[0].quantity, 1);
  const next = addPlanProduct(old, laptop("11"));
  assert.deepEqual(next.items.map(row => row.id), [10,11]);
  assert.deepEqual(planTotals(priced(next, 30000), next.budget), {
    total:60000, quantity:2, missingPrices:false, remaining:40000,
  });
  assert.equal(addPlanProduct(next, laptop(10)), next);
});

test("keeps quantity through storage and sends it to the existing cart API", () => {
  let plan = addPlanProduct(normalizePlan(null), laptop(10));
  plan = updatePlanQuantity(plan, 10, 1);
  const restored = normalizePlan(JSON.parse(JSON.stringify(plan)));
  assert.deepEqual(planCartRows(restored.items), [{product_id:10, quantity:2}]);
  assert.deepEqual(planTotals(priced(restored, 30000), "50000"), {
    total:60000, quantity:2, missingPrices:false, remaining:-10000,
  });
  assert.equal(updatePlanQuantity(restored, 10, -50).items[0].quantity, 1);
  assert.equal(updatePlanQuantity(restored, 10, 100).items[0].quantity, 99);
});

test("does not claim a budget balance when a saved product loses its verified offer", () => {
  const plan = normalizePlan({items:[laptop(10), laptop(11)]});
  const items = [{...plan.items[0], price_egp:200.25}, {...plan.items[1], price_egp:null}];
  assert.deepEqual(planTotals(items, "500"), {
    total:200.25, quantity:2, missingPrices:true, remaining:null,
  });
  assert.equal(planTotals(items.slice(0,1), "").remaining, null);
});
