"""Distinguish PriceLens provider failures from confirmed negative matches."""
import logging
from datetime import datetime, timezone

import httpx
import pytest

from app.agent import live_offers


TITLE = "Redmi Note 14 4G 256GB"
KEY = "private-credential-do-not-log"
PRODUCT = {"id": "target", "title": TITLE}
NOW = datetime.now(timezone.utc).isoformat()


def run(monkeypatch, caplog, search, market=None, *, reserve=True):
    def respond(request):
        assert request.headers["Authorization"] == "Bearer " + KEY
        response = search if request.url.path.endswith("/search") else market
        if isinstance(response, int):
            return httpx.Response(response)
        if response == "timeout":
            raise httpx.ReadTimeout("private-error-message", request=request)
        return httpx.Response(200, json=response)

    factory = httpx.Client
    monkeypatch.setenv("SOUQSMART_PRICELENS_LICENSED", "1")
    monkeypatch.setenv("SOUQSMART_PRICELENS_API_KEY", KEY)
    monkeypatch.setattr(live_offers, "_reserve", lambda: reserve)
    monkeypatch.setattr(live_offers.httpx, "Client",
                        lambda **kwargs: factory(transport=httpx.MockTransport(respond), **kwargs))
    caplog.set_level(logging.INFO, logger=live_offers.__name__)
    result = live_offers.search_live_offers(live_offers.model_request(TITLE))
    logs = "\n".join(record.getMessage() for record in caplog.records if record.name == live_offers.__name__)
    assert result["lookup_id"] in logs
    assert all(value not in logs for value in (TITLE, KEY, "private-error-message", "https://", "target"))
    return result, logs


@pytest.mark.parametrize(("response", "reason"), [
    (401, "authorization"), (403, "authorization"), (402, "entitlement"), (429, "provider_quota"),
    ("timeout", "timeout"), ({"items": ["not a product"]}, "malformed_response"),
])
def test_discovery_failure_reasons(monkeypatch, caplog, response, reason):
    result, logs = run(monkeypatch, caplog, response)
    assert result["status"] == "unavailable"
    assert result["reason"] == reason
    assert f"reason={reason}" in logs


def test_local_quota_is_distinct_from_provider_quota(monkeypatch, caplog):
    result, logs = run(monkeypatch, caplog, 429, reserve=False)
    assert result["status"] == "unavailable"
    assert result["reason"] == "local_quota"
    assert "http_search_" not in logs


@pytest.mark.parametrize(("search", "market", "reason"), [
    ({"items": []}, None, "zero_search_results"),
    ({"items": [{"id": "wrong", "title": "Redmi Note 14 4G 128GB"}]}, None, "search_variant_mismatch"),
    ({"items": [PRODUCT]}, {"offers": []}, "zero_market_listings"),
    ({"items": [PRODUCT]}, {"offers": [{"title": "Redmi Note 14 4G 128GB"}]}, "listing_variant_mismatch"),
    ({"items": [PRODUCT]}, {"offers": [{"title": TITLE, "in_stock": False}]}, "listings_rejected"),
])
def test_confirmed_negative_reasons(monkeypatch, caplog, search, market, reason):
    result, _ = run(monkeypatch, caplog, search, market)
    assert result["status"] == "empty"
    assert result["reason"] == reason


def offer(store, price, shipping):
    return {"title": TITLE, "retailer": store, "price": price, "in_stock": True,
            "condition": "new", "shipping_egp": shipping, "last_seen": NOW,
            "link": f"https://pricelens.store/api/v1/affiliate/go/{store}"}


@pytest.mark.parametrize(("stores", "reason", "ranking"), [
    ([offer("Noon", 12499, None)], "single_offer", None),
    ([offer("Jumia", 12499, None), offer("Noon", 12599, 0)], "multiple_offers", "item"),
    ([offer("Jumia", 12499, 200), offer("Noon", 12599, 0)], "multiple_offers", "total"),
])
def test_accepted_offers_and_shipping(monkeypatch, caplog, stores, reason, ranking):
    result, logs = run(monkeypatch, caplog, {"items": [PRODUCT]}, {"offers": stores})
    assert result["status"] == "results"
    assert result["reason"] == reason
    assert result["ranking"] == ranking
    assert len(result["offers"]) == len(stores)
    assert "http_search_200" in logs and "http_market_200" in logs
    assert result["offers"][0]["store"] == ("Noon" if ranking == "total" else stores[0]["retailer"])
