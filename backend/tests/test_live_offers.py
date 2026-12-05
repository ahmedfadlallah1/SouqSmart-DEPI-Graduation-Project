from datetime import datetime, timedelta, timezone

import httpx

from app.agent import live_offers
from app.agent.memory import get_session
from app.agent.agent import answer_message


def _fixture_listing(store, price, *, variant="128GB", age=1, shipping=None, condition="new", **others):
    return {
        "retailer": store, "title": f"Apple iPhone 13 Pro Max {variant}",
        "price": price, "in_stock": True, "shipping_egp": shipping,
        "last_seen": (datetime.now(timezone.utc) - timedelta(hours=age)).isoformat(),
        "link": "https://pricelens.store/api/v1/affiliate/go/" + store.lower().replace(" ", "-") + "?k=demo",
        "condition": condition, **others,
    }


_HTTPX_CLIENT = httpx.Client


def _mock_lookup(monkeypatch, products, offers, *, status_code=200):
    requests = []

    def respond(request):
        requests.append(request)
        if request.url.path.endswith("/search"):
            return httpx.Response(status_code, json={"products": products})
        return httpx.Response(200, json={"currency": "EGP", "offers": offers})

    monkeypatch.setenv("SOUQSMART_PRICELENS_API_KEY", "demo-test-key")
    monkeypatch.setenv("SOUQSMART_PRICELENS_LICENSED", "1")
    monkeypatch.setattr(live_offers, "_reserve", lambda: True)
    monkeypatch.setattr(live_offers.httpx, "Client",
                        lambda **kwargs: _HTTPX_CLIENT(**kwargs, transport=httpx.MockTransport(respond)))
    return requests


PRODUCT = {"id":"exact-128", "title":"Apple iPhone 13 Pro Max 128GB"}


def test_approval_flag_and_key_are_both_required_for_network(monkeypatch):
    monkeypatch.setenv("SOUQSMART_PRICELENS_LICENSED", "0")
    monkeypatch.setenv("SOUQSMART_PRICELENS_API_KEY", "demo-test-key")
    is_called = []
    monkeypatch.setattr(live_offers.httpx, "Client", lambda **_: is_called.append(True))
    request = live_offers.model_request("عايز أرخص ايفون ١٣ بروماكس ١٢٨ جيجا للبيع")
    result = live_offers.search_live_offers(request)
    assert result["status"] == "disabled" and "google.com/search" in result["manual_url"]
    assert not is_called


def test_compares_only_exact_recent_in_stock_offers_and_uses_shipping(monkeypatch):
    listings = [
        _fixture_listing("Shop A", 10000, shipping=300),
        _fixture_listing("Shop B", 10200, shipping=0),
        _fixture_listing("Wrong variant", 9700, variant="256GB"),
        _fixture_listing("Expired", 9500, age=25),
        _fixture_listing("Out", 9000) | {"in_stock": False},
        _fixture_listing("Unspecified", 8000, condition=None),
        _fixture_listing("Conditional", 7000, requires_coupon=True),
        _fixture_listing("Forged host", 6000) | {"link":"https://pricelens.store.bad.test/shop"},
        _fixture_listing("Renamed wrong model", 4000) | {"title":"iPhone 16 Pro Max 128GB"},
        _fixture_listing("Not device", 3000) | {"title":"iPhone 13 Pro Max 128GB screen protector"},
        _fixture_listing("Bad currency", 300) | {"currency":"USD"},
        _fixture_listing("Missing identity", 100) | {"title":""},
        _fixture_listing("Used", 1500, condition="Used"),
    ]
    requests = _mock_lookup(monkeypatch, [PRODUCT, {"id":"wrong","title":"Apple iPhone 16 128GB"}], listings)
    report = []
    result = live_offers.search_live_offers(live_offers.model_request(
        "Email demo@example.test · أرخص آيفون ١٣ برو ماكس ١٢٨ جيجا"), report.append)
    assert report == ["web_search", "web_verify"]
    assert result["ranking"] == "total"
    assert [o["store"] for o in result["offers"]] == ["Shop B", "Shop A", "Conditional", "Unspecified"]
    assert result["offers"][2]["conditional"] and result["offers"][3]["condition"] is None
    assert len(requests) == 2
    assert requests[0].url.params.get("q") == "iPhone 13 Pro Max 128GB"
    assert requests[1].url.path == "/api/v1/partner/products/exact-128/market"
    assert result["offers"][0]["url"].endswith("?k=demo")


def test_asks_for_capacity_and_does_not_call_market_for_ambiguous_variants(monkeypatch):
    requests = _mock_lookup(monkeypatch, [PRODUCT, {"id":"exact-256","title":"iPhone 13 Pro Max 256GB"}], [])
    report = []
    result = live_offers.search_live_offers(live_offers.model_request("ارخص ايفون 13 بروماكس"), report.append)
    assert result["status"] == "ambiguous" and result["variants"] == ["128 GB", "256 GB"]
    assert len(requests) == 1 and report == ["web_search"]


def test_empty_mismatch_and_provider_rate_limit_return_different_status(monkeypatch):
    request = live_offers.model_request("iPhone 13 Pro Max")
    no_match = _mock_lookup(monkeypatch, [{"id":"wrong","title":"iPhone 16 128GB"}], [])
    assert live_offers.search_live_offers(request)["status"] == "empty" and len(no_match) == 1
    _mock_lookup(monkeypatch, [], [], status_code=429)
    assert live_offers.search_live_offers(request)["status"] == "unavailable"


def test_agent_triggers_lookup_but_does_not_store_external_prices_in_history(monkeypatch):
    _mock_lookup(monkeypatch, [PRODUCT], [_fixture_listing("Shop A", 10000), _fixture_listing("Shop B", 10500)])
    stages = []
    result, cached = answer_message("market-test", "تقدر تبحثلي عن ارخص ايفون 13 بروماكس 128 جيجا", progress=stages.append)
    assert not cached and result["external_search"]["status"] == "results"
    assert result["external_search"]["ranking"] == "item"
    assert result["products"] == [] and result["price_sources"] == []
    assert stages == ["understanding", "catalog", "web_search", "web_verify"]
    stored = get_session("market-test")["turns"][-1]["answer"]["external_search"]
    assert stored == {"status": "expired", "model": "iPhone 13 Pro Max", "target": "iPhone 13 Pro Max 128GB"}


def test_wrapped_rows_use_same_exact_model_filter(monkeypatch):
    seen = []

    def respond(request):
        if request.url.path.endswith("/search"):
            return httpx.Response(200, json={"success": True, "data": [PRODUCT]})
        seen.append(request.url.path)
        return httpx.Response(200, json={"success": True, "currency": "EGP", "data": [
            _fixture_listing("Exact", 12000),
            _fixture_listing("Wrong storage", 9500, variant="256GB"),
        ]})

    monkeypatch.setattr(live_offers, "_reserve", lambda: True)
    request = live_offers.model_request("iPhone 13 Pro Max 128GB")
    with _HTTPX_CLIENT(transport=httpx.MockTransport(respond)) as client:
        result = live_offers._lookup(client, request, lambda _: None)
    assert seen == ["/api/v1/partner/products/exact-128/market"]
    assert [offer["store"] for offer in result["offers"]] == ["Exact"]


def test_wrapped_market_foreign_currency_is_not_allowed(monkeypatch):
    def respond(request):
        if request.url.path.endswith("/search"):
            return httpx.Response(200, json={"success": True, "data": {"products": [PRODUCT]}})
        return httpx.Response(200, json={"success": True, "currency": "USD",
                                        "data": {"listings": [_fixture_listing("Foreign", 300)]}})

    monkeypatch.setattr(live_offers, "_reserve", lambda: True)
    with _HTTPX_CLIENT(transport=httpx.MockTransport(respond)) as client:
        result = live_offers._lookup(client, live_offers.model_request("iPhone 13 Pro Max"), lambda _: None)
    assert result["status"] == "empty"


def test_market_partner_competitors_field_still_requires_listing_evidence(monkeypatch):
    def respond(request):
        if request.url.path.endswith("/search"):
            return httpx.Response(200, json={"success": True, "data": {
                "results": [PRODUCT], "currency": "EGP",
            }})
        return httpx.Response(200, json={"success": True, "data": {
            "product": PRODUCT, "currency": "EGP", "availability": {"in_stock_retailers": 3},
            "competitors": [
                _fixture_listing("Exact", 12000),
                _fixture_listing("Different capacity", 9000, variant="256GB"),
                _fixture_listing("Unknown stock", 8000, in_stock=None),
                {"retailer": "Missing evidence", "price": 4200, "in_stock": True},
            ],
            "historical_data": [_fixture_listing("Not a current offer", 1000)],
        }})

    monkeypatch.setattr(live_offers, "_reserve", lambda: True)
    with _HTTPX_CLIENT(transport=httpx.MockTransport(respond)) as client:
        result = live_offers._lookup(client, live_offers.model_request("iPhone 13 Pro Max 128GB"), lambda _: None)
    assert result["comparable_stores"] == 1
    assert [(offer["store"], offer["price"]) for offer in result["offers"]] == [("Exact", 12000)]


def test_titleless_market_offers_require_exact_canonical_product_scope(monkeypatch):
    row = _fixture_listing("Scoped", 15000)
    row.pop("title")
    row.pop("condition")
    different_id = {**row, "product_id": "other-id"}
    stale = _fixture_listing("Stale", 9000, age=25)
    stale.pop("title")
    conflicting = _fixture_listing("Other variant", 10000, variant="256GB")
    for canonical, want_match in (
        (PRODUCT, True),
        ({**PRODUCT, "id": "other-id"}, False),
        ({**PRODUCT, "title": "Apple iPhone 13 Pro Max 256GB"}, False),
        (None, False),
    ):
        def respond(request):
            if request.url.path.endswith("/search"):
                return httpx.Response(200, json={"products": [PRODUCT]})
            return httpx.Response(200, json={"currency": "EGP", "product": canonical,
                                             "competitors": [row, different_id, stale, conflicting]})

        monkeypatch.setattr(live_offers, "_reserve", lambda: True)
        with _HTTPX_CLIENT(transport=httpx.MockTransport(respond)) as client:
            result = live_offers._lookup(client, live_offers.model_request("iPhone 13 Pro Max 128GB"), lambda _: None)
        assert result["status"] == ("results" if want_match else "empty")
        if want_match:
            assert result["ranking"] is None
            assert [o["store"] for o in result["offers"]] == ["Scoped"]
            assert result["offers"][0]["condition"] is None
            assert result["offers"][0]["url"] == row["link"]


def test_live_answer_puts_result_first_without_repeating_source(monkeypatch):
    from app.agent.nodes import external_lookup_answer

    request = live_offers.model_request("iPhone 13 Pro Max 128GB")
    for count, message, expected in [
        (1, "دور على سعر iPhone 13 Pro Max 128GB", "لقيت عرض واحد لنفس النسخة."),
        (1, "Find the price of iPhone 13 Pro Max 128GB", "I found one offer for this exact version."),
        (2, "Find offers for iPhone 13 Pro Max 128GB", "I found offers for this exact version."),
    ]:
        result = {"status": "results", "model": request.title, "offers": [{"price": 12000}] * count}
        monkeypatch.setattr(live_offers, "search_live_offers", lambda *_: result)
        answer = external_lookup_answer({"user_message": message, "preferences": {}}, request)
        assert answer["reply"] == expected
        assert answer["external_search"] == {**result, "target": request.query}
