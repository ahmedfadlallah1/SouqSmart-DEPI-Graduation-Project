from datetime import datetime, timedelta, timezone
import json

import pytest

from app.agent import live_offers, market_context
from tests.test_chat_sessions import client, send


def ask(who, session, text):
    response = send(who, session, text)
    assert response.status_code == 200, response.text
    return response.json()


@pytest.mark.parametrize("status", ["empty", "unavailable", "disabled"])
def test_shipping_does_not_fall_back_to_older_catalog_after_failed_search(monkeypatch, status):
    monkeypatch.setattr(live_offers, "configured", lambda: status != "disabled")
    monkeypatch.setattr(live_offers, "search_live_offers",
                        lambda request, *a: {"status": status, "model": request.title})
    who = client("shipping")
    first = ask(who, "route", "Compare catalog prices of Samsung Galaxy A16 and Samsung Galaxy A17 4G.")
    assert "Galaxy A16" in first["reply"]
    ask(who, "route", "دور على Redmi Note 14 4G 256GB في المتاجر")
    # Even without the transient offer cache, the last requested variant persists.
    monkeypatch.setattr(market_context, "get_cached", lambda *_: None)
    for q in ("مين أرخص بعد الشحن؟", "طيب والشحن؟"):
        result = ask(who, "route", q)
        reply = result["reply"]
        assert "Redmi Note 14 256GB 4G" in reply and "عروض مؤكدة" in reply
        assert "Galaxy A16" not in json.dumps(result) and not result["price_sources"] and not result["products"]


@pytest.mark.parametrize("fees,expected", [
    ((None, 20), ("مقدرش أقارن الإجمالي", "٨٬٠٠٠", "٨٬١٠٠", "الشحن مش معروف")),
    ((300, 20), ("أقل سعر ظهر", "٨٬١٢٠", "Other Store")),
])
def test_shipping_ranking_accounts_for_every_offer(monkeypatch, fees, expected):
    monkeypatch.setattr(live_offers, "configured", lambda: True)
    def search(request, *a):
        fetched = (datetime.now(timezone.utc) - timedelta(minutes=1)).isoformat()
        rows = [{"store": name, "price": price, "shipping": shipping, "condition": "new",
                 "conditional": False, "checked_at": fetched, "url": f"https://pricelens.store/api/v1/affiliate/go/{i}"}
                for i, (name, price, shipping) in enumerate(zip(("One Store", "Other Store"), (8000, 8100), fees))]
        return {"status": "results", "model": request.title, "variant": "256 GB · 4G", "offers": rows}
    monkeypatch.setattr(live_offers, "search_live_offers", search)
    who = client("shipping-results")
    ask(who, "r", "دور على Redmi Note 14 4G 256GB في المتاجر")
    reply = ask(who, "r", "مين أرخص بعد الشحن؟")["reply"]
    assert all(text in reply for text in expected)


@pytest.mark.parametrize("q", [
    "دور على iPhone 13 Pro Max 256GB، ولو مش موجود ما تقترحش بديل",
    "دور على سعر iPhone 13 Pro Max 256GB في المتاجر المصرية. لو مفيش عرض مؤكد لنفس الموديل، ما تقترحش iPhone 16 أو أي موديل تاني.",
    "Search stores for iPhone 13 Pro Max 256GB. Do not suggest iPhone 16 as a substitute.",
])
def test_no_alternatives_in_payload_then_explicit_permission(monkeypatch, q):
    seen = []
    monkeypatch.setattr(live_offers, "configured", lambda: True)
    def search(request, *_):
        seen.append(request.query)
        return {"status":"empty","model":request.title}
    monkeypatch.setattr(live_offers, "search_live_offers", search)
    who = client("no-alt")
    result = ask(who, "case", q)
    assert seen == ["iPhone 13 Pro Max 256GB"]
    assert "iPhone 16" not in json.dumps(result)
    assert not result["products"] and not result["price_sources"] and not result["comparison"]
    monkeypatch.setattr("app.tools.search.search_products", lambda **kw: [{
        "id": 101, "name": "Apple iPhone 16", "category": "phones",
        "price_egp": 69990, "price_status": "verified", "stock_status": "in_stock",
        "price_url": "https://retailer.eg/iphone-16", "price_store": "Test Store",
    }])
    reopened = ask(who, "case", "طيب ورّيني بدائل")
    assert "بدائل من الكتالوج" in reopened["reply"] and "iPhone 16" in reopened["reply"]
    assert reopened["price_sources"]
