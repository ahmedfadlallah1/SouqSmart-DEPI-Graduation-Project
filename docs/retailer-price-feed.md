# Authorized retailer price updates

No retailer feed is enabled by default. The existing catalog remains sourced snapshots. This release adds an optional incoming signed webhook. An authorized retailer or its approved integration must actually send price updates; don't treat an ordinary retail product URL or an affiliate program as a feed. A provider offering a pull-only API needs a separate authorized poller. Egyptian retailer [Sama Link](https://doc.sama-link.com/store-api/quick-start/) documents a read-only variant API behind a retailer-issued key, not permission to reuse its offers or evidence that it sends this webhook.

## Onboard an approved merchant

1. Obtain confirmation of permission to display the data publicly, frequency/scope of updates, and matching exact seller variant identifiers.
2. For each SKU, match the product's existing catalog ID, exact `spec_variant`, `price_url` and `price_store` to the merchant's offered listing. Require a verified variant. Use a separate 32-byte secret, represented as 64 hex characters, for each store.
3. Set the JSON under `SOUQSMART_RETAILER_WEBHOOKS_JSON` in the backend runtime secret/environment configuration, not the browser bundle or Git. Configure the merchant/approved integration to send the signed message format below. Duplicate product IDs across mappings are not enabled. To disable updates remove the mapping or set `enabled: false`; the last verified observation remains as historical catalog evidence.
4. Verify a real changed price, its exact destination/variant, timestamp, stock state, and a new chat/cart request before announcing any merchant as live. Restart only the backend if changing configuration; never commit keys or synthetic offers.

The decoded JSON shape is `{ "retailer-slug": { "enabled": true, "secret": "<64 hex characters>", "offers": { "<store SKU>": { "product_id": 3, "variant": "<exact catalog spec_variant>", "store": "<exact catalog price_store>", "url": "https://retailer.example/exact-variant" } } } }`.

## Incoming event

`POST /api/v1/retailer-prices/webhook/<retailer-slug>`, JSON fields: `sku`, `updated_at` (UTC Unix seconds when the offer was observed), `currency: "EGP"`, `price_piasters` (positive integer or null), and `stock` (`in_stock`, `out_of_stock`, or `unknown`). This format is only for the ordinary published price; don't send coupon-only or financing prices as unconditional. The destination and original catalog identity are not supplied by the event.

Send `X-Price-Timestamp` with the current Unix seconds and `X-Price-Signature` with the lowercase hex HMAC-SHA256 using the decoded secret. The exact signed bytes are the ASCII retailer slug, dot, timestamp, dot, then the raw request body. Delivery retries can re-sign the same observation with the current delivery timestamp. Replayed or older observations do not replace current data. Events more than 24 hours old, malformed, or signed outside the allowed five-minute delivery window are rejected. For concurrent updates, use strictly increasing observation times for the same SKU. A product route only applies an update if the pre-approved variant/source/seller still matches the catalog. The explicit CSV reseed process may replace recorded evidence; mature integrations should re-send current observations after reseeding.

After acceptance, the catalog APIs and next chat/cart requests read the changed price; existing completed demo orders remain historical. When a feed is configured, an open catalog/detail checks the lightweight revision once per minute while visible and reloads data when it changes. The UI labels the last retailer observation time, not a guarantee that the offer is still available at this moment. Ad flags, click metrics, and affiliate data never enter price updates.
