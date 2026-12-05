# Store links and outbound engagement

A store link leaves SouqSmart and opens the seller's listing; payment, fulfillment, and support are the seller's responsibility. The existing cart/checkout is a demo and does not create an order at a retailer. The dashboard's **Store outbound clicks** counts click events during the preceding 30 days, not orders, unique customers, or commission. Totals are broken down by store. Each accepted event contains a browser-generated event ID, store, offer and product identifiers, placement, and UTC time. The click endpoint takes no browser account credentials and stores no shopper ID, email, IP or conversation text. Older event rows are pruned on later writes outside the 31-day retention window.

## Optional future affiliate links

Set `SOUQSMART_AFFILIATE_LINKS_JSON` in the **backend deployment environment**, not in the Vite bundle. Leave it empty (default) while not approved. Use the store name without the seller suffix and the exact canonical URL from its verified listing:

```json
{
  "Approved retailer": {
    "enabled": true,
    "links": {
      "https://shop.example/listing?variant=123": "https://shop.example/listing?variant=123&affiliate=approved-value"
    }
  }
}
```

Examples above are placeholders only. Accept affiliate destinations only when their verified HTTPS hostname, path, fragment, and existing listing parameters match the canonical listing; third-party redirect networks and changed variants are not enabled in this implementation. Ordinary URLs and best-effort click tracking continue to work if affiliation is unavailable. A disclosed link opens directly even if collecting the click fails. Partner IDs, checkout/payment callbacks and commission ingestion are not implemented.

## Optional manually verified exact-variant offers

`SOUQSMART_VERIFIED_OFFERS_JSON` is an opt-in backend setting for confirming additional *recorded* offers on existing product IDs. It is not a live merchant integration. Only enter authorized merchant URLs with a confirmed check date and the exact variant string from the verified catalog record. Records require `id` (stable offer slug distinct from `catalog`), `product_id`, `variant`, `store`, `url`, `checked_on` (ISO date), `price_egp` (integer), `stock` (`in_stock`, `out_of_stock`, or `unknown`), and `condition: "new"`. Optional fields: `shipping_egp` (integer, 0 for free, or null if unknown), `seller`, and `terms` (e.g. required coupon). Unlike older single catalog records, multiple recorded offers are supported here for store-price chat comparisons and each link retains a stable identity. The narrower feature does not convert sample rates to live offers or change the demo shopping flow.

The Agent ranks verified in-stock offers on price (shipping included only if common total data are available). The cheapest lookup ignores conditional prices unless they are being compared as displayed evidence. A straight comparison lists eligible prices without naming a winner. Affiliate tags are looked up independently when rendering the outbound link, after offer selection. The regression suite swaps affiliate status between a 10,500 EGP offer and an 11,000 EGP offer on the exact same model and tests for identical answers.
