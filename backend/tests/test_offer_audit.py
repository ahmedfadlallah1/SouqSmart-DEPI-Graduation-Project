import json
from contextlib import closing
from datetime import datetime, timedelta, timezone

import httpx
import pytest

from app import offer_audit as a
from app.catalog_offer import is_orderable
from app.database.connection import get_connection
from app.tools.search import catalog_revision, find_products_by_ids, search_products


JUMIA = "https://www.jumia.com.eg/samsung-galaxy-a16-grey-135410148.html"
NEW = "https://www.jumia.com.eg/samsung-galaxy-a16-grey-131618003.html"
SHOPIFY = "https://www.compumarts.com/products/matching-laptop?variant=500"
DAY = datetime.now(timezone.utc).date()


def offer(url=JUMIA, **kw):
    return {"id": "catalog", "product_id": 1, "url": url, "price_egp": 10899,
            "checked_on": DAY.isoformat(), "stock": "in_stock", "store": "Jumia Egypt", **kw}


def page(url, price=10899, stock="InStock", canonical=None, type_="Offer", **kw):
    quote = {"@type": type_, "url": url, "priceCurrency": "EGP", "price": price,
             "availability": "https://schema.org/" + stock, **kw}
    data = {"@type": "Product", "url": url, "offers": quote}
    head = '<link rel="canonical" href="' + (canonical or url) + '">'
    return httpx.Response(200, headers={"Content-Type": "text/html"},
                          text=head + '<script type="application/ld+json">' + json.dumps(data) + '</script>')


@pytest.mark.parametrize(("status", "target", "expected"), [
    (302, "/android-phones/?oos=1", "invalid"),
    (302, NEW, "invalid"),
    (302, "/security/challenge", "unconfirmed"),
    (302, "https://127.0.0.1/admin", "unconfirmed"),
    (302, "https://www.amazon.eg/another", "unconfirmed"),
    (301, "/ar/renamed-same-sku-135410148.html", "confirmed"),
    (404, None, "invalid"), (410, None, "invalid"),
    (403, None, "unconfirmed"), (429, None, "unconfirmed"), (503, None, "unconfirmed"),
])
def test_redirect_and_http_outcomes(status, target, expected):
    calls = []
    def reply(req):
        calls.append(str(req.url))
        if len(calls) == 1:
            return httpx.Response(status, headers={"location": target} if target else {})
        return page(str(req.url))
    with httpx.Client(transport=httpx.MockTransport(reply)) as client:
        assert a.inspect_offer(client, offer()) == expected
    assert len(calls) == (2 if expected == "confirmed" else 1)


def test_variant_cannot_change_on_second_merchant():
    def reply(req):
        return httpx.Response(302, headers={"location": "https://compumarts.com/products/matching-laptop?variant=501"})
    with httpx.Client(transport=httpx.MockTransport(reply)) as client:
        assert a.inspect_offer(client, offer(SHOPIFY)) == "invalid"


@pytest.mark.parametrize(("response", "expected"), [
    (page(JUMIA), "confirmed"),
    (page(JUMIA, price=12000), "changed"),
    (page(JUMIA, stock="OutOfStock"), "out_of_stock"),
    (page(JUMIA, stock="PreOrder"), "unconfirmed"),
    (page(JUMIA, type_="AggregateOffer"), "unconfirmed"),
    (page(JUMIA, canonical="https://www.jumia.com.eg/android-phones/"), "invalid"),
])
def test_exact_product_quote(response, expected):
    with httpx.Client(transport=httpx.MockTransport(lambda _: response)) as client:
        assert a.inspect_offer(client, offer()) == expected


def test_robots_denial_and_wrong_seller_are_not_a_success():
    calls = []
    def reply(req):
        calls.append(str(req.url))
        if req.url.path == "/robots.txt":
            return httpx.Response(200, text="User-agent: *\nDisallow: /")
        return page(JUMIA, seller={"name": "Another shop"})
    with httpx.Client(transport=httpx.MockTransport(reply)) as client:
        assert a.inspect_offer(client, offer(),
                               lambda u: a._robots(client, {}, u)) == "unconfirmed"
        assert len(calls) == 1 and calls[0].endswith("/robots.txt")
        assert a.inspect_offer(client, offer(seller="Original seller")) == "unconfirmed"


def test_old_quote_expires_but_valid_new_evidence_is_not_quarantined(monkeypatch):
    monkeypatch.setattr(a, "AUDIT_ENABLED", True)
    current = offer()
    old = dict(current, checked_on=(DAY - timedelta(days=8)).isoformat())
    assert a.offer_result(old, {}, DAY) == ("stale", None)
    hold = {"result": "invalid", "checked_at": DAY.isoformat(), "evidence": a._evidence(current)}
    checks = {(1, "catalog"): hold}
    assert a.offer_result(current, checks, DAY)[0] == "invalid"
    assert a.offer_result(dict(current, url=NEW), checks, DAY) == (None, None)
    assert a.offer_result(dict(current, checked_on=datetime.now(timezone.utc).isoformat()),
                          checks, DAY) == (None, None)
    hold["evidence"], hold["result"] = a._evidence(old), "confirmed"
    assert a.offer_result(old, checks, DAY) == (None, DAY.isoformat())


def test_catalog_cart_and_cache_use_same_quarantine(monkeypatch):
    from app.commerce import get_cart, set_cart_quantity
    from app.store_offers import offers_for
    from fastapi import HTTPException
    from app import config

    monkeypatch.setattr(a, "AUDIT_ENABLED", True)
    monkeypatch.setattr(config, "SOUQSMART_VERIFIED_OFFERS_JSON", "[]")
    product_id = 1
    with closing(get_connection()) as db, db:
        previous = dict(db.execute("SELECT * FROM products WHERE id=?", (product_id,)).fetchone())
        fields = dict(price_url=JUMIA, price_store="Jumia Egypt", price_status="verified",
                      stock_status="in_stock", price_checked_on=DAY.isoformat(), price_egp=10899)
        def update(values):
            db.execute("UPDATE products SET " + ",".join(k+"=?" for k in values) + " WHERE id=?",
                       (*values.values(), product_id))
        update(fields)
    try:
        assert set_cart_quantity("audit-test-shopper", product_id, 1)["can_checkout"]
        before = catalog_revision()
        with closing(get_connection()) as db, db:
            db.execute("INSERT INTO catalog_offer_checks VALUES (?,?,?,?,?)",
                       (product_id, "catalog", a._evidence(a.catalog_candidate(previous | fields)),
                        "invalid", DAY.isoformat()))
        public = find_products_by_ids([product_id])[0]
        assert public["price_url"] is None and public["stock_status"] == "unknown"
        assert public["price_egp"] is None and not is_orderable(public)
        assert not offers_for(public)
        assert product_id not in [p["id"] for p in search_products(max_price=20000)]
        assert catalog_revision() != before
        cart = get_cart("audit-test-shopper")
        assert len(cart["items"]) == 1 and not cart["can_checkout"]
        with pytest.raises(HTTPException) as error:
            set_cart_quantity("audit-test-shopper", product_id, 2)
        assert error.value.status_code == 409
    finally:
        with closing(get_connection()) as db, db:
            db.execute("DELETE FROM catalog_offer_checks WHERE product_id=?", (product_id,))
            db.execute("DELETE FROM shop_cart WHERE shopper_sub=?", ("audit-test-shopper",))
            db.execute("DELETE FROM shop_cart_versions WHERE shopper_sub=?", ("audit-test-shopper",))
            update({k: previous[k] for k in fields})
