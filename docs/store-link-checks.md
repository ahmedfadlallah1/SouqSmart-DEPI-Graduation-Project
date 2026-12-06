# Store link checks

Run `node frontend/scripts/auditStoreLinks.mjs` with Node.js 22 to review the current deployment's distinct canonical store destinations. It checks at most four links at a time, with an eight-second limit per request and no follow of redirects. It does not click affiliate or PriceLens links.

An HTML response shows that an endpoint responded, not that the listing is usable, has stock, or is still the right variant. Review redirects, access challenges, missing listings, and timeouts in a normal browser. If failures are confirmed, replace the offer only with evidence for the same variant, store, price and availability; otherwise make a narrowly scoped note in `frontend/src/offerNavigation.mjs` and remove it after a successful recheck. Never count manual search links as offers or retailer clicks.

Store pages open separately. The original SouqSmart page always has a recovery affordance. Browsers cannot tell this site whether another origin rendered a blank page; no browser cross-origin fetch, iframe, automatic retry, or automatic Google navigation is used.
