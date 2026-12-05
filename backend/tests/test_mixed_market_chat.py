"""Mixed source and follow-up regressions at the authenticated chat endpoint."""
from datetime import datetime, timedelta, timezone

import pytest

from app.agent import live_offers, market_context, nodes
from app.chat_sessions import scoped_id
from tests.test_chat_sessions import client, send, BASE

CATALOG = [
    {"id": 601, "name": "Apple iPhone 16", "brand": "Apple", "category": "phones",
     "price_egp": 69990, "storage_gb": 128, "ram_gb": 8, "spec_variant": "128 GB · 5G",
     "price_status": "verified", "stock_status": "in_stock", "price_store": "Catalog Store",
     "price_url": "https://store.example/iphone-16", "price_checked_on": "2026-12-04"},
    {"id": 602, "name": "Xiaomi Redmi Note 14", "brand": "Xiaomi", "category": "phones",
     "price_egp": 9500, "storage_gb": 128, "ram_gb": 6, "spec_variant": "128 GB · 4G",
     "price_status": "verified", "stock_status": "in_stock", "price_store": "Wrong Capacity Store",
     "price_url": "https://store.example/redmi-128", "price_checked_on": "2026-12-04"},
]


@pytest.fixture
def market(monkeypatch):
    sent = []
    monkeypatch.setattr(nodes, "search_products", lambda: CATALOG)
    monkeypatch.setattr(live_offers, "configured", lambda: True)

    def search(request, progress=None):
        sent.append(request.query)
        if progress:
            progress("web_search")
            progress("web_verify")
        return {"status": "results", "model": request.title,
                "variant": f"{request.storage} GB · {request.network or '5G'}",
                "offers": [{"store": "Aman Stores", "shipping": None, "price": 13465,
                            "checked_at": (datetime.now(timezone.utc) - timedelta(minutes=1)).isoformat(),
                            "url": "https://pricelens.store/api/v1/affiliate/go/fixture?k=test",
                            "condition": None, "conditional": False}],
                }

    monkeypatch.setattr(live_offers, "search_live_offers", search)
    return sent


@pytest.mark.parametrize("question", [
    "قارنلي في نفس الرد سعر iPhone 16 من كتالوجكم وسعر Redmi Note 14 4G 256GB من المتاجر. افصل مصدر كل سعر وقول لو الشحن مش معروف.",
    "Compare iPhone 16 128GB from the catalog and Redmi Note 14 4G 256GB from stores.",
    "Compare prices of iPhone 16 128GB and Redmi Note 14 256GB 4G.",
])
def test_mixed_comparison_exact_model_scopes_and_follow_up(question, market, fake_llm):
    alice = client("alice")
    sent = send(alice, "mixed", question)
    assert sent.status_code == 200, sent.text
    result = sent.json()
    assert market == ["Redmi Note 14 256GB 4G"]
    assert result["price_sources"][0]["product_id"] == 601
    assert "Wrong Capacity" not in str(result)
    assert result["external_search"]["offers"][0]["price"] == 13465
    assert "128 GB" in result["reply"] and "256GB" in result["reply"]

    # Same signed-in account, freshly opened client (i.e. not React-only state).
    receipt = send(client("alice"), "mixed", "طب إيه كان اسم المتجر اللي جبت منه عرض Redmi 256GB، والشحن كان معروف؟")
    assert receipt.status_code == 200
    assert receipt.json()["reply"].startswith("العرض كان من أمان ستورز. تكلفة الشحن مش معروفة.")
    assert "ما راجعتش العرض من جديد" in receipt.json()["reply"]
    assert "market_follow_up" not in receipt.json() and len(market) == 1
    assert not fake_llm.calls
    history = alice.get(BASE + "/mixed").json()
    assert history["turns"][0]["answer"]["external_search"]["status"] == "expired"
    assert "Aman Stores" not in str(history) and "13465" not in str(history) and "/affiliate/" not in str(history)
    other = send(client("bob"), "mixed", "What was the store and shipping for the earlier Redmi 256GB offer?")
    assert "Aman Stores" not in other.json()["reply"]


def test_same_model_two_capacities_source_split_and_exact_follow_up(market, clean_state):
    alice = client("split")
    result = send(alice, "split", "قارن سعر Redmi Note 14 4G 128GB من الكتالوج و Redmi Note 14 4G 256GB من المتاجر").json()
    assert [x["product_id"] for x in result["price_sources"]] == [602]
    assert market == ["Redmi Note 14 256GB 4G"]
    wrong = send(alice, "split", "What was the store for the previous Redmi Note 14 128GB offer?")
    assert "Aman Stores" not in wrong.json()["reply"]
    clean_state.data.pop(market_context._key(scoped_id("split", "split")))
    expired = send(alice, "split", "What was the retailer for the earlier Redmi Note 14 256GB offer?")
    assert "no longer have the earlier offer details" in expired.json()["reply"]


def test_store_outage_does_not_remove_local_price(market, monkeypatch):
    monkeypatch.setattr(live_offers, "search_live_offers", lambda request, *_: {
        "model": request.title, "status": "unavailable",
    })
    result = send(client("outage"), "mixed", "Compare prices of iPhone 16 128GB and Redmi Note 14 256GB 4G.").json()
    assert "69,990" in result["reply"] and "couldn't be checked" in result["reply"]
    assert result["external_search"]["status"] == "unavailable"


def test_two_store_cards_never_claim_total_when_shipping_is_unknown(market):
    result = send(client("compare"), "mixed",
                  "Compare prices and tell me the cheapest total for iPhone 16 128GB and Redmi Note 14 256GB 4G from stores.").json()
    assert result["external_search"]["offers"][0]["shipping"] is None
    assert "won't rank or total" in result["reply"]
    assert market == ["Redmi Note 14 256GB 4G"]

    result = send(client("compare"), "mixed2",
                  "Compare store prices for iPhone 16 128GB and Redmi Note 14 256GB 4G.").json()
    assert len(result["external_searches"]) == 2
    assert all(s["status"] == "results" for s in result["external_searches"])
    assert not result["price_sources"]


def test_follow_up_copy_leads_with_store_and_shipping_in_both_languages():
    en, ar = market_context._offer_reply([{"store": "Aman Stores", "shipping": None}])
    assert en.startswith("The offer was from Aman Stores. The shipping cost wasn't listed.")
    assert ar.startswith("العرض كان من أمان ستورز. تكلفة الشحن مش معروفة.")
    assert "haven't checked" in en and "ما راجعتش" in ar
    en, ar = market_context._offer_reply([
        {"store": "Aman Stores", "shipping": 0},
        {"store": "Aman Stores", "shipping": 0},
        {"store": "Other Store", "shipping": 60.5},
    ])
    assert ar.count("أمان ستورز") == 1
    assert "الشحن كان مجاني" in ar
    assert "الشحن كان ٦٠٫٥ جنيه" in ar and "EGP 60.5" in en
