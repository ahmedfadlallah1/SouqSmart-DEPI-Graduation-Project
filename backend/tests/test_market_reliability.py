"""PriceLens lookup resilience, using only mocked endpoints."""
from datetime import datetime, timezone

import httpx
import pytest

from app.agent import live_offers


TITLE = "Redmi Note 14 Pro 4G 256GB 8GB RAM"
REQUEST = live_offers.model_request(TITLE)


def candidate(pid):
    return {"id": pid, "title": TITLE}


def row(store):
    return {"retailer": store, "title": TITLE, "price": 17000, "in_stock": True,
            "last_seen": datetime.now(timezone.utc).isoformat(), "condition": "new",
            "link": f"https://pricelens.store/api/v1/affiliate/go/{store}"}


def lookup(monkeypatch, handler):
    calls, reservations, stages = [], [], []

    def reserve():
        reservations.append(True)
        return True

    def respond(request):
        calls.append(request.url.path)
        return handler(request, calls)

    monkeypatch.setattr(live_offers, "_reserve", reserve)
    with httpx.Client(transport=httpx.MockTransport(respond)) as client:
        result = live_offers._lookup(client, REQUEST, stages.append)
    assert len(calls) == len(reservations)
    return result, calls, stages


def test_search_once_more_after_transport_timeout(monkeypatch):
    def handler(request, calls):
        if len(calls) == 1:
            raise httpx.ConnectTimeout("test timeout", request=request)
        if request.url.path.endswith("/search"):
            return httpx.Response(200, json={"products": [candidate("a")]})
        return httpx.Response(200, json={"offers": [row("Noon")]})

    result, calls, stages = lookup(monkeypatch, handler)
    assert result["status"] == "results"
    assert [o["store"] for o in result["offers"]] == ["Noon"]
    assert len(calls) == 3 and calls[0] == calls[1]
    assert stages == ["web_search", "web_verify"]
    assert not result.get("partial")


def test_keep_earlier_verified_offers_when_duplicate_exact_id_fails(monkeypatch):
    def handler(request, calls):
        if request.url.path.endswith("/search"):
            return httpx.Response(200, json={"products": [candidate("a"), candidate("b")]})
        if "/a/" in request.url.path:
            return httpx.Response(200, json={"offers": [row("Noon"), row("Jumia")]})
        return httpx.Response(503)

    result, calls, _ = lookup(monkeypatch, handler)
    assert result["status"] == "results" and result["partial"]
    assert result["ranking"] is None
    assert {o["store"] for o in result["offers"]} == {"Noon", "Jumia"}
    assert len(calls) == 4 and calls[-1] == calls[-2]


def test_failed_first_record_does_not_hide_later_exact_offer(monkeypatch):
    def handler(request, calls):
        if request.url.path.endswith("/search"):
            return httpx.Response(200, json={"products": [candidate("a"), candidate("b")]})
        if "/a/" in request.url.path:
            return httpx.Response(404)
        return httpx.Response(200, json={"offers": [row("Jumia")]})

    result, calls, _ = lookup(monkeypatch, handler)
    assert result["partial"] and result["offers"][0]["store"] == "Jumia"
    assert len(calls) == 3


def test_capped_exact_candidates_are_reported_as_incomplete(monkeypatch):
    def handler(request, calls):
        if request.url.path.endswith("/search"):
            return httpx.Response(200, json={"products": [candidate(str(i)) for i in range(5)]})
        return httpx.Response(200, json={"offers": [row("Jumia")]})

    result, calls, _ = lookup(monkeypatch, handler)
    assert result["partial"] and result["ranking"] is None
    assert len(calls) == 4


def test_provider_quota_failure_is_not_retried_and_not_called_empty(monkeypatch):
    def handler(request, calls):
        if request.url.path.endswith("/search"):
            return httpx.Response(200, json={"products": [candidate("a"), candidate("b")]})
        return httpx.Response(429, headers={"Retry-After": "60"})

    result, calls, _ = lookup(monkeypatch, handler)
    assert result == {"status": "unavailable"}
    assert len(calls) == 2


def test_malformed_data_does_not_count_as_no_offers(monkeypatch):
    def handler(request, calls):
        if request.url.path.endswith("/search"):
            return httpx.Response(200, json={"products": [candidate("a")]})
        return httpx.Response(200, json={"unrecognized_format": True})

    result, calls, _ = lookup(monkeypatch, handler)
    assert result == {"status": "unavailable"}
    assert len(calls) == 2


def test_arabic_natural_switch_and_store_request_is_recognized():
    msg = "طيب سيب الآيفون والسامسونج دلوقتي. دور على Redmi Note 14 4G 256GB في أكتر من متجر، واعرض المتاح لنفس النسخة بس."
    request = live_offers.model_request(msg)
    assert request.query == "Redmi Note 14 256GB 4G"
    assert live_offers.explicitly_external(msg)
    assert live_offers.market_requested(msg)
    assert live_offers.explicitly_external("شوف عروض Redmi Note 14 4G 256GB")
    assert not live_offers.explicitly_external("دور على مواصفات Redmi Note 14 4G 256GB في الكتالوج")


def test_catalog_only_offer_query_does_not_request_external_search():
    assert not live_offers.explicitly_external("شوف عروض Redmi Note 14 4G 256GB المسجلة في الكتالوج")


def test_retry_obeys_request_quota(monkeypatch):
    requests = []
    budget = iter([True, False])
    monkeypatch.setattr(live_offers, "_reserve", lambda: next(budget))

    def respond(request):
        requests.append(request.url.path)
        raise httpx.ConnectError("fixture connection failure", request=request)

    with httpx.Client(transport=httpx.MockTransport(respond)) as client, pytest.raises(TimeoutError):
        live_offers._lookup(client, REQUEST, lambda _: None)
    assert requests == ["/api/v1/partner/search"]


def test_agent_routes_natural_model_switch_to_exact_web_lookup(monkeypatch, fake_llm):
    from app.agent.agent import answer_message

    requested = []
    monkeypatch.setattr(live_offers, "configured", lambda: True)

    def search(request, progress=None):
        requested.append(request.query)
        return {"status": "empty", "model": request.title}

    monkeypatch.setattr(live_offers, "search_live_offers", search)
    message = ("طيب سيب الآيفون والسامسونج دلوقتي. دور على Redmi Note 14 4G 256GB في أكتر من متجر، "
               "واعرض المتاح لنفس النسخة بس.")
    result, cached = answer_message("natural-switch-market", message)
    assert requested == ["Redmi Note 14 256GB 4G"]
    assert result["external_search"]["status"] == "empty"
    assert not cached and not fake_llm.calls
