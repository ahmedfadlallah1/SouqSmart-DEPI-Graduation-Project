"""Offer follow-ups must answer from the same verified model and displayed stores."""
from datetime import datetime, timedelta, timezone

import pytest

from app.agent import live_offers, nodes
from tests.test_chat_sessions import client, send, BASE


@pytest.fixture
def lookups(monkeypatch):
    seen = []
    monkeypatch.setattr(live_offers, "configured", lambda: True)
    monkeypatch.setattr(nodes, "search_products", lambda: [])

    def lookup(request, _progress=None):
        seen.append(request.query)
        stamp = (datetime.now(timezone.utc) - timedelta(minutes=1)).isoformat()
        return {
            "status": "results", "model": request.title, "variant": f"{request.storage} GB · {request.network or '4G'}",
            "offers": [{"store": store, "price": price, "shipping": shipping, "condition": None,
                        "conditional": False, "checked_at": stamp,
                        "url": f"https://pricelens.store/api/v1/affiliate/go/test-{i}"}
                       for i, (store, price, shipping) in enumerate((
                           ("Aman Stores", 17044, None), ("Jumia", 22000, None), ("Noon", 20862.5, None)
                       ))],
        }
    monkeypatch.setattr(live_offers, "search_live_offers", lookup)
    return seen


def ask(who, session, question):
    resp = send(who, session, question)
    assert resp.status_code == 200, resp.text
    return resp.json()


def test_price_store_shipping_budget_and_condition_in_a_long_chat(lookups, fake_llm):
    who = client("long-market")
    session = "eight-turns"
    ask(who, session, "دور على سعر Redmi Note 14 Pro 4G 256GB في المتاجر.")
    cheapest = ask(who, session, "من غير شحن، مين أقل سعر معروض من التلاتة؟ ما تقولش إنه أرخص إجمالي أو إنه جديد.")["reply"]
    assert "١٧٬٠٤٤" in cheapest and "Aman Stores" in cheapest and "من غير الشحن" in cheapest
    assert "حالة الجهاز مش مؤكدة" in cheapest and "٢٢٬٠٠٠" not in cheapest
    allowed = ask(who, session, "طيب أنا ميزانيتي ١٨ ألف للمنتج بس، أي عرض من التلاتة يدخل فيها؟")["reply"]
    assert "١٧٬٠٤٤" in allowed and "١٨٬٠٠٠" in allowed and "Noon" not in allowed
    noon = ask(who, session, "ولو عايز أشتري من نون بالذات، كان معروض بكام؟")["reply"]
    assert "٢٠٬٨٦٢٫٥" in noon and "Noon" in noon and "Aman" not in noon
    total = ask(who, session, "ومين كان أقل سعر إجمالي شامل الشحن من التلاتة؟")["reply"]
    assert "مقدرش أقارن الإجمالي" in total and "١٧٬٠٤٤" not in total
    stock = ask(who, session, "وكان العرض متاح؟")["reply"]
    assert "وقت التحقق" in stock
    condition = ask(who, session, "هو العرض ده جديد ولا مستعمل؟")["reply"]
    assert "ما أكدتش حالة الجهاز" in condition
    unknown = ask(who, session, "What was the earlier price at Amazon?")["reply"]
    assert "None of the earlier offers" in unknown
    assert lookups == ["Redmi Note 14 Pro 256GB 4G"]
    assert not fake_llm.calls
    history = who.get(BASE + "/" + session).text
    assert "17044" not in history and "١٧٬٠٤٤" not in history and "/affiliate/" not in history


def test_a_new_exact_request_supersedes_previous_offers(lookups):
    who = client("change")
    ask(who, "change", "دور على سعر Redmi Note 14 4G 256GB في المتاجر.")
    switched = ask(who, "change", "طيب سيب الريدمي دلوقتي. دور على Samsung Galaxy A56 5G 256GB في أكتر من متجر، واعرض المتاح لنفس النسخة بس.")
    assert switched["external_search"]["model"] == "Samsung Galaxy A56"
    assert lookups == ["Redmi Note 14 256GB 4G", "Samsung Galaxy A56 256GB 5G"]
    old = ask(who, "change", "What was the previous price for Redmi Note 14 4G 256GB?")
    assert "don't have an earlier store offer for that exact version" in old["reply"]


def test_fresh_offer_not_claimed_cheapest_across_all_egypt(lookups):
    who = client("not-egypt")
    ask(who, "single", "Search stores for Samsung Galaxy A56 5G 256GB price.")
    nationwide = ask(who, "single", "Can you call Aman the cheapest in Egypt or was that just one shown offer?")
    assert "can't confirm the lowest price in Egypt" in nationwide["reply"]
