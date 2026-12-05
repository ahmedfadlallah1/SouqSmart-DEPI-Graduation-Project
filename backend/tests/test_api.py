import json

import pytest
import redis
from fastapi.testclient import TestClient

from app import config
from app.auth import create_session_token
from app.main import app

TEST_USER = {"sub": "test-user-1", "email": "tester@example.com", "name": "Tester", "picture": None}

PHONE_REQUEST = {
    "intent": "recommend", "category": "phones", "max_price": 15000,
    "brands": [], "priorities": ["camera", "battery"], "needs_text": None,
}


def answer_using_first_product(messages):
    facts = json.loads(messages[-1]["content"])
    first = facts["products"][0]
    return f"I recommend {first['name']} at EGP {first['price_egp']:,}."


@pytest.fixture
def client():
    # New chat/auth integration tests use an isolated signed-in test identity.
    headers = {
        "Cookie": f"souqsmart_session={create_session_token(TEST_USER)}",
        "X-Admin-Password": config.ADMIN_PASSWORD,
    }
    return TestClient(app, headers=headers)


def send_chat(client, session_id, message):
    return client.post("/api/v1/chat", json={"session_id": session_id, "message": message})


def test_history_is_persisted_for_the_correct_account(client, fake_llm):
    fake_llm.understanding = PHONE_REQUEST
    response = send_chat(client, "shared-id-test", "phone under 15000")
    assert response.status_code == 200
    history = client.get("/api/v1/chat/shared-id-test").json()["turns"]
    assert len(history) == 1 and history[0]["answer"]["products"]
    other = {**TEST_USER, "sub": "other-test-user"}
    other_client = TestClient(app, headers={"Cookie": f"souqsmart_session={create_session_token(other)}"})
    assert other_client.get("/api/v1/chat/shared-id-test").json() == {"turns": []}


def test_named_comparison_reports_the_actual_category(client, fake_llm):
    fake_llm.understanding = {"intent": "compare", "product_names": ["Xiaomi Redmi 14C", "Infinix Note 40"]}
    result = send_chat(client, "compare-telemetry", "Compare Xiaomi Redmi 14C and Infinix Note 40")
    assert result.status_code == 200
    analytics = client.get("/api/v1/analytics").json()
    assert analytics["search_count"] == 0
    assert analytics["comparison_count"] == 1
    assert analytics["top_categories"] == [{"name": "phones", "count": 1}]
    assert analytics["recent_requests"][0]["category"] == "phones"



def test_focused_comparison_keeps_context_without_sending_cards_to_client(client, fake_llm):
    session = "focused"
    first = send_chat(client, session, "Compare prices of Anker Soundcore Space One, Sony WH-CH520 and Anker Soundcore Q30")
    next_turn = send_chat(client, session, "Which one has the shortest battery life?")
    for response in (first, next_turn):
        assert response.status_code == 200
        body = response.json()
        assert body["presentation"] == "text" and not body["products"] and body["comparison"] is None
    assert first.json()["reply"].splitlines() == [
        "Anker Soundcore Space One — EGP 4,500",
        "Sony WH-CH520 — EGP 2,800",
        "Anker Soundcore Q30 — EGP 3,200",
    ]
    assert next_turn.json()["reply"] == (
        "Tied for lowest battery: Anker Soundcore Space One, Anker Soundcore Q30 (40 hours)."
    )
    turns = client.get(f"/api/v1/chat/{session}").json()["turns"]
    assert [turn["answer"]["reply"] for turn in turns] == [first.json()["reply"], next_turn.json()["reply"]]
    assert all(turn["answer"]["products"] == [] and turn["answer"]["comparison"] is None for turn in turns)
    assert not fake_llm.calls


# ---------- Health and products ----------

def test_health(client):
    body = client.get("/api/v1/health").json()
    assert body["status"] == "ok"
    assert body["cache_available"] is True


def test_list_products_with_filters(client):
    response = client.get("/api/v1/products", params={"category": "phones", "max_price": 10000})
    assert response.status_code == 200
    products = response.json()
    assert len(products) > 0
    assert all(p["category"] == "phones" and p["price_egp"] <= 10000 for p in products)


def test_list_products_with_unknown_category_gives_400(client):
    assert client.get("/api/v1/products", params={"category": "toasters"}).status_code == 400


def test_recommend_endpoint(client):
    response = client.post("/api/v1/recommend", json={"category": "phones", "max_price": 15000})
    body = response.json()
    assert response.status_code == 200
    assert len(body["products"]) == 3
    assert body["comparison"] is not None


def test_recommend_rejects_bad_input(client):
    assert client.post("/api/v1/recommend", json={"category": "toasters"}).status_code == 400
    assert client.post("/api/v1/recommend", json={"category": "phones", "max_price": -1}).status_code == 422
    assert client.post("/api/v1/recommend", json={}).status_code == 422


# ---------- Chat ----------

def test_chat_returns_answer_products_and_timing(client, fake_llm):
    fake_llm.understanding = PHONE_REQUEST
    fake_llm.answer = answer_using_first_product

    response = send_chat(client, "s1", "phone under 15000")
    body = response.json()

    assert response.status_code == 200
    assert body["cached"] is False
    assert len(body["products"]) == 3
    assert body["response_time_ms"] >= 0
    assert body["catalog_last_updated"] == "2026-11-17"
    assert "EGP" in body["reply"]


def test_chat_validates_the_input(client):
    assert client.post("/api/v1/chat", json={"session_id": "s1", "message": ""}).status_code == 422
    assert client.post("/api/v1/chat", json={"session_id": "s1", "message": "x" * 501}).status_code == 422
    assert client.post("/api/v1/chat", json={"message": "hi"}).status_code == 422
    assert send_chat(client, "s1", "     ").status_code == 400


def test_chat_without_an_api_key_gives_a_clear_503(client, monkeypatch):
    monkeypatch.setattr("app.config.GROQ_API_KEY", "")
    response = send_chat(client, "s1", "phone under 15000")
    assert response.status_code == 503
    assert "GROQ_API_KEY" in response.json()["detail"]


def test_unexpected_errors_give_a_generic_500(client, monkeypatch):
    def explode(session_id, message, *, owner=None):
        raise RuntimeError("secret internal detail")
    monkeypatch.setattr("app.routes.chat.answer_message", explode)

    response = send_chat(client, "s1", "hello")
    assert response.status_code == 500
    assert "secret" not in response.text  # internal details must not leak to the user


def test_chat_still_works_when_redis_is_down(client, fake_llm, monkeypatch):
    class BrokenRedis:
        def get(self, key):
            raise redis.ConnectionError("down")

        def setex(self, key, seconds, value):
            raise redis.ConnectionError("down")

    monkeypatch.setattr("app.cache.get_client", lambda: BrokenRedis())
    fake_llm.understanding = PHONE_REQUEST
    fake_llm.answer = answer_using_first_product

    response = send_chat(client, "s1", "phone under 15000")
    assert response.status_code == 200
    assert response.json()["cached"] is False


# ---------- Analytics ----------

def test_analytics_when_nothing_has_happened_yet(client):
    body = client.get("/api/v1/analytics").json()
    assert body["total_requests"] == 0
    assert body["cache_hit_rate_percent"] == 0
    assert body["avg_response_ms_cached"] is None
    assert body["top_categories"] == []


def test_analytics_counts_real_requests_and_cache_hits(client, fake_llm):
    fake_llm.understanding = PHONE_REQUEST
    fake_llm.answer = answer_using_first_product

    first = send_chat(client, "alice", "phone under 15000").json()
    second = send_chat(client, "bob", "Phone under 15000").json()
    assert (first["cached"], second["cached"]) == (False, True)

    body = client.get("/api/v1/analytics").json()
    assert body["total_requests"] == 2
    assert body["cache_hits"] == 1
    assert body["cache_hit_rate_percent"] == 50
    assert body["top_categories"] == [{"name": "phones", "count": 2}]
    assert body["top_queries"][0] == {"name": "phone under 15000", "count": 2}
    assert body["search_count"] == 2
    assert body["comparison_count"] == 0
    assert body["most_compared_products"] == []
    assert body["avg_response_ms_cached"] is not None
    assert body["avg_response_ms_uncached"] is not None
    assert len(body["requests_per_day"]) == 1 and body["requests_per_day"][0]["total"] == 2
    assert body["recent_requests"][0]["cache_hit"] == 1


def test_failed_requests_are_counted_as_errors(client, monkeypatch):
    monkeypatch.setattr("app.config.GROQ_API_KEY", "")
    send_chat(client, "s1", "phone under 15000")
    body = client.get("/api/v1/analytics").json()
    assert body["error_count"] == 1
    assert body["top_categories"] == []


def test_stream_reports_real_stages_and_saves_one_turn_for_missing_model(client, fake_llm):
    request = {"session_id": "outside-catalog", "message": "تقدر تبحثلي عن ارخص ايفون ١٣ بروماكس"}
    fake_llm.understanding = {"intent": "recommend", "category": "phones", "brands": ["Apple"]}
    response = client.post("/api/v1/chat/stream", json=request)
    assert response.status_code == 200
    assert response.headers["Content-Type"].startswith("text/event-stream")
    assert "no-store" in response.headers["Cache-Control"]
    events = [json.loads(line[6:]) for line in response.text.splitlines() if line.startswith("data: ")]
    assert events[:-1] == [{"type": "progress", "stage": stage} for stage in ("understanding", "catalog")]
    result = events[-1]["answer"]
    assert "iPhone 13 Pro Max" in result["reply"] and "مش مفعّل" in result["reply"]
    assert "iPhone 16" not in result["reply"]
    assert result["products"] == [] and result["price_sources"] == []
    assert len(client.get("/api/v1/chat/outside-catalog").json()["turns"]) == 1


def test_stream_requires_session_and_matching_request_shape():
    client = TestClient(app)
    assert client.post("/api/v1/chat/stream", json={"session_id":"anon", "message":"test"}).status_code == 401


def test_stream_known_model_checks_catalog_and_prepares_answer(client, fake_llm):
    response = client.post("/api/v1/chat/stream", json={"session_id":"known-exact", "message":"ايفون 15 بكام؟"})
    events = [json.loads(line[6:]) for line in response.text.splitlines() if line.startswith("data: ")]
    assert [event["stage"] for event in events[:-1]] == ["understanding", "catalog", "comparing", "reply"]
    assert "iPhone 15" in events[-1]["answer"]["reply"]


@pytest.mark.parametrize("provider_status", [429, 503])
def test_live_source_failure_offers_only_dated_catalog_fallback(client, fake_llm, monkeypatch, provider_status):
    import httpx

    from app.agent import live_offers, nodes

    real_client = httpx.Client
    provider_requests = []

    def fail_provider(request):
        provider_requests.append(request.url.path)
        return httpx.Response(provider_status, json={"internal_detail": "not for shoppers"})

    monkeypatch.setenv("SOUQSMART_PRICELENS_API_KEY", "test-only")
    monkeypatch.setenv("SOUQSMART_PRICELENS_LICENSED", "1")
    monkeypatch.setattr(live_offers, "_reserve", lambda: True)
    monkeypatch.setattr(live_offers.httpx, "Client", lambda **kwargs: real_client(
        **kwargs, transport=httpx.MockTransport(fail_provider)))
    catalog = [
        row | {"price_status": "verified", "stock_status": "in_stock", "price_egp": 45000,
               "price_url": "https://retailer.example/iphone15", "price_store": "Test Retailer",
               "price_checked_on": "2026-12-04"}
        if row["name"] == "Apple iPhone 15" else row for row in nodes.search_products()
    ]
    monkeypatch.setattr(nodes, "search_products", lambda: catalog)

    def send(message, prefix):
        response = client.post("/api/v1/chat/stream", json={
            "session_id": prefix + str(provider_status), "message": message,
        })
        assert response.status_code == 200
        return [json.loads(line[6:]) for line in response.text.splitlines() if line.startswith("data: ")]

    known = send("Find the price of iPhone 15 online", "live-known-")
    assert [e["stage"] for e in known[:-1]] == ["understanding", "catalog", "web_search"]
    known_answer = known[-1]["answer"]
    assert known_answer["external_search"]["status"] == "unavailable"
    assert "Catalog snapshot only" in known_answer["reply"] and "EGP 45,000" in known_answer["reply"]
    assert known_answer["price_sources"][0]["checked_on"] == "2026-12-04"
    assert "not for shoppers" not in known_answer["reply"]

    unknown = send("Find the price of iPhone 13 Pro Max online", "live-unknown-")[-1]["answer"]
    assert unknown["external_search"]["status"] == "unavailable"
    assert not unknown["price_sources"] and "45,000" not in unknown["reply"]
    assert "iPhone 15" not in unknown["reply"]
    assert provider_requests == ["/api/v1/partner/search"] * (4 if provider_status == 503 else 2)


@pytest.mark.parametrize("prompt, label, yes, no", [
    ("Compare prices and noise cancellation of Anker Soundcore Space One and Sony WH-CH520",
     "Noise cancellation (catalog)", "Anker Soundcore Space One — Yes", "Sony WH-CH520 — No"),
    ("قارن أسعار وعزل الضوضاء بين Anker Soundcore Space One وSony WH-CH520",
     "عزل الضوضاء حسب الكتالوج", "Anker Soundcore Space One — موجود", "Sony WH-CH520 — مش موجود"),
])
def test_price_and_noise_cancellation_both_answered(client, fake_llm, prompt, label, yes, no):
    result = send_chat(client, "price-and-anc", prompt)
    assert result.status_code == 200
    data = result.json()
    assert data["presentation"] == "text"
    assert "4,500" in data["reply"] or "٤٬٥٠٠" in data["reply"]
    assert label in data["reply"] and yes in data["reply"] and no in data["reply"]
    assert len(data["price_sources"]) <= 2
    assert not fake_llm.calls
