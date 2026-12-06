export const MAX_PLAN_QUANTITY = 99;
export const MAX_PLAN_ITEMS = 100;

function productId(id) {
  const number = Number(id);
  return Number.isSafeInteger(number) && number > 0 ? number : null;
}

export function normalizePlan(value) {
  const items = [];
  const seen = new Set();
  for (const row of Array.isArray(value?.items) ? value.items : []) {
    const id = productId(row?.id);
    if (id === null || seen.has(id) || items.length >= MAX_PLAN_ITEMS) continue;
    seen.add(id);
    const quantity = Number(row.quantity);
    items.push({id, name: row.name, category: row.category,
      quantity: Number.isInteger(quantity) && quantity > 0 ? Math.min(quantity, MAX_PLAN_QUANTITY) : 1});
  }
  const budget = value?.budget;
  return {budget: typeof budget === "string" || typeof budget === "number" ? budget : "", items};
}

export function addPlanProduct(plan, product) {
  const id = productId(product.id);
  if (id === null || plan.items.some(item => item.id === id) || plan.items.length >= MAX_PLAN_ITEMS) return plan;
  return {...plan, items: [...plan.items, {id, name: product.name, category: product.category, quantity: 1}]};
}

export function updatePlanQuantity(plan, id, delta) {
  return {...plan, items: plan.items.map(item => item.id === id ?
    {...item, quantity: Math.min(MAX_PLAN_QUANTITY, Math.max(1, item.quantity + delta))} : item)};
}

export function planTotals(items, budget) {
  const subtotalCents = items.reduce((sum, item) =>
    sum + (item.price_egp == null ? 0 : Math.round(item.price_egp * 100) * item.quantity), 0);
  const missingPrices = items.some(item => item.price_egp == null);
  const amount = Number(budget);
  return {
    total: subtotalCents / 100,
    quantity: items.reduce((sum, item) => sum + item.quantity, 0),
    missingPrices,
    remaining: Number.isFinite(amount) && amount > 0 && !missingPrices ?
      (Math.round(amount * 100) - subtotalCents) / 100 : null,
  };
}

export function planCartRows(items) {
  return items.map(({id, quantity}) => ({product_id: id, quantity}));
}
