# External Egyptian offer lookup (off until authorized)

SouqSmart continues to answer from its own catalog. If an exact supported phone
is missing and the customer is shopping, a separately enabled integration can
search PriceLens' Egyptian market API. It can also look up an exact catalog
phone when the customer explicitly asks for external stores.

Initial automatic model recognition covers iPhone, numbered Samsung Galaxy
models and Redmi Note. Other devices still use the catalog and its existing
not-found behavior. Do not tell viewers that all products or the entire web
are searched. This is offer lookup via a provider, not a search engine crawler.

## Enable only once all prerequisites are met

1. Get written permission covering public display in SouqSmart, and an API
   key with market access. Confirm the scope also covers any desired tracking,
   attribution and retained data. Review [PriceLens published API and plans](https://pricelens.store/en/developers)
   and the [terms](https://pricelens.store/en/legal/terms); don't infer that a
   trial or an API key alone grants public redistribution.
2. Add `SOUQSMART_PRICELENS_API_KEY` to the backend's server-only environment
   and set `SOUQSMART_PRICELENS_LICENSED=1` only after approval.
   Never paste the key in chat or put it in frontend settings or source control.
3. In a staging or privately accessible deployment, compare search/market
   response shapes against the current API before opening the feature to users.
   The public docs document the endpoints and offer fields but not full search
   and market JSON examples. Unexpected envelopes fail closed.
4. Validate at least two retailer listings for the same model, capacity and
   condition through the real provider. A result is not “live at the store”:
   we display when the source last checked the price, and require it to be
   less than 24 hours old. If condition is unknown or payment is conditional,
   the offer is not ranked. Shipping is reported when supplied.
5. Watch for 401/403/429 and timeouts. The client shows no automated prices
   in these cases. Keep provider-side quota and billing limits as the
   enforcement layer; the app also limits provider requests per process.
   Server calls go only to the fixed HTTPS API, not to user-supplied URLs.

Only sanitized model and variant details are sent for the search. External
prices are not stored in the catalog, exported, placed in the cart, cached in
Redis, or retained in chat history. Normal catalog prices, baskets and store-click
metrics are unchanged. When disabled, an optional visitor-clicked Google link
is labeled as a manual search; the site does not fetch it.
