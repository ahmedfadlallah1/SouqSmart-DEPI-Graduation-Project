# Catalog offer states

Price verification (`price_status`) and inventory (`stock_status`) are independent. Inventory is scoped to the linked seller. A confirmed inventory status needs a store, HTTPS listing, and check date. If seller availability cannot be confirmed, use `unknown`; never infer sold-out from missing evidence. Keep a purchasable, variant-matched retailer offer in preference to a sold-out listing, without overwriting the product identity. Shopping totals and chat rankings exclude unverified and explicitly sold-out offers.

Checked 2026-12-04 (Egypt): [Games World Egypt](https://www.gamesworldegypt.com/anker-soundcore-life-q30-hybrid-active-noise-cancelling-headphones-bluetooth-with-multiple-modes-hi-res-sound-bluetooth-headphones-custom-eq-via-app-40h-playtime-multipoint-connection) explicitly showed Life Q30 out of stock. [CairoVolt](https://cairovolt.com/en/soundcore/audio/soundcore-q30-headphones) listed Life Q30 A3028 (40 h with ANC / 60 h without), in stock at EGP 4,824. ID 37 now uses the CairoVolt listing.

Live storefront checks (Arabic and English): Q30 shows EGP 4,824, verified, in stock at CairoVolt; Samsung Galaxy Buds3 Pro shows unverified price and unknown availability; JBL Live Pro 2 shows unverified price and out of stock at Audio Tech Egypt. The latter two remained selectable for specs comparison and their wishlist buttons were enabled; cart buttons were disabled with reasons. The Q30 details displayed the source and check date. In a live chat comparing the three, the cheapest answer ranked only the priced Q30. SQLite and the 40-product search index were refreshed. The original full audit is a historical snapshot.

### Rechecking retailer listings after publication

Set `SOUQSMART_OFFER_AUDIT_ENABLED=1` on the single backend worker to run an
initial check and repeat every six hours. The job covers catalog price links
and optional catalog offers, not the separate licensed live-search responses.
It checks only approved HTTPS retailer hosts in `app.offer_audit.HOSTS` and
honors robots rules, request pacing, and access/rate-limit responses. New
approved retailer domains can be added centrally. No shopper request triggers
a fetch.

A missing listing, or redirect to a different listing or a category on the
same retailer, withdraws the old link. Confirmed out-of-stock or changed price
removes the offer from purchasing and price ranking; specifications stay
visible. Unreachable, blocked, or ambiguous pages are not treated as out of
stock. After seven days without sufficiently direct evidence, the display
stops presenting the recorded price or availability as verified. A check
confirms only a matching product page and an unambiguous structured EGP offer
at the recorded price and stock status. It does not copy a different price,
substitute another SKU, or follow third-party links. Review conflicting
listings manually or use a signed retailer update for the exact SKU.

Results persist in SQLite without rewriting the catalog snapshot. They are
scoped to the exact reviewed evidence, so a newly reviewed link, price, or
signed observation supersedes an old check. Existing carts stay intact, but
an offer that loses eligibility cannot be checked out. Catalog/chat caches
and open price pages use the revised evidence.
