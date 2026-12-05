import json

import pytest

from app.agent.agent import answer_message, run_agent
from app.agent.nodes import clean_understanding
from app.agent.price_check import find_unknown_prices
from app.tools.search import search_products

PHONE_REQUEST = {
    "intent": "recommend", "category": "phones", "max_price": 15000,
    "brands": [], "priorities": ["camera", "battery"], "needs_text": "good camera",
}


def answer_using_first_product(messages):
    """A fake AI answer that uses the facts it was given, like the real AI should."""
    facts = json.loads(messages[-1]["content"])
    first = facts["products"][0]
    return (f"I recommend {first['name']} at EGP {first['price_egp']:,}. "
            f"Prices come from a catalog snapshot dated {facts['catalog_last_updated']}.")


# ---------- Checking the AI's JSON ----------

def test_clean_understanding_accepts_good_data():
    cleaned = clean_understanding(PHONE_REQUEST)
    assert cleaned["intent"] == "recommend"
    assert cleaned["preferences"]["max_price"] == 15000
    assert cleaned["preferences"]["priorities"] == ["camera", "battery"]


def test_clean_understanding_fixes_or_removes_bad_values():
    cleaned = clean_understanding({
        "intent": "dance", "category": "toasters", "max_price": "15,000",
        "brands": "samsung", "priorities": ["camera", "gaming"],
    })
    assert cleaned["intent"] == "other"
    assert cleaned["preferences"]["category"] is None
    assert cleaned["preferences"]["max_price"] == 15000   # text with a comma is understood
    assert cleaned["preferences"]["brands"] == []          # not a list, so ignored
    assert cleaned["preferences"]["priorities"] == ["camera"]  # "gaming" is not a real spec


@pytest.mark.parametrize("bad_price", [-5, 0, "cheap", None, True, "nan", "inf"])
def test_clean_understanding_rejects_bad_prices(bad_price):
    assert clean_understanding({"max_price": bad_price})["preferences"]["max_price"] is None


def test_clean_understanding_handles_non_dictionary():
    assert clean_understanding("hello")["intent"] == "other"


# ---------- The price safety check ----------

def test_known_prices_pass_the_check():
    assert find_unknown_prices("It costs EGP 11,500 or 11,500 EGP.", {11500}) == []


def test_unknown_price_is_found():
    assert find_unknown_prices("Only EGP 9,999!", {11500}) == [9999]


def test_text_without_prices_passes():
    assert find_unknown_prices("Great battery and camera.", {11500}) == []


# ---------- The agent ----------

def test_recommendation_flow_uses_catalog_prices(fake_llm):
    fake_llm.understanding = PHONE_REQUEST
    fake_llm.answer = answer_using_first_product

    result = run_agent("s1", "phone under 15000 with good camera and battery")

    catalog_prices = {p["name"]: p["price_egp"] for p in search_products(category="phones")}
    assert len(result["products"]) == 3
    for product in result["products"]:
        assert product["price_egp"] == catalog_prices[product["name"]]
    assert result["comparison"] is not None
    first = result["products"][0]
    assert f"EGP {first['price_egp']:,}" in result["reply"]


def test_ai_answer_with_a_wrong_price_is_replaced(fake_llm):
    fake_llm.understanding = PHONE_REQUEST
    fake_llm.answer = "Great deal: only EGP 4,999 for the best phone!"

    result = run_agent("s1", "phone under 15000")

    assert "4,999" not in result["reply"]
    assert "not live prices" in result["reply"]
    assert f"EGP {result['products'][0]['price_egp']:,}" in result["reply"]


def test_if_the_ai_fails_while_writing_we_still_answer(fake_llm):
    fake_llm.understanding = PHONE_REQUEST

    def broken_answer(messages):
        raise RuntimeError("Groq is down")
    fake_llm.answer = broken_answer

    result = run_agent("s1", "phone under 15000")
    assert len(result["products"]) == 3
    assert "Here are the best matches" in result["reply"]


def test_agent_asks_for_the_category_when_missing(fake_llm):
    fake_llm.understanding = {"intent": "recommend", "category": None, "max_price": 15000}
    result = run_agent("s1", "something under 15000")
    assert "phones, laptops or headphones" in result["reply"]
    assert result["products"] == []
    assert result["preferences"]["max_price"] == 15000  # the budget is remembered meanwhile


def test_broken_json_from_the_ai_gives_a_friendly_reply(fake_llm):
    fake_llm.understanding = "this is not json {"
    result = run_agent("s1", "hello")
    assert "did not understand" in result["reply"]


def test_small_talk_does_not_erase_saved_preferences(fake_llm):
    fake_llm.understanding = PHONE_REQUEST
    fake_llm.answer = answer_using_first_product
    run_agent("s1", "phone under 15000")

    fake_llm.understanding = {"intent": "other", "reply": "You're welcome!"}  # returns no preferences
    result = run_agent("s1", "thanks")

    assert result["reply"] == "You're welcome!"
    assert result["preferences"]["max_price"] == 15000
    assert result["preferences"]["category"] == "phones"


def test_preferences_are_remembered_between_messages(fake_llm):
    fake_llm.answer = answer_using_first_product

    fake_llm.understanding = PHONE_REQUEST
    run_agent("s1", "phone under 15000 with good camera")

    # Second message: the AI returns the updated preferences, now with a brand.
    fake_llm.understanding = {**PHONE_REQUEST, "brands": ["Samsung"]}
    result = run_agent("s1", "only Samsung")

    # The saved preferences and the earlier chat were sent to the AI...
    last_prompt = fake_llm.calls[-1]["messages"]  # the structured parsing request
    assert '"max_price": 15000' in last_prompt[-1]["content"]
    assert any(message["content"] == "phone under 15000 with good camera" for message in last_prompt)
    # ...and the results follow the new preferences.
    assert all(product["brand"] == "Samsung" for product in result["products"])
    assert all(product["price_egp"] <= 15000 for product in result["products"])


def test_different_sessions_do_not_share_preferences(fake_llm):
    fake_llm.answer = answer_using_first_product
    fake_llm.understanding = PHONE_REQUEST
    run_agent("alice", "phone under 15000")

    fake_llm.understanding = {"intent": "other", "reply": "Hi!"}
    result = run_agent("bob", "hello")
    assert result["preferences"]["category"] is None


def test_comparing_named_products(fake_llm):
    fake_llm.understanding = {"intent": "compare", "product_names": ["iphone 15", "Samsung Galaxy S24 FE"]}
    fake_llm.answer = answer_using_first_product

    result = run_agent("s1", "compare iPhone 15 and Galaxy S24 FE")

    names = {product["name"] for product in result["products"]}
    assert names == {"Apple iPhone 15", "Samsung Galaxy S24 FE"}
    assert result["comparison"]["product_names"] and len(result["comparison"]["rows"]) > 1


def test_comparing_products_from_different_categories_is_refused(fake_llm):
    fake_llm.understanding = {"intent": "compare", "product_names": ["iphone 15", "HP 15s"]}
    result = run_agent("s1", "compare iPhone 15 and HP 15s")
    assert result["products"] == []
    assert "same category" in result["reply"]


def test_comparing_an_unknown_product_explains_the_problem(fake_llm):
    fake_llm.understanding = {"intent": "compare", "product_names": ["iphone 15", "Nokia 3310"]}
    result = run_agent("s1", "compare iPhone 15 and Nokia 3310")
    assert [p["name"] for p in result["products"]] == ["Apple iPhone 15"]
    assert "could not find" in result["reply"] and "Nokia 3310" in result["reply"]
    assert "verified a retailer price" in result["reply"] and "not enabled" not in result["reply"]


# ---------- The cache ----------

def test_second_identical_first_message_comes_from_the_cache(fake_llm):
    fake_llm.understanding = PHONE_REQUEST
    fake_llm.answer = answer_using_first_product

    first, first_cached = answer_message("alice", "Phone under 15000")
    calls_after_first = len(fake_llm.calls)
    second, second_cached = answer_message("bob", "  phone   UNDER 15000 ")  # same question, other user

    assert (first_cached, second_cached) == (False, True)
    assert second["reply"] == first["reply"]
    assert len(fake_llm.calls) == calls_after_first  # the AI was not called again


def test_cached_answer_still_starts_the_conversation(fake_llm):
    fake_llm.understanding = PHONE_REQUEST
    fake_llm.answer = answer_using_first_product
    answer_message("alice", "phone under 15000")
    answer_message("bob", "phone under 15000")  # cache hit

    # Bob's preferences were saved, so his follow-up message knows the context.
    fake_llm.understanding = {**PHONE_REQUEST, "brands": ["Xiaomi"]}
    result, from_cache = answer_message("bob", "only Xiaomi")
    assert from_cache is False
    assert '"max_price": 15000' in fake_llm.calls[-1]["messages"][-1]["content"]
    assert all(product["brand"] == "Xiaomi" for product in result["products"])


def test_follow_up_messages_are_never_cached(fake_llm, clean_state):
    fake_llm.understanding = PHONE_REQUEST
    fake_llm.answer = answer_using_first_product
    answer_message("alice", "phone under 15000")
    keys_after_first_message = len(clean_state.data)

    answer_message("alice", "only Samsung")  # second message of the conversation
    assert len(clean_state.data) == keys_after_first_message
